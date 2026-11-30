"""SQLite-backed synthetic shipment register."""
from contextlib import closing
from datetime import date
import os
from pathlib import Path
import sqlite3
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.shipment_auth import ShipmentIdentity, require_shipment_roles, shipment_identity

Reader = Annotated[ShipmentIdentity, Depends(shipment_identity)]
Registrar = Annotated[ShipmentIdentity, Depends(require_shipment_roles("operator", "manager"))]
Manager = Annotated[ShipmentIdentity, Depends(require_shipment_roles("manager"))]

router = APIRouter(prefix="/shipments", tags=["shipments"])
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Transport = Literal["road", "rail", "sea", "air"]
Status = Literal["registered", "in_transit", "delivered"]


class ShipmentInput(BaseModel):
    customer: Label
    carrier: Label
    origin: Label
    destination: Label
    mode: Transport
    estimated_arrival: date


class Shipment(ShipmentInput):
    id: str
    status: Status


class Transition(BaseModel):
    status: Literal["in_transit", "delivered"]


Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ExceptionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception_type: Literal["delay", "missing_documentation", "carrier_disruption",
                            "invoice_anomaly", "customs_documentation", "delivery_discrepancy"]
    severity: Literal["low", "medium", "high", "critical"]
    description: Notes


class ExceptionResolution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: Notes


