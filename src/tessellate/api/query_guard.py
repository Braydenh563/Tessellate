"""Refuse a query parameter the route does not take (L-general-2068, audit N-11).

FastAPI drops an unknown parameter silently, so `GET /entries?bin=1` (the real one is `deleted=true`) answered with
every live note: a caller that misspells a filter sees an unfiltered list and believes it. A list route opts in with
`dependencies=[Depends(refuse_unknown_params)]`; the known names come from the route's own signature, so the guard
cannot drift from the parameters it checks.
"""

from __future__ import annotations

from fastapi import HTTPException, Request


def _query_names(dependant) -> set[str]:
    names = {param.alias for param in dependant.query_params}
    for sub in dependant.dependencies:
        names |= _query_names(sub)
    return names


def refuse_unknown_params(request: Request) -> None:
    route = request.scope.get("route")
    if route is None or not hasattr(route, "dependant"):
        return
    known = _query_names(route.dependant)
    unknown = sorted(set(request.query_params) - known)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"This list does not take {', '.join(unknown)}. It takes: {', '.join(sorted(known))}.",
        )
