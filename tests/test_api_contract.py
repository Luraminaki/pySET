"""Contract tests: what the frontend and the deployment rely on, pinned.

Shipped configuration files, gunicorn configs, the response keys the frontend reads, the wire
values of statuses and errors, the session checks of every endpoint and the configured limits.
"""

# pylint: disable=redefined-outer-name  # pytest injects fixtures by parameter name

import ast
import importlib
import inspect
import json
import runpy
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest
from gunicorn.config import KNOWN_SETTINGS

from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.misc.models import AppConfig
from pyset.modules.web.models import ApiError
from pyset.view_model_app import ViewModelApp
from tests.api_support import (
    GAME_ID,
    GAME_SECRET,
    api_url,
    body,
    create_game,
    post_text,
)
from tests.game_support import ALICE, BOB

if TYPE_CHECKING:
    from collections.abc import Callable

    from flask.testing import FlaskClient

#: Root of the repository, where the shipped configuration files live.
REPO_ROOT = Path(__file__).resolve().parent.parent
#: Configuration files shipped with the repository.
SHIPPED_CONFIGS = ("config.json", "config.test.json")
#: Gunicorn configuration files (the Render deployment and local development).
GUNICORN_CONFIGS = ("gunicorn/render_app.py", "gunicorn/dev_app.py")
#: A game id no test creates.
UNKNOWN_GAME_ID = "nope"
#: Cards no grid ever shows: a well-formed set that reaches the session checks.
ABSENT_SET = [999, 998, 997]

#: Keys of one ``players_stats`` entry that the frontend components read.
PLAYER_STATS_KEYS = {
    "name",
    "color",
    "is_ai",
    "difficulty",
    "number_invalid_sets",
    "number_valid_sets",
    "valid_sets",
    "average_answers_time",
    "answers_time",
}
#: Keys of one ``get_running_games`` entry that the frontend reads.
RUNNING_GAME_KEYS = {"game_id", "has_secret"}
#: ``get_config`` keys the frontend reads (stores/game.js, components).
CONFIG_KEYS = {
    "version",
    "MAX_SESSIONS",
    "MAX_PLAYERS",
    "PLAYER_NAME_MAX_CHARS",
    "SUBMIT_TIMEOUT_SECONDS",
    "PENALTY_TIMEOUT_SECONDS",
}

#: Every endpoint working on a session, with the fields it needs besides the session's own.
SESSION_ENDPOINTS: "tuple[tuple[Callable[..., object], dict[str, object]], ...]" = (
    (ViewModelApp.remove_player, {"name": ALICE}),
    (ViewModelApp.add_player, {"name": BOB}),
    (ViewModelApp.get_players_infos, {}),
    (ViewModelApp.submit_set, {"playerName": ALICE, "set": ABSENT_SET}),
    (ViewModelApp.apply_penalty, {"playerName": ALICE}),
    (ViewModelApp.change_game_state, {"enablePause": False}),
    (ViewModelApp.reset_game, {"hard": True}),
    (ViewModelApp.get_game, {}),
    (ViewModelApp.get_game_state, {}),
    (ViewModelApp.get_hints, {}),
)
#: Errors of the session checks: a correct request must get none of them.
SESSION_CHECK_ERRORS = {
    ApiError.INVALID_GAME_ID,
    ApiError.GAME_ID_DOES_NOT_EXIST,
    ApiError.INVALID_SECRET,
    ApiError.PARAMS_ERROR,
}


class SessionCase(NamedTuple):
    """One session-check case: the credentials sent, and the error they must get."""

    case_id: str
    game_id: str
    game_secret: str
    #: None when the request must pass the checks.
    expected: ApiError | None


#: The session-check cases, against GAME_ID protected by GAME_SECRET.
SESSION_CASES = (
    SessionCase("missing-id", "", GAME_SECRET, ApiError.INVALID_GAME_ID),
    SessionCase("unknown-game", UNKNOWN_GAME_ID, GAME_SECRET, ApiError.GAME_ID_DOES_NOT_EXIST),
    SessionCase("wrong-secret", GAME_ID, "wrong", ApiError.INVALID_SECRET),
    SessionCase("right-secret", GAME_ID, GAME_SECRET, None),
)


# --- Wire values --------------------------------------------------------------------------------