def connection():
    path = Path(os.getenv("CARGOSENSE_DB_PATH", ".cargosense/shipments.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS shipments (
            id TEXT PRIMARY KEY,
            customer TEXT NOT NULL,
            carrier TEXT NOT NULL,
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            mode TEXT NOT NULL,
            estimated_arrival TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('registered', 'in_transit', 'delivered'))
        )
    """)
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("""
        CREATE TABLE IF NOT EXISTS shipment_milestones (
            id INTEGER PRIMARY KEY,
            shipment_id TEXT NOT NULL REFERENCES shipments(id),
            actor TEXT NOT NULL,
            event_type TEXT NOT NULL,
            previous_status TEXT,
            new_status TEXT NOT NULL,
            occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS shipment_exceptions (
            id TEXT PRIMARY KEY,
            shipment_id TEXT NOT NULL REFERENCES shipments(id),
            exception_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            description TEXT NOT NULL,
            detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            reported_by TEXT NOT NULL,
            assigned_reviewer TEXT,
            status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_review', 'resolved')),
            resolution_notes TEXT,
            resolved_at TEXT
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS shipment_exception_lookup ON shipment_exceptions(shipment_id)")
    return db


def record_milestone(db, shipment_id, old_status, new_status, actor):
    db.execute("""
        INSERT INTO shipment_milestones (shipment_id, actor, event_type, previous_status, new_status)
        VALUES (?, ?, ?, ?, ?)
    """, (shipment_id, actor, "registered" if old_status is None else "status_changed", old_status, new_status))


@router.get("/{shipment_id}/milestones")
def milestones(shipment_id: str, identity: Reader, limit: Annotated[int, Query(ge=1, le=100)] = 50, after: Annotated[int, Query(ge=0)] = 0):
    with closing(connection()) as db:
        if db.execute("SELECT 1 FROM shipments WHERE id = ? AND customer = ?", (shipment_id, identity.customer)).fetchone() is None:
            raise HTTPException(404, "Shipment not found")
        rows = db.execute("""
            SELECT id, actor, event_type, previous_status, new_status, occurred_at
            FROM shipment_milestones WHERE shipment_id = ? AND id > ? ORDER BY id LIMIT ?
        """, (shipment_id, after, limit)).fetchall()
    return [dict(row) for row in rows]


@router.post("", response_model=Shipment, status_code=201)
def register(payload: ShipmentInput, identity: Registrar):
    if payload.customer != identity.customer:
        raise HTTPException(403, "Shipment customer outside authorized scope")
    shipment = Shipment(**payload.model_dump(), id=str(uuid4()), status="registered")
    with closing(connection()) as db, db:
        db.execute("""
            INSERT INTO shipments (id, customer, carrier, origin, destination, mode, estimated_arrival, status)
            VALUES (:id, :customer, :carrier, :origin, :destination, :mode, :estimated_arrival, :status)
        """, shipment.model_dump(mode="json"))
        record_milestone(db, shipment.id, None, shipment.status, identity.actor)
    return shipment


@router.get("", response_model=list[Shipment])
def shipments(identity: Reader, limit: Annotated[int, Query(ge=1, le=100)] = 50, status: Status | None = None):
    with closing(connection()) as db:
        rows = db.execute(
            "SELECT * FROM shipments WHERE customer = ? AND (? IS NULL OR status = ?) ORDER BY rowid DESC LIMIT ?",
            (identity.customer, status, status, limit),
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/session")
def shipment_session(identity: Reader):
    return {"actor": identity.actor, "role": identity.role}


@router.get("/{shipment_id}", response_model=Shipment)
def shipment_details(shipment_id: str, identity: Reader):
    with closing(connection()) as db:
        row = db.execute("SELECT * FROM shipments WHERE id = ? AND customer = ?", (shipment_id, identity.customer)).fetchone()
    if row is None:
        raise HTTPException(404, "Shipment not found")
    return dict(row)


@router.patch("/{shipment_id}/status", response_model=Shipment)
def transition(shipment_id: str, payload: Transition, identity: Manager):
    preceding = {"in_transit": "registered", "delivered": "in_transit"}
    with closing(connection()) as db, db:
        updated = db.execute("UPDATE shipments SET status = ? WHERE id = ? AND status = ? AND customer = ?",
                             (payload.status, shipment_id, preceding[payload.status], identity.customer)).rowcount
        row = db.execute("SELECT * FROM shipments WHERE id = ? AND customer = ?", (shipment_id, identity.customer)).fetchone()
        if row is None:
            raise HTTPException(404, "Shipment not found")
        if not updated:
            raise HTTPException(409, "Invalid shipment lifecycle transition")
        record_milestone(db, shipment_id, preceding[payload.status], payload.status, identity.actor)
        return dict(row)


def scoped_shipment(db, shipment_id, identity):
    row = db.execute(
        "SELECT status FROM shipments WHERE id = ? AND customer = ?", (shipment_id, identity.customer),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Shipment not found")
    return row


def exception_event(db, shipment_id, actor, event_type, shipment_status):
    db.execute("""
        INSERT INTO shipment_milestones (shipment_id, actor, event_type, previous_status, new_status)
        VALUES (?, ?, ?, ?, ?)
    """, (shipment_id, actor, event_type, shipment_status, shipment_status))


@router.get("/{shipment_id}/exceptions")
def list_exceptions(shipment_id: str, identity: Reader, limit: Annotated[int, Query(ge=1, le=100)] = 50):
    with closing(connection()) as db:
        scoped_shipment(db, shipment_id, identity)
        rows = db.execute(
            "SELECT * FROM shipment_exceptions WHERE shipment_id = ? ORDER BY rowid DESC LIMIT ?",
            (shipment_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


@router.post("/{shipment_id}/exceptions", status_code=201)
def report_exception(shipment_id: str, payload: ExceptionInput, identity: Registrar):
    with closing(connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        shipment = scoped_shipment(db, shipment_id, identity)
        row = db.execute("""
            INSERT INTO shipment_exceptions (id, shipment_id, exception_type, severity, description, reported_by)
            VALUES (?, ?, ?, ?, ?, ?) RETURNING *
        """, (str(uuid4()), shipment_id, payload.exception_type, payload.severity,
              payload.description, identity.actor)).fetchone()
        exception_event(db, shipment_id, identity.actor, "exception_reported", shipment["status"])
        return dict(row)


@router.post("/{shipment_id}/exceptions/{exception_id}/claim")
def claim_exception(shipment_id: str, exception_id: str, identity: Manager):
    return advance_exception(shipment_id, exception_id, identity, None)


@router.post("/{shipment_id}/exceptions/{exception_id}/resolve")
def resolve_exception(shipment_id: str, exception_id: str, payload: ExceptionResolution, identity: Manager):
    return advance_exception(shipment_id, exception_id, identity, payload.notes)


def advance_exception(shipment_id, exception_id, identity, notes):
    with closing(connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        shipment = scoped_shipment(db, shipment_id, identity)
        record = db.execute(
            "SELECT * FROM shipment_exceptions WHERE shipment_id = ? AND id = ?", (shipment_id, exception_id),
        ).fetchone()
        if record is None:
            raise HTTPException(404, "Shipment exception not found")
        if notes is None:
            if record["status"] != "open":
                raise HTTPException(409, "Exception is already assigned")
            row = db.execute("""
                UPDATE shipment_exceptions SET status = 'in_review', assigned_reviewer = ?
                WHERE id = ? RETURNING *
            """, (identity.actor, exception_id)).fetchone()
            event_type = "exception_claimed"
        else:
            if record["assigned_reviewer"] != identity.actor:
                raise HTTPException(403, "Exception must be resolved by its assigned reviewer")
            if record["status"] != "in_review":
                raise HTTPException(409, "Exception is no longer in review")
            row = db.execute("""
                UPDATE shipment_exceptions
                SET status = 'resolved', resolution_notes = ?, resolved_at = CURRENT_TIMESTAMP
                WHERE id = ? RETURNING *
            """, (notes, exception_id)).fetchone()
            event_type = "exception_resolved"
        exception_event(db, shipment_id, identity.actor, event_type, shipment["status"])
        return dict(row)
