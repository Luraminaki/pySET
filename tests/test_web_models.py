"""Request validation (pyset.modules.web.models) through the API: bad input is PARAMS_ERROR."""

import json
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.misc.models import AppConfig
from pyset.modules.web.models import (
    DEFAULT_PLAYER_COLOR,
    SET_SIZE,
    AddPlayerRequest,
    ApiError,
    BaseGameRequest,
    RequestLimits,
)
from tests.api_support import GAME_ID, PLAYER_COLOR, UNIT_CONFIG, body, start_game, submit
from tests.game_support import ALICE, first_set

if TYPE_CHECKING:
    from pyset.view_model_app import ViewModelApp

#: Configured limits of the test configuration.
NAME_MAX = AppConfig.model_validate(UNIT_CONFIG).player_name_max_chars
SESSION_MAX = AppConfig.model_validate(UNIT_CONFIG).session_name_max_chars
#: Shortest game id the frontend lets through (``minIDLength`` in ``stores/game.js``).
FRONTEND_MIN_GAME_ID_CHARS = 3


def _add_player(
    vm: "ViewModelApp", name: str, color: str = DEFAULT_PLAYER_COLOR
) -> dict[str, object]:
    """Creates GAME_ID and adds a player to it.

    Args:
        vm: The view model.
        name: The player's name.
        color: The player's color.

    Returns:
        dict[str, object]: The add_player response.
    """
    _ = vm.init_set_game(body())
    return vm.add_player(body(name=name, color=color)).model_dump()


# --- Colors -------------------------------------------------------------------------------------


@pytest.mark.parametrize("color", [DEFAULT_PLAYER_COLOR, PLAYER_COLOR, "#ABCdef"])
def test_hex_colors_are_accepted(vm: "ViewModelApp", color: str) -> None:
    """``#rrggbb`` in either case, as ``<input type="color">`` sends it, is stored as is."""
    resp = _add_player(vm, name=ALICE, color=color)

    assert resp["status"] == StatusFunction.SUCCESS.name
    assert vm.get_players_infos(body()).model_dump()["players_stats"][0]["color"] == color


@pytest.mark.parametrize(
    "color",
    [
        "red",
        "#fff",
        "#12345g",
        "#0000000",
        "#000000\n",
        "#000000;background:url(https://example.invalid)",
        "",
    ],
)
def test_anything_but_a_hex_color_is_refused(vm: "ViewModelApp", color: str) -> None:
    """The color lands in a style attribute: only ``#rrggbb`` gets through (CSS injection)."""
    resp = _add_player(vm, name=ALICE, color=color)

    assert resp["error"] == ApiError.PARAMS_ERROR
    assert vm.get_players_infos(body()).model_dump()["players_stats"] == []


# --- Names --------------------------------------------------------------------------------------


def test_a_player_name_at_the_limit_is_accepted(vm: "ViewModelApp") -> None:
    """The frontend's longest name (PLAYER_NAME_MAX_CHARS) gets through."""
    name = "x" * NAME_MAX

    resp = _add_player(vm, name=name)

    assert resp["status"] == StatusFunction.SUCCESS.name


def test_a_player_name_over_the_limit_is_refused_not_truncated(vm: "ViewModelApp") -> None:
    """A too-long name is refused: a truncated one could never be removed under its own name."""
    resp = _add_player(vm, name="x" * (NAME_MAX + 1))

    assert resp["error"] == ApiError.PARAMS_ERROR
    assert vm.get_players_infos(body()).model_dump()["players_stats"] == []


def test_a_blank_player_name_is_refused(vm: "ViewModelApp") -> None:
    """Whitespace is no name."""
    resp = _add_player(vm, name="   ")

    assert resp["error"] == ApiError.PARAMS_ERROR


