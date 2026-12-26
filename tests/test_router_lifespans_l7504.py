"""L-general-7504: including the route modules does not nest a lifespan per module."""

from tessellate.api import app as app_module


def test_the_apps_lifespan_is_not_wrapped_by_the_routers():
    app = app_module.create_app(lazy_routes=True)
    before = app.router.lifespan_context
    app_module.load_all_routes(app)
    assert app.router.lifespan_context is before


def test_no_route_module_has_a_lifespan_that_would_be_dropped():
    """One that wants startup or shutdown work goes in `create_app`'s own `lifespan`."""
    for row in app_module.ROUTER_ROWS:
        router = row.router()
        assert not router.on_startup and not router.on_shutdown, row.module
        # Nested includes wrap the default in `merged_lifespan`; a module's own would carry its own name.
        assert type(router.lifespan_context).__name__ == "_DefaultLifespan" or router.lifespan_context.__name__ == "merged_lifespan", row.module
