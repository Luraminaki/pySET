"""Constants and helpers shared by the API tests (view model, HTTP and contract tests)."""

import json
from http import HTTPStatus
from typing import TYPE_CHECKING

from pyset.modules.web.app_factory import API_ROUTE_PREFIX
from tests.game_support import ALICE

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask.testing import FlaskClient

    from pyset.modules.game.game import Game
    from pyset.view_model_app import ViewModelApp

#: Admin secret of the test configuration (``delete_running_games``).
ADMIN_SECRET = "top-secret"
#: Test configuration, by ``config.json`` key: a small session cap and no penalty delay, so a
#: player may submit again right after a wrong set.
UNIT_CONFIG: dict[str, object] = {
    "service_id": "pySET-test",
    "version": "0.0.0-test",
    "MAX_SESSIONS": 5,
    "SESSION_NAME_MAX_CHARS": 36,
    "SESSION_TTL_SECONDS": 1800,
    "MAX_PLAYERS": 4,
    "PLAYER_NAME_MAX_CHARS": 12,
    "PENALTY_TIMEOUT_SECONDS": 0,
    "secret": ADMIN_SECRET,
}
#: Game every scenario plays in.
GAME_ID = "g1"
#: Secret protecting the game of the secret scenarios.
GAME_SECRET = "letmein"
#: A color as the frontend's ``<input type="color">`` sends it: lower-case ``#rrggbb``.
PLAYER_COLOR = "#ff00aa"
#: How the frontend's fetch sends its JSON bodies: no Content-Type set, so the browser's default.
TEXT_PLAIN = "text/plain;charset=UTF-8"
#: Content of the placeholder frontend pages.
INDEX_PAGE = "<html>index</html>"
NOT_FOUND_PAGE = "<html>404</html>"


def body(game_id: str = GAME_ID, game_secret: str = "", **fields: object) -> str:
    """Builds the JSON payload of a session endpoint.

    Args:
        game_id: The ``gameID``.
        game_secret: The ``gameSecret``.
        **fields: The endpoint's own fields, by wire name.

    Returns:
        str: The payload.
    """
    return json.dumps({"gameID": game_id, "gameSecret": game_secret} | fields)


def session_game(vm: "ViewModelApp", game_id: str = GAME_ID) -> "Game":
    """Returns the game of a session.

    Args:
        vm: The view model.
        game_id: The session.

    Returns:
        Game: Its game.
    """
    session = vm.sessions.get(game_id)
    assert session is not None, f"no session {game_id}"
    return session.game


def create_game(vm: "ViewModelApp", *players: str, game_secret: str = "") -> "Game":
    """Creates GAME_ID through the API and adds players to it.

    Args:
        vm: The view model.
        *players: Names of the players to add, in order. Defaults to ALICE alone.
        game_secret: Secret protecting the game.

    Returns:
        Game: The game, still NEW.
    """
    _ = vm.init_set_game(body(game_secret=game_secret))
    for name in players or (ALICE,):
        _ = vm.add_player(body(game_secret=game_secret, name=name))
    return session_game(vm)


def start_game(vm: "ViewModelApp", *players: str) -> "Game":
    """Creates GAME_ID with players and starts it through the API.

    Args:
        vm: The view model.
        *players: Names of the players to add. Defaults to ALICE alone.

    Returns:
        Game: The RUNNING game.
    """
    game = create_game(vm, *players)
    _ = vm.change_game_state(body(enablePause=False))
    return game


def submit(vm: "ViewModelApp", cards: list[int], player: str = ALICE) -> dict[str, object]:
    """Submits a set to GAME_ID through the API.

    Args:
        vm: The view model.
        cards: The cards.
        player: Who submits.

    Returns:
        dict[str, object]: The response, as sent on the wire.
    """
    return vm.submit_set(body(playerName=player, set=cards)).model_dump()


def api_url(endpoint: "Callable[..., object]") -> str:
    """Builds the URL the frontend calls for an endpoint (with its trailing slash).

    Args:
        endpoint: The ViewModelApp method.

    Returns:
        str: The URL.
    """
    return f"{API_ROUTE_PREFIX}/{endpoint.__name__}/"


def post_text(client: "FlaskClient", endpoint: "Callable[..., object]", payload: object) -> dict:
    """POSTs a JSON body the way the frontend does (text/plain).

    Args:
        client: The test client.
        endpoint: The ViewModelApp method.
        payload: The body, before JSON encoding.

    Returns:
        dict: The decoded JSON response.
    """
    resp = client.post(api_url(endpoint), data=json.dumps(payload), content_type=TEXT_PLAIN)
    assert resp.status_code == HTTPStatus.OK
    return resp.get_json()