def test_status_and_error_wire_values_are_pinned() -> None:
    """The strings the frontend compares against: renaming an enum member must not change them."""
    assert [status.name for status in StatusFunction] == [
        "SUCCESS",
        "FAIL",
        "ONGOING",
        "DONE",
        "ERROR",
        "WARNING",
    ]
    assert [error.value for error in ApiError] == [
        "PARAMS_ERROR",
        "MAX_SESSIONS_REACHED",
        "INVALID_GAME_ID",
        "GAME_ID_DOES_NOT_EXIST",
        "NOT_ALLOWED",
        "INVALID_PLAYER_NAME",
        "PLAYER_NOT_FOUND",
        "PLAYER_UNDER_PENALTY",
        "CARDS_NOT_FOUND",
        "INVALID_SECRET",
        "NOT_FOUND",
        "INTERNAL_ERROR",
    ]


# --- Shipped configuration ----------------------------------------------------------------------


@pytest.mark.parametrize("name", SHIPPED_CONFIGS)
def test_shipped_config_validates_with_known_keys_only(name: str) -> None:
    """Each shipped config file loads, and every key in it is one AppConfig reads.

    An unknown key would be silently ignored (``extra="ignore"``): a typo would go unnoticed.
    """
    text = (REPO_ROOT / name).read_text(encoding="utf-8")

    config = AppConfig.model_validate_json(text)

    unknown_keys = set(json.loads(text)) - set(config.model_dump(by_alias=True))
    assert not unknown_keys


# --- Gunicorn configuration ---------------------------------------------------------------------


def _gunicorn_settings(name: str) -> dict[str, object]:
    """Runs a gunicorn config file and returns its module-level names.

    Args:
        name: The file, relative to the repository root.

    Returns:
        dict[str, object]: Its settings, by name (dunder names left out).
    """
    namespace = runpy.run_path(str(REPO_ROOT / name))
    return {key: value for key, value in namespace.items() if not key.startswith("__")}


@pytest.mark.parametrize("name", GUNICORN_CONFIGS)
def test_gunicorn_config_names_are_all_gunicorn_settings(name: str) -> None:
    """A misspelled setting would be ignored by gunicorn without a word."""
    known = {setting.name for setting in KNOWN_SETTINGS}

    assert set(_gunicorn_settings(name)) <= known


@pytest.mark.parametrize("name", GUNICORN_CONFIGS)
def test_gunicorn_wsgi_app_resolves(name: str) -> None:
    """``wsgi_app`` names a real factory, called with arguments it accepts, on the real config."""
    settings = _gunicorn_settings(name)
    module_name, call_source = str(settings["wsgi_app"]).split(":", 1)
    call = ast.parse(call_source, mode="eval").body
    assert isinstance(call, ast.Call)
    assert isinstance(call.func, ast.Name)
    args = [ast.literal_eval(arg) for arg in call.args]
    kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords if kw.arg}

    factory = getattr(importlib.import_module(module_name), call.func.id)
    _ = inspect.signature(factory).bind(*args, **kwargs)

    # gunicorn chdirs first: the config path is relative to that directory.
    config_path = (REPO_ROOT / str(settings["chdir"]) / args[0]).resolve()
    assert config_path == REPO_ROOT / SHIPPED_CONFIGS[0]


# --- Response keys the frontend reads -----------------------------------------------------------


def _start_and_pick_a_set(client: "FlaskClient") -> dict[str, object]:
    """Starts GAME_ID and builds a submit_set payload with a valid set.

    Args:
        client: The test client.

    Returns:
        dict[str, object]: The payload fields.
    """
    auth = {"gameID": GAME_ID}
    _ = post_text(client, ViewModelApp.change_game_state, auth)
    hints = post_text(client, ViewModelApp.get_hints, auth)
    return {"playerName": ALICE, "set": hints["sets"][0]}


#: (endpoint, payload fields or a builder of them, keys the frontend reads in its answer).
FRONTEND_READS: "tuple[tuple[Callable[..., object], object, set[str]], ...]" = (
    (ViewModelApp.init_set_game, {}, {"status", "error"}),
    (ViewModelApp.get_game_state, {}, {"status", "game_state"}),
    (ViewModelApp.get_players_infos, {}, {"status", "players_stats"}),
    (ViewModelApp.add_player, {"name": BOB, "color": "#00ff00"}, {"status", "error"}),
    (ViewModelApp.remove_player, {"name": ALICE}, {"status", "error"}),
    (ViewModelApp.get_game, {}, {"status", "grid", "draw_pile", "game_state"}),
    (ViewModelApp.change_game_state, {"enablePause": False}, {"status", "game_state"}),
    (ViewModelApp.reset_game, {"hard": False}, {"status", "error"}),
    (ViewModelApp.submit_set, _start_and_pick_a_set, {"status", "is_valid", "error"}),
    (ViewModelApp.apply_penalty, {"playerName": ALICE}, {"status", "error"}),
    (ViewModelApp.get_hints, {}, {"status", "sets"}),
)


