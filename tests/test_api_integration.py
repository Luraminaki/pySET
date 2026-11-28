"""End-to-end tests hitting the real Flask app: routing, hardening, wire format."""

import json
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyset import server_app
from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.web.app_factory import API_ROUTE_PREFIX, NOT_FOUND_TEMPLATE
from pyset.modules.web.models import ApiError
from pyset.view_model_app import ViewModelApp
from tests.api_support import (
    ADMIN_SECRET,
    GAME_ID,
    INDEX_PAGE,
    NOT_FOUND_PAGE,
    TEXT_PLAIN,
    api_url,
    post_text,
)
from tests.game_support import ALICE

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask.testing import FlaskClient

#: Origins of the Nuxt dev server, which calls the backend from another port: every host
#: ``flask/assets/helpers.js`` treats as local, and IPv6's loopback.
DEV_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://localhost",
    "http://0.0.0.0:3000",
    "http://[::1]:3000",
)
#: Origins that must not be allowed to call the API from a browser.
FOREIGN_ORIGINS = (
    "https://evil.example",
    "http://localhost.evil.example",
    "http://0.0.0.0.evil.example",
    "http://[::1].evil.example",
    "null",
)
#: Endpoints taking no parameter.
NO_PARAMS_ENDPOINTS: "tuple[Callable[..., object], ...]" = (
    ViewModelApp.get_version,
    ViewModelApp.get_config,
    ViewModelApp.get_status_enum,
    ViewModelApp.get_running_games,
)


def test_get_config_endpoint_excludes_secret(client: "FlaskClient") -> None:
    """GET get_config is the flat public config, without the secret."""
    data = client.get(api_url(ViewModelApp.get_config)).get_json()

    assert "secret" not in data
    assert "MAX_SESSIONS" in data


def test_full_game_flow_over_http(client: "FlaskClient") -> None:
    """Create, join, start and get hints, with text/plain bodies like the frontend."""
    success = StatusFunction.SUCCESS.name
    auth = {"gameID": GAME_ID, "gameSecret": ""}
    assert post_text(client, ViewModelApp.init_set_game, auth)["status"] == success

    body = post_text(client, ViewModelApp.add_player, auth | {"name": ALICE})
    assert body["status"] == success
    assert body["players_stats"][0]["name"] == ALICE

    body = post_text(client, ViewModelApp.change_game_state, auth | {"enablePause": False})
    assert body["status"] == success
    # At least the 12 standard cards, in rows of 3: more if the deal held no set.
    assert len(body["grid"]) >= 4
    assert all(len(row) == 3 for row in body["grid"])

    body = post_text(client, ViewModelApp.get_hints, auth)
    assert body["sets"]


def test_delete_running_games_over_http(client: "FlaskClient") -> None:
    """The admin wipe works over HTTP with the configured secret only."""
    _ = post_text(client, ViewModelApp.init_set_game, {"gameID": GAME_ID})

    wrong = post_text(client, ViewModelApp.delete_running_games, {"secret": "wrong"})
    assert wrong["error"] == ApiError.NOT_ALLOWED

    right = post_text(client, ViewModelApp.delete_running_games, {"secret": ADMIN_SECRET})
    assert right["status"] == StatusFunction.SUCCESS.name
    assert client.get(api_url(ViewModelApp.get_running_games)).get_json()["games"] == []


def test_a_body_without_content_type_is_accepted(client: "FlaskClient") -> None:
    """A raw body with no Content-Type at all is read as JSON too."""
    resp = client.post(api_url(ViewModelApp.init_set_game), data=json.dumps({"gameID": GAME_ID}))

    assert resp.get_json()["status"] == StatusFunction.SUCCESS.name


# --- Routing ------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [f"{API_ROUTE_PREFIX}/no_such_endpoint/", "/api/elsewhere"])
def test_an_unknown_api_path_is_a_json_404(client: "FlaskClient", path: str) -> None:
    """A typo'd endpoint answers 404 with the error envelope, not the 404 page with a 200."""
    resp = client.post(path, data="{}", content_type=TEXT_PLAIN)

    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert resp.get_json() == {"status": StatusFunction.ERROR.name, "error": ApiError.NOT_FOUND}


def test_an_unknown_page_is_the_404_page_with_a_404(client: "FlaskClient") -> None:
    """A non-API unknown path serves the frontend's 404 page, with status 404."""
    resp = client.get("/no/such/page")

    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert resp.get_data(as_text=True) == NOT_FOUND_PAGE


