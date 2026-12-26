"""Which routes read a JSON model body, for the body cap (L-general-452).

An upload's content type kept the large cap on any route, so a signed-in
caller sent 60 MB as octet-stream to `POST /entries` and FastAPI read it
whole before its 422. A route whose body is a pydantic model parses whatever
arrives, whatever its declared type, so `core/security.py` gives it the JSON
cap; only a form or file route keeps the large one."""

from __future__ import annotations


def parses_json(app, method: str, path: str) -> bool:  # noqa: ANN001  # the ASGI app
    """True when a route that serves this path has a body and no form or file
    field. Only the routes whose address matches are asked for their body:
    FastAPI builds that when it is first wanted, and asking all 390 held the
    first upload after a start, and every other request, for 1.7 s."""
    from fastapi import params  # here: the middleware module loads before routing is needed

    lazy = getattr(getattr(app, "state", None), "lazy_routes", None)
    if lazy is not None:
        lazy.load(lazy.pending({"type": "http", "path": path}))
    for methods, regex, route in _walk(getattr(getattr(app, "router", None), "routes", [])):
        if method not in methods or not regex.match(path):
            continue
        body = getattr(getattr(route, "dependant", None), "body_params", None)
        if body and not any(isinstance(field.field_info, params.Form) for field in body):
            return True
    return False


def _walk(routes):  # noqa: ANN001, ANN202
    """(methods, path regex, the route that holds the body) of every route,
    through FastAPI's included-router wrappers. From 0.168 a wrapper lists
    candidates, which hold their own compiled path and the route as declared."""
    for route in routes:
        if hasattr(route, "effective_candidates"):
            yield from _walk(route.effective_candidates())
        elif hasattr(route, "compiled_path"):
            yield route.original_route.methods or (), route.compiled_path[0], route.original_route
        elif getattr(route, "path_regex", None) is not None:
            yield getattr(route, "methods", None) or (), route.path_regex, route