@pytest.fixture
def game_client(client: "FlaskClient") -> "FlaskClient":
    """A client on an app holding GAME_ID (NEW) with ALICE in it.

    Args:
        client: The test client.

    Returns:
        FlaskClient: The same client.
    """
    _ = post_text(client, ViewModelApp.init_set_game, {"gameID": GAME_ID})
    _ = post_text(client, ViewModelApp.add_player, {"gameID": GAME_ID, "name": ALICE})
    return client


@pytest.mark.parametrize(
    ("endpoint", "fields", "keys"), FRONTEND_READS, ids=[row[0].__name__ for row in FRONTEND_READS]
)
def test_endpoint_answers_with_the_keys_the_frontend_reads(
    game_client: "FlaskClient",
    endpoint: "Callable[..., object]",
    fields: object,
    keys: set[str],
) -> None:
    """Each endpoint takes a text/plain JSON body and answers SUCCESS with the keys read."""
    payload = fields(game_client) if callable(fields) else fields
    assert isinstance(payload, dict)

    data = post_text(game_client, endpoint, {"gameID": GAME_ID} | payload)

    assert data["status"] == StatusFunction.SUCCESS.name, data
    assert keys <= set(data)


def test_players_stats_hold_the_keys_the_frontend_reads(game_client: "FlaskClient") -> None:
    """Each roster entry has what PlayerScore/Timers/PlayerCRUD display."""
    data = post_text(game_client, ViewModelApp.get_players_infos, {"gameID": GAME_ID})

    assert set(data["players_stats"][0]) >= PLAYER_STATS_KEYS


def test_running_games_hold_the_keys_the_frontend_reads(game_client: "FlaskClient") -> None:
    """Each listed game has its id and whether it is protected."""
    data = game_client.get(api_url(ViewModelApp.get_running_games)).get_json()

    assert data["status"] == StatusFunction.SUCCESS.name
    assert set(data["games"][0]) >= RUNNING_GAME_KEYS


def test_config_holds_the_keys_the_frontend_reads(client: "FlaskClient") -> None:
    """get_config has every key the frontend reads, version included."""
    data = client.get(api_url(ViewModelApp.get_config)).get_json()

    assert set(data) >= CONFIG_KEYS


# --- Session checks -----------------------------------------------------------------------------


@pytest.mark.parametrize("case", SESSION_CASES, ids=[case.case_id for case in SESSION_CASES])
@pytest.mark.parametrize(
    "endpoint_fields", SESSION_ENDPOINTS, ids=[row[0].__name__ for row in SESSION_ENDPOINTS]
)
def test_every_session_endpoint_checks_the_session(
    vm: ViewModelApp,
    endpoint_fields: "tuple[Callable[..., object], dict[str, object]]",
    case: SessionCase,
) -> None:
    """Missing id, unknown game and wrong secret are refused; the right secret gets through."""
    endpoint, fields = endpoint_fields
    _ = create_game(vm, ALICE, game_secret=GAME_SECRET)

    resp = endpoint(vm, body(game_id=case.game_id, game_secret=case.game_secret, **fields))

    error = getattr(resp, "error", "")
    if case.expected is None:
        assert error not in SESSION_CHECK_ERRORS
    else:
        assert error == case.expected


# --- Limits -------------------------------------------------------------------------------------


def test_max_sessions_is_enforced(vm: ViewModelApp) -> None:
    """MAX_SESSIONS games can be created, not one more."""
    for index in range(vm.config.max_sessions):
        assert vm.init_set_game(body(game_id=f"game-{index}")).status == StatusFunction.SUCCESS.name

    resp = vm.init_set_game(body(game_id=UNKNOWN_GAME_ID))

    assert resp.error == ApiError.MAX_SESSIONS_REACHED


def test_max_players_is_enforced(vm: ViewModelApp) -> None:
    """MAX_PLAYERS players can join a game, not one more."""
    names = [f"player{index}" for index in range(vm.config.max_players + 1)]
    _ = create_game(vm, *names[:-1])

    resp = vm.add_player(body(name=names[-1]))

    assert resp.status == StatusFunction.ERROR.name
    assert len(resp.model_dump()["players_stats"]) == vm.config.max_players