def test_the_404_handler_is_not_a_route(client: "FlaskClient") -> None:
    """The 404 page is only an error answer: GET /not_found/ isn't a 200."""
    resp = client.get("/not_found/")

    assert resp.status_code == HTTPStatus.NOT_FOUND


def test_the_index_is_served(client: "FlaskClient") -> None:
    """/ serves the frontend's entry point."""
    resp = client.get("/")

    assert resp.status_code == HTTPStatus.OK
    assert resp.get_data(as_text=True) == INDEX_PAGE


@pytest.mark.parametrize("endpoint", NO_PARAMS_ENDPOINTS, ids=lambda func: func.__name__)
def test_a_body_sent_to_an_endpoint_without_parameters_is_ignored(
    client: "FlaskClient", endpoint: "Callable[..., object]"
) -> None:
    """A stray body doesn't crash an endpoint that takes no parameter."""
    data = post_text(client, endpoint, {"gameID": GAME_ID})

    assert data.get("error") != ApiError.INTERNAL_ERROR


# --- Hardening ----------------------------------------------------------------------------------


def test_a_body_over_the_size_limit_is_refused(client: "FlaskClient") -> None:
    """A body past MAX_CONTENT_LENGTH is a 413 with the error envelope, never read."""
    payload = json.dumps({"gameID": GAME_ID, "name": "x" * server_app.MAX_CONTENT_LENGTH})

    resp = client.post(api_url(ViewModelApp.init_set_game), data=payload, content_type=TEXT_PLAIN)

    assert resp.status_code == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    assert resp.get_json()["error"] == ApiError.PARAMS_ERROR


@pytest.mark.parametrize("origin", DEV_ORIGINS)
def test_cors_allows_the_local_dev_server(client: "FlaskClient", origin: str) -> None:
    """The Nuxt dev server on a local host name, any port, may call the API."""
    resp = client.get(api_url(ViewModelApp.get_config), headers={"Origin": origin})

    assert resp.headers.get("Access-Control-Allow-Origin") == origin


@pytest.mark.parametrize("origin", FOREIGN_ORIGINS)
def test_cors_refuses_other_origins(client: "FlaskClient", origin: str) -> None:
    """Any other site gets no CORS header, so browsers won't let it read the answers."""
    resp = client.get(api_url(ViewModelApp.get_config), headers={"Origin": origin})

    assert "Access-Control-Allow-Origin" not in resp.headers


def test_same_origin_requests_need_no_cors(client: "FlaskClient") -> None:
    """Production is same-origin: a request without Origin is served as before."""
    resp = client.get(api_url(ViewModelApp.get_config))

    assert resp.status_code == HTTPStatus.OK
    assert "Access-Control-Allow-Origin" not in resp.headers


@pytest.mark.parametrize("make_dist", [None, "file"], ids=["missing", "not-a-directory"])
def test_a_missing_frontend_build_is_a_file_not_found_error(
    config_file: "Path", tmp_path: "Path", make_dist: str | None
) -> None:
    """No built frontend directory: create_app fails with FileNotFoundError naming it."""
    dist = tmp_path / "no-dist"
    if make_dist:
        _ = dist.write_text(NOT_FOUND_TEMPLATE, encoding="utf-8")

    with pytest.raises(FileNotFoundError, match=dist.name):
        _ = server_app.create_app(str(config_file), dist_path=str(dist))


def test_a_relative_frontend_path_serves_the_pages(config_file: "Path", dist_path: "Path") -> None:
    """A dist path relative to the working directory is found, not read against the package."""
    relative = dist_path.relative_to(Path.cwd())
    app = server_app.create_app(str(config_file), dist_path=str(relative))

    resp = app.test_client().get("/")

    assert resp.status_code == HTTPStatus.OK
    assert resp.get_data(as_text=True) == INDEX_PAGE


def test_a_frontend_build_without_its_404_page_is_refused(
    config_file: "Path", dist_path: "Path"
) -> None:
    """A build missing ``404.html`` fails at startup, not with a 500 on the first unknown page."""
    (dist_path / NOT_FOUND_TEMPLATE).unlink()

    with pytest.raises(FileNotFoundError, match=NOT_FOUND_TEMPLATE):
        _ = server_app.create_app(str(config_file), dist_path=str(dist_path))
