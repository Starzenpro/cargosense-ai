"""Customer-scoped identities for the synthetic shipment register."""
from hashlib import sha256
import json
import os
import time
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints, TypeAdapter, ValidationError

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Role = Literal["operator", "manager", "reviewer", "analyst"]


class ShipmentIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    actor: Label
    customer: Label
    role: Role
    digest: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    expires_at: FiniteFloat = Field(gt=0)


identity_list = TypeAdapter(list[ShipmentIdentity])
bearer = HTTPBearer(auto_error=False)


def shipment_identity(
    credential: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> ShipmentIdentity:
    if credential is None or not 32 <= len(credential.credentials) <= 256:
        raise HTTPException(401, "Shipment access token required", headers={"WWW-Authenticate": "Bearer"})
    try:
        identities = identity_list.validate_python(json.loads(os.getenv("CARGOSENSE_SHIPMENT_IDENTITIES", "[]")))
        if len({entry.actor for entry in identities}) != len(identities):
            raise ValueError("Duplicate actor")
        if len({entry.digest for entry in identities}) != len(identities):
            raise ValueError("Duplicate credential")
    except (ValueError, ValidationError):
        raise HTTPException(503, "Shipment identity configuration invalid") from None
    digest = sha256(credential.credentials.encode()).hexdigest()
    for identity in identities:
        if compare_digest(identity.digest, digest) and identity.expires_at > time.time():
            return identity
    raise HTTPException(401, "Invalid or expired shipment access token", headers={"WWW-Authenticate": "Bearer"})


def require_shipment_roles(*roles: Role):
    def authorize(identity: ShipmentIdentity = Depends(shipment_identity)) -> ShipmentIdentity:
        if identity.role not in roles:
            raise HTTPException(403, "Shipment role required")
        return identity

    return authorize
