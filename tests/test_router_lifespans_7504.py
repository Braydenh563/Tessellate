"""Including the route modules leaves the app's lifespan as it was (L-general-7504): FastAPI wraps it once per
`include_router`, so 146 modules with nothing to start or stop left every start entering 146 empty contexts."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from tessellate.api import app as appmod


def _host(app: FastAPI) -> appmod._LazyRouters:
    host = appmod._LazyRouters(app, {appmod.OPEN: [], appmod.LOCKED: [], appmod.MEDIA: []})
    app.router.routes.append(host)
    return host


def test_no_route_module_leaves_a_layer_on_the_lifespan() -> None:
    app = FastAPI()
    own = app.router.lifespan_context
    _host(app).load_all()
    assert app.router.lifespan_context is own


def test_a_route_module_with_a_lifespan_of_its_own_still_runs_it(monkeypatch) -> None:
    ran: list[str] = []

    @asynccontextmanager
    async def lifespan(_app):
        ran.append("in")
        yield
        ran.append("out")

    router = APIRouter(lifespan=lifespan)
    holder = APIRouter()  # one that only includes it, so the merged kind is looked inside
    holder.include_router(router)
    row = type("Row", (), {"module": "x", "segments": "x", "gate": appmod.OPEN, "router": lambda self: holder})()
    monkeypatch.setattr(appmod, "ROUTER_ROWS", [row])
    app = FastAPI()
    _host(app).load_all()
    with TestClient(app):
        pass
    assert ran == ["in", "out"]
