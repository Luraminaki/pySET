#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import inspect
import logging
from functools import wraps
from http import HTTPStatus
from typing import TYPE_CHECKING, ClassVar, NoReturn

from flask import Response, render_template, request
from flask_classful import (  # pyright: ignore[reportMissingTypeStubs]  # ships no typing
    FlaskView,
    route,
)
from werkzeug.exceptions import NotFound

from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.web.api_export import is_exported
from pyset.modules.web.models import ApiError, ApiResponse

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask import Flask
    from flask.typing import ResponseReturnValue
    from pydantic import BaseModel
    from werkzeug.exceptions import HTTPException

    from pyset.view_model_app import ViewModelApp

logger = logging.getLogger(__name__)

#: Where :class:`AppView` registers the API endpoints.
API_ROUTE_PREFIX = "/api/app"
#: Paths answered with JSON errors instead of the frontend's 404 page.
API_PATH_PREFIX = "/api/"
#: Page of the built frontend served for unknown non-API paths.
NOT_FOUND_TEMPLATE = "404.html"
#: Where Nuxt writes its build assets, named by content hash: a deploy gives a changed file a
#: new name, so a cached copy can never go stale.
HASHED_ASSETS_PATH_PREFIX = "/_nuxt/"
#: Nuxt's build manifests, under the assets directory but not hashed (``latest.json`` is
#: rewritten in place by every deploy), so they are revalidated like the pages.
BUILD_MANIFEST_PATH_PREFIX = f"{HASHED_ASSETS_PATH_PREFIX}builds/"
#: How long browsers and proxies keep a hashed asset, in seconds: one year, the conventional
#: maximum (RFC 9111 advises against more), i.e. for good given how often the site is deployed.
HASHED_ASSET_MAX_AGE = 365 * 24 * 60 * 60
#: Answers a hashed asset path may be cached with: an error page must never be kept for a year.
_CACHEABLE_ASSET_STATUSES = frozenset(
    {HTTPStatus.OK, HTTPStatus.PARTIAL_CONTENT, HTTPStatus.NOT_MODIFIED}
)


class AppView(FlaskView):
    """Base of the Flask-Classful view serving the API endpoints (see :func:`register_api`)."""

    route_base: ClassVar[str] = ""
    route_prefix: ClassVar[str] = ""
    default_methods: ClassVar[list[str]] = ["POST", "GET", "PUT", "DELETE"]


class TemplateView(FlaskView):
    """Flask-Classful view serving the frontend's entry point."""

    route_base: ClassVar[str] = ""
    route_prefix: ClassVar[str] = ""
    default_methods: ClassVar[list[str]] = ["GET"]

    @route("/")
    def index(self) -> str:
        """Serves the frontend's entry point.

        Returns:
            str: Rendered ``index.html``.
        """
        return render_template("index.html")


def _json_response(payload: "BaseModel", status: int = HTTPStatus.OK) -> Response:
    """Serializes a response model.

    Args:
        payload (BaseModel): The response.
        status (int, optional): HTTP status. Defaults to 200.

    Returns:
        Response: The JSON response.
    """
    return Response(
        payload.model_dump_json(by_alias=True), status=status, mimetype="application/json"
    )


def handle_http_error(error: "HTTPException") -> "ResponseReturnValue":
    """Answers an HTTP error (unknown path, body too large...) raised while routing a request.

    Args:
        error (HTTPException): The error.

    Returns:
        ResponseReturnValue: Under ``/api/``, the JSON error envelope; elsewhere the frontend's
        404 page for a 404, else Werkzeug's own error page. The HTTP status is kept.
    """
    code = error.code or HTTPStatus.INTERNAL_SERVER_ERROR
    if request.path.startswith(API_PATH_PREFIX):
        api_error = ApiError.NOT_FOUND if code == HTTPStatus.NOT_FOUND else ApiError.PARAMS_ERROR
        if code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            api_error = ApiError.INTERNAL_ERROR
        return _json_response(ApiResponse(status=StatusFunction.ERROR.name, error=api_error), code)
    if code == HTTPStatus.NOT_FOUND:
        return render_template(NOT_FOUND_TEMPLATE), code
    return error


