"""SQLite-backed synthetic shipment register."""
from contextlib import closing
from datetime import date
import os
from pathlib import Path
import sqlite3
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, StringConstraints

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
    return db


@router.post("", response_model=Shipment, status_code=201)
def register(payload: ShipmentInput):
    shipment = Shipment(**payload.model_dump(), id=str(uuid4()), status="registered")
    with closing(connection()) as db, db:
        db.execute("""
            INSERT INTO shipments (id, customer, carrier, origin, destination, mode, estimated_arrival, status)
            VALUES (:id, :customer, :carrier, :origin, :destination, :mode, :estimated_arrival, :status)
        """, shipment.model_dump(mode="json"))
    return shipment


@router.get("", response_model=list[Shipment])
def shipments(limit: Annotated[int, Query(ge=1, le=100)] = 50, status: Status | None = None):
    with closing(connection()) as db:
        rows = db.execute(
            "SELECT * FROM shipments WHERE (? IS NULL OR status = ?) ORDER BY rowid DESC LIMIT ?",
            (status, status, limit),
        ).fetchall()
    return [dict(row) for row in rows]


@router.patch("/{shipment_id}/status", response_model=Shipment)
def transition(shipment_id: str, payload: Transition):
    preceding = {"in_transit": "registered", "delivered": "in_transit"}
    with closing(connection()) as db, db:
        updated = db.execute("UPDATE shipments SET status = ? WHERE id = ? AND status = ?",
                             (payload.status, shipment_id, preceding[payload.status])).rowcount
        row = db.execute("SELECT * FROM shipments WHERE id = ?", (shipment_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Shipment not found")
        if not updated:
            raise HTTPException(409, "Invalid shipment lifecycle transition")
        return dict(row)
