"""Which routes read a JSON model body, for the body cap (L-general-452).

An upload's content type kept the large cap on any route, so a signed-in
caller sent 60 MB as octet-stream to `POST /entries` and FastAPI read it
whole before its 422. A route whose body is a pydantic model parses whatever
arrives, whatever its declared type, so `core/security.py` gives it the JSON
cap; only a form or file route keeps the large one."""

from __future__ import annotations

import weakref

#: Per app, (methods, path regex) of every route that reads JSON.
_tables: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def parses_json(app, method: str, path: str) -> bool:  # noqa: ANN001  # the ASGI app
    if app is None:
        return False
    table = _tables.get(app)
    if table is None:
        table = _tables[app] = _route_table(app)
    return any(method in methods and regex.match(path) for methods, regex in table)


def _route_table(app) -> list:  # noqa: ANN001
    """Every route, lazy ones included (`app.state.lazy_routes`), walked
    through FastAPI's included-router wrappers; a route with a body and no
    form or file field reads JSON."""
    from fastapi import params  # here: the middleware module loads before routing is needed

    lazy = getattr(getattr(app, "state", None), "lazy_routes", None)
    if lazy is not None:
        lazy.load_all()

    def walk(routes):  # noqa: ANN001, ANN202
        for route in routes:
            if hasattr(route, "effective_candidates"):
                yield from walk(route.effective_candidates())
            elif hasattr(route, "compiled_path"):
                # FastAPI 0.168 hands a plain route out before its dependencies are worked out: the route it was
                # declared as, beside the path it is served at. Read as a route it has no body, and the table is empty.
                yield route.original_route, route.compiled_path[0]
            else:
                yield route, getattr(route, "path_regex", None)

    table = []
    for route, served_at in walk(getattr(getattr(app, "router", None), "routes", [])):
        body = getattr(getattr(route, "dependant", None), "body_params", None)
        if body and served_at and not any(isinstance(field.field_info, params.Form) for field in body):
            table.append((frozenset(route.methods or ()), served_at))
    return table