def test_a_player_name_is_stripped(vm: "ViewModelApp") -> None:
    """Surrounding whitespace is dropped, so the name compares equal to the frontend's."""
    resp = _add_player(vm, name=f"  {ALICE} ")

    assert resp["status"] == StatusFunction.SUCCESS.name
    assert vm.remove_player(body(name=ALICE)).status == StatusFunction.SUCCESS.name


# --- Game id and secret -------------------------------------------------------------------------


@pytest.mark.parametrize("length", [FRONTEND_MIN_GAME_ID_CHARS, SESSION_MAX])
def test_game_ids_the_frontend_allows_are_accepted(vm: "ViewModelApp", length: int) -> None:
    """Every game id length the frontend lets through creates a game."""
    resp = vm.init_set_game(body(game_id="g" * length))

    assert resp.status == StatusFunction.SUCCESS.name


def test_a_game_id_over_the_limit_is_refused_not_truncated(vm: "ViewModelApp") -> None:
    """A too-long id is refused instead of silently naming another game."""
    resp = vm.init_set_game(body(game_id="g" * (SESSION_MAX + 1)))

    assert resp.error == ApiError.PARAMS_ERROR
    assert len(vm.sessions) == 0


def test_a_game_secret_over_the_limit_is_refused_not_truncated(vm: "ViewModelApp") -> None:
    """A too-long secret is refused: truncated, a shorter wrong secret would match it."""
    resp = vm.init_set_game(body(game_secret="s" * (SESSION_MAX + 1)))

    assert resp.error == ApiError.PARAMS_ERROR
    assert len(vm.sessions) == 0


def test_a_game_id_is_stripped(vm: "ViewModelApp") -> None:
    """Surrounding whitespace is no part of the id."""
    _ = vm.init_set_game(body(game_id=f" {GAME_ID} "))

    assert vm.sessions.get(GAME_ID) is not None


# --- Submitted sets -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cards",
    [
        [],
        [11, 12],
        [11, 12, 13, 21],
        ["11", "12", "13"],
        [True, False, True],
        [11.0, 12.0, 13.0],
        "111",
        None,
    ],
)
def test_a_set_must_be_exactly_three_integers(vm: "ViewModelApp", cards: object) -> None:
    """Anything but SET_SIZE integers is PARAMS_ERROR, and nobody is penalised for it."""
    game = start_game(vm)

    resp = vm.submit_set(body(playerName=ALICE, set=cards)).model_dump()

    assert resp["error"] == ApiError.PARAMS_ERROR
    assert game.get_players()[0].get_stats().calls == 0


def test_a_set_of_three_integers_is_accepted(vm: "ViewModelApp") -> None:
    """A well-formed set reaches the game."""
    game = start_game(vm)
    cards = first_set(game)
    assert len(cards) == SET_SIZE

    resp = submit(vm, cards)

    assert resp["is_valid"] is True


# --- Malformed bodies ---------------------------------------------------------------------------


@pytest.mark.parametrize("payload", ["{", "[]", '"text"', json.dumps({"gameID": 1})])
def test_a_malformed_body_is_a_params_error(vm: "ViewModelApp", payload: str) -> None:
    """Invalid JSON, or JSON of the wrong shape, is PARAMS_ERROR."""
    resp = vm.init_set_game(payload)

    assert resp.error == ApiError.PARAMS_ERROR


def test_validating_without_the_limits_context_is_a_programming_error() -> None:
    """The limits are mandatory: a request validated without them must fail loudly."""
    with pytest.raises(TypeError, match="RequestLimits"):
        _ = AddPlayerRequest.model_validate_json(body(name=ALICE))


def test_validation_errors_hide_the_input() -> None:
    """Validation error messages (which get logged) never echo the request."""
    secret = "s" * (SESSION_MAX + 1)
    limits = RequestLimits(player_name_max_chars=NAME_MAX, session_name_max_chars=SESSION_MAX)

    with pytest.raises(ValidationError) as excinfo:
        _ = BaseGameRequest.model_validate_json(body(game_secret=secret), context=limits)

    assert secret not in str(excinfo.value)