def set_cache_headers(response: Response) -> Response:
    """Sets the ``Cache-Control`` of every answer, decided by the request's path.

    API answers are live game state, never stored. Hashed build assets are kept for good. Every
    other file (pages, 404 answers, favicon, images, Nuxt's manifests) may change under the same
    name on a deploy, so caches must revalidate it. Compression is left to the proxy in front.

    Args:
        response (Response): The answer about to be sent.

    Returns:
        Response: The same answer, its ``Cache-Control`` replaced.
    """
    path = request.path
    if path.startswith(API_PATH_PREFIX):
        response.headers["Cache-Control"] = "no-store"
    elif (
        path.startswith(HASHED_ASSETS_PATH_PREFIX)
        and not path.startswith(BUILD_MANIFEST_PATH_PREFIX)
        and response.status_code in _CACHEABLE_ASSET_STATUSES
    ):
        response.headers["Cache-Control"] = f"public, max-age={HASHED_ASSET_MAX_AGE}, immutable"
    else:
        response.headers["Cache-Control"] = "no-cache"
    return response


def _endpoint(method: "Callable[..., BaseModel]") -> "Callable[[AppView], Response]":
    """Wraps an exported, bound API method into a Flask-Classful view method.

    Whether `method` takes the request body is decided once, here, from its signature.

    Args:
        method (Callable[..., BaseModel]): The bound API method.

    Returns:
        Callable[[AppView], Response]: The view method.
    """
    takes_params = len(inspect.signature(method).parameters) > 0

    @wraps(method)
    def wrapper(_view: AppView) -> Response:
        """Calls `method` with the current request's body and serializes its result.

        Args:
            _view (AppView): The Flask-Classful view instance (unused: the API object is shared).

        Returns:
            Response: The JSON-serialized result.
        """
        if request.args:
            logger.warning(
                "%s -- Reached with URL params %s -- (Not supported)",
                request.endpoint,
                list(request.args),
            )

        # Read outside the try: a body over MAX_CONTENT_LENGTH raises a 413 for Flask to answer.
        args = (request.get_data(),) if takes_params else ()
        try:
            result = method(*args)
        except Exception:  # pylint: disable=broad-exception-caught  # last-resort API handler
            logger.exception("%s -- Request handling failed", request.endpoint)
            result = ApiResponse(status=StatusFunction.ERROR.name, error=ApiError.INTERNAL_ERROR)
        return _json_response(result)

    return wrapper


def register_api(app: "Flask", api: "ViewModelApp") -> None:
    """Serves every :func:`~pyset.modules.web.api_export.export`-ed method of `api`.

    Each app gets its own :class:`AppView` subclass, so apps never share endpoints.

    Args:
        app (Flask): The application.
        api (ViewModelApp): The API object.
    """
    endpoints = {
        name: _endpoint(method) for name, method in inspect.getmembers(api, predicate=is_exported)
    }
    view = type(AppView.__name__, (AppView,), endpoints)
    view.register(app, route_prefix=API_ROUTE_PREFIX)
    # Any other /api/ path, whatever the method: a 404 (the static route would answer a POST
    # with a 405), which handle_http_error turns into the JSON envelope.
    for rule, defaults in (
        (f"{API_PATH_PREFIX}<path:_path>", None),
        (API_PATH_PREFIX, {"_path": ""}),
    ):
        app.add_url_rule(
            rule,
            endpoint=_unknown_api_path.__name__,
            view_func=_unknown_api_path,
            defaults=defaults,
            methods=AppView.default_methods,
        )


def _unknown_api_path(_path: str) -> NoReturn:
    """Answers any /api/ path no endpoint serves.

    Args:
        _path (str): The rest of the path.

    Raises:
        NotFound: Always.
    """
    raise NotFound
