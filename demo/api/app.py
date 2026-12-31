"""HTTP API of the demo. The page drives the clock: nothing runs between two requests.

Endpoints are `async` on purpose. Each one is a few milliseconds of computation, so running them
one after the other on the event loop avoids any locking.
"""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from demo.api import review
from demo.api.engine import State
from demo.api.sessions import Sessions
from demo.api.simulation import Simulation

ChangeName = Literal["oral", "announced", "exemption", "new_category"]


class NewSimulation(BaseModel):
    seed: int = Field(default=0, ge=0, le=1_000_000)


class Advance(BaseModel):
    count: int = Field(ge=1, le=100)


class ChangeRule(BaseModel):
    name: ChangeName


class AppliedChange(BaseModel):
    name: ChangeName
    index: int


class Side(BaseModel):
    state: State
    progress: tuple[int, int] | None
    wrongly_paid: float
    reference_share: float


class Sides(BaseModel):
    unmonitored: Side
    monitored: Side


class RowVerdict(BaseModel):
    action: Literal["pay", "hold", "manager"]
    source: Literal["program", "audit", "reference"]
    wrongly_paid: bool


class Row(BaseModel):
    index: int
    amount: float
    category: str
    unmonitored: RowVerdict
    monitored: RowVerdict


class CurvePoint(BaseModel):
    count: int
    unmonitored: float
    monitored: float


class LogEvent(BaseModel):
    index: int
    kind: str


class Snapshot(BaseModel):
    id: str
    position: int
    horizon: int
    changes: list[AppliedChange]
    sides: Sides
    rows: list[Row]
    curve: list[CurvePoint]
    events: list[LogEvent]


app = FastAPI(title="agent-deopt demo", description="Simulation on synthetic invoices.")
app.include_router(review.router)
sessions = Sessions()


def _find(key: str) -> Simulation:
    try:
        return sessions.get(key)
    except KeyError:
        raise HTTPException(404, "This simulation has expired. Start a new one.") from None


def _show(key: str, simulation: Simulation) -> Snapshot:
    return Snapshot(id=key, **simulation.snapshot())


@app.post("/api/simulations", status_code=201)
async def create(body: NewSimulation) -> Snapshot:
    simulation = Simulation(body.seed)
    return _show(sessions.add(simulation), simulation)


@app.get("/api/simulations/{key}")
async def read(key: str) -> Snapshot:
    return _show(key, _find(key))


@app.post("/api/simulations/{key}/advance")
async def advance(key: str, body: Advance) -> Snapshot:
    simulation = _find(key)
    simulation.advance(body.count)
    return _show(key, simulation)


@app.post("/api/simulations/{key}/change")
async def change(key: str, body: ChangeRule) -> Snapshot:
    simulation = _find(key)
    try:
        simulation.change_rule(body.name)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    return _show(key, simulation)
