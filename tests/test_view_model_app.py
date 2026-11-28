"""Tests for pyset.view_model_app.ViewModelApp, called directly (no Flask request context)."""

import json
from typing import TYPE_CHECKING

import pytest

from pyset.modules.game.game import Game, GameState
from pyset.modules.game.models import SubmitSetResult
from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.web.models import PLAYER_NAME_MIN_CHARS, SET_SIZE, ApiError
from pyset.session_store import SessionStore
from tests.api_support import (
    ADMIN_SECRET,
    GAME_ID,
    GAME_SECRET,
    PLAYER_COLOR,
    UNIT_CONFIG,
    body,
    create_game,
    session_game,
    start_game,
    submit,
)
from tests.game_support import (
    ALICE,
    BOB,
    PENALTY_SECONDS,
    first_set,
    invalid_triple,
    play_until_ended,
)

if TYPE_CHECKING:
    from pyset.session_store import GameSession
    from pyset.view_model_app import ViewModelApp

SUCCESS = StatusFunction.SUCCESS.name
ERROR = StatusFunction.ERROR.name
#: Another game, for the scenarios that need two.
OTHER_GAME_ID = "g2"
#: A secret holding non-ASCII characters, which ``hmac.compare_digest`` refuses as ``str``.
NON_ASCII_SECRET = "clé-secrète"
#: A card id no grid ever shows (cards are encoded with digits 1 to 3).
ABSENT_CARD = 999


# --- Basic endpoints ----------------------------------------------------------------------------


def test_get_config_excludes_secret(vm: "ViewModelApp") -> None:
    """The public config carries the config.json keys, never the admin secret."""
    dumped = vm.get_config().model_dump()

    assert "secret" not in dumped
    assert dumped["MAX_SESSIONS"] == UNIT_CONFIG["MAX_SESSIONS"]
    assert dumped["service_id"] == UNIT_CONFIG["service_id"]


def test_get_version(vm: "ViewModelApp") -> None:
    """The version is the configured one."""
    resp = vm.get_version()

    assert resp.status == SUCCESS
    assert resp.version == UNIT_CONFIG["version"]


def test_init_and_list_running_games(vm: "ViewModelApp") -> None:
    """A created game is listed, without a secret."""
    _ = vm.init_set_game(body())

    resp = vm.get_running_games()

    assert resp.status == SUCCESS
    assert [game.game_id for game in resp.games] == [GAME_ID]
    assert resp.games[0].has_secret is False


# --- init_set_game ------------------------------------------------------------------------------


def test_init_set_game_requires_a_game_id(vm: "ViewModelApp") -> None:
    """A blank game id is INVALID_GAME_ID and creates nothing."""
    resp = vm.init_set_game(body(game_id="   "))

    assert resp.error == ApiError.INVALID_GAME_ID
    assert len(vm.sessions) == 0


def test_init_set_game_joins_an_existing_game_with_its_secret(vm: "ViewModelApp") -> None:
    """Joining with the right secret succeeds and keeps the game as it is."""
    game = create_game(vm, game_secret=GAME_SECRET)

    resp = vm.init_set_game(body(game_secret=GAME_SECRET))

    assert resp.status == SUCCESS
    assert session_game(vm) is game


def test_init_set_game_refuses_a_wrong_secret_on_an_existing_game(vm: "ViewModelApp") -> None:
    """Joining with a wrong secret is INVALID_SECRET."""
    _ = create_game(vm, game_secret=GAME_SECRET)

    resp = vm.init_set_game(body(game_secret="wrong"))

    assert resp.error == ApiError.INVALID_SECRET


def test_init_set_game_evicts_expired_sessions_before_refusing(vm: "ViewModelApp") -> None:
    """A table full of sessions idle past the TTL takes a new game instead of refusing it."""
    vm.config.max_sessions = 1
    _ = vm.init_set_game(body(game_id=OTHER_GAME_ID))
    stale = vm.sessions.get(OTHER_GAME_ID)
    assert stale is not None
    stale.last_accessed = 0  # idle since 1970

    resp = vm.init_set_game(body())

    assert resp.status == SUCCESS
    assert vm.sessions.get(OTHER_GAME_ID) is None
    assert vm.sessions.get(GAME_ID) is not None


def test_init_set_game_refuses_once_full_of_active_sessions(vm: "ViewModelApp") -> None:
    """Active sessions are kept: the new game gets MAX_SESSIONS_REACHED."""
    vm.config.max_sessions = 1
    _ = vm.init_set_game(body(game_id=OTHER_GAME_ID))

    resp = vm.init_set_game(body())

    assert resp.error == ApiError.MAX_SESSIONS_REACHED
    assert vm.sessions.get(GAME_ID) is None


# --- Players ------------------------------------------------------------------------------------


def test_add_player_flow(vm: "ViewModelApp") -> None:
    """An added player shows in the roster with its color."""
    _ = vm.init_set_game(body())

    resp = vm.add_player(body(name=ALICE, color=PLAYER_COLOR))

    assert resp.status == SUCCESS
    assert resp.model_dump()["players_stats"][0]["name"] == ALICE
    assert resp.model_dump()["players_stats"][0]["color"] == PLAYER_COLOR


def test_add_player_name_too_short(vm: "ViewModelApp") -> None:
    """A name under the frontend's minimum is INVALID_PLAYER_NAME."""
    _ = vm.init_set_game(body())

    resp = vm.add_player(body(name=ALICE[: PLAYER_NAME_MIN_CHARS - 1]))

    assert resp.status == ERROR
    assert resp.error == ApiError.INVALID_PLAYER_NAME


def test_add_player_blocked_once_game_is_running(vm: "ViewModelApp") -> None:
    """Nobody joins a running game."""
    _ = start_game(vm, ALICE)

    resp = vm.add_player(body(name=BOB))

    assert resp.status == ERROR
    assert resp.error == ApiError.NOT_ALLOWED


# --- submit_set ---------------------------------------------------------------------------------


def test_submit_set_cards_not_found(vm: "ViewModelApp") -> None:
    """Cards that aren't on the grid are CARDS_NOT_FOUND, which the frontend string-matches."""
    _ = start_game(vm)

    resp = submit(vm, [ABSENT_CARD, ABSENT_CARD + 1, ABSENT_CARD + 2])

    assert resp["status"] == ERROR
    assert resp["error"] == ApiError.CARDS_NOT_FOUND


def test_submit_set_valid_set_scores_and_refills_the_grid(vm: "ViewModelApp") -> None:
    """A valid set is a SUCCESS: the game refills the grid by itself and keeps running."""
    game = start_game(vm)
    cards = first_set(game)

    resp = submit(vm, cards)

    assert (resp["status"], resp["is_valid"], resp["game_state"]) == (
        SUCCESS,
        True,
        GameState.RUNNING.name,
    )
    assert not set(cards) & set(game.grid.get_displayed_cards())
    assert game.grid.has_unique_sets_on_grid()


def test_submit_set_wrong_set_is_a_success_with_is_valid_false(vm: "ViewModelApp") -> None:
    """A played wrong set is SUCCESS + is_valid=False: what makes the frontend show a penalty."""
    game = start_game(vm)

    resp = submit(vm, invalid_triple(game.grid))

    assert (resp["status"], resp["is_valid"]) == (SUCCESS, False)


def test_submit_set_on_a_paused_game_is_refused_and_keeps_it_paused(vm: "ViewModelApp") -> None:
    """A submission must not resume a paused game (the old post-submit update_game did)."""
    game = start_game(vm)
    _ = vm.change_game_state(body(enablePause=True))

    resp = submit(vm, first_set(game))

    assert resp["error"] == ApiError.NOT_ALLOWED
    assert game.get_game_state() == GameState.PAUSED.name


def test_submit_set_before_the_game_starts_is_refused(vm: "ViewModelApp") -> None:
    """A NEW game takes no submission."""
    game = create_game(vm)

    resp = submit(vm, first_set(game))

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.NOT_ALLOWED)


def test_submit_set_after_the_game_ended_is_refused(vm: "ViewModelApp") -> None:
    """An ENDED game takes no submission: ERROR, so the frontend doesn't penalise."""
    game = start_game(vm)
    _ = play_until_ended(game, ALICE)
    # Cards still on the grid where there are some: a submission the grid itself would take.
    leftover = (game.grid.get_displayed_cards() + [ABSENT_CARD] * SET_SIZE)[:SET_SIZE]

    resp = submit(vm, leftover)

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.NOT_ALLOWED)


def test_submit_set_for_an_unknown_player_is_player_not_found(vm: "ViewModelApp") -> None:
    """SUCCESS + is_valid=False would make the frontend penalise a player that doesn't exist."""
    game = start_game(vm, ALICE)

    resp = submit(vm, first_set(game), player=BOB)

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.PLAYER_NOT_FOUND)


def test_apply_penalty_to_an_unknown_player_is_player_not_found(vm: "ViewModelApp") -> None:
    """The error says why: a bare ERROR with an empty code left the caller guessing."""
    _ = start_game(vm, ALICE)

    resp = vm.apply_penalty(body(playerName=BOB)).model_dump()

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.PLAYER_NOT_FOUND)


@pytest.mark.usefixtures("fake_clock")
def test_submit_set_under_penalty_is_player_under_penalty(vm: "ViewModelApp") -> None:
    """A penalised player's next try is refused as an ERROR, not a second wrong set."""
    vm.config.penalty_timeout_seconds = int(PENALTY_SECONDS)
    game = start_game(vm, ALICE)
    _ = submit(vm, invalid_triple(game.grid))

    resp = submit(vm, first_set(game))

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.PLAYER_UNDER_PENALTY)
    assert game.get_players()[0].get_stats().number_invalid_sets == 1


def test_submit_set_unknown_game_refusal_is_an_error(
    vm: "ViewModelApp", monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unknown refusal code is NOT_ALLOWED: never a SUCCESS that the frontend penalises."""
    game = start_game(vm)

    def refuse(_game: Game, _player_name: str, card_set: list[int]) -> SubmitSetResult:
        """Stands for a game refusing a submission for a reason added after this API.

        Args:
            _game: The game.
            _player_name: Who submits.
            card_set: The cards.

        Returns:
            SubmitSetResult: A refusal with a code the API has no mapping for.
        """
        return SubmitSetResult(status=False, cards_set=card_set, error="A_NEW_REFUSAL")

    monkeypatch.setattr(Game, Game.submit_set_from_player_name.__name__, refuse)

    resp = submit(vm, first_set(game))

    assert (resp["status"], resp["error"]) == (ERROR, ApiError.NOT_ALLOWED)


# --- Secrets ------------------------------------------------------------------------------------


def test_wrong_game_secret_is_rejected(vm: "ViewModelApp") -> None:
    """A session endpoint called with the wrong secret is INVALID_SECRET."""
    _ = vm.init_set_game(body(game_secret=GAME_SECRET))

    resp = vm.get_players_infos(body(game_secret="wrong"))

    assert resp.status == ERROR
    assert resp.error == ApiError.INVALID_SECRET


def test_non_ascii_game_secret_is_accepted(vm: "ViewModelApp") -> None:
    """The constant-time comparison works on any secret the frontend can type."""
    _ = vm.init_set_game(body(game_secret=NON_ASCII_SECRET))

    resp = vm.get_game_state(body(game_secret=NON_ASCII_SECRET))

    assert resp.status == SUCCESS


def test_the_session_whose_secret_is_checked_is_the_one_acted_on(
    vm: "ViewModelApp", monkeypatch: pytest.MonkeyPatch
) -> None:
    """A game recreated under another secret between two lookups must not be touched.

    The lookups after the first one return the replacement, as if another client had wiped and
    recreated the game in between: only a single lookup keeps the check and the action together.
    """
    _ = vm.init_set_game(body(game_secret=GAME_SECRET))
    checked = vm.sessions.get(GAME_ID)
    _ = vm.init_set_game(body(game_id=OTHER_GAME_ID, game_secret="someone-else"))
    replacement = vm.sessions.get(OTHER_GAME_ID)
    assert checked is not None
    assert replacement is not None
    lookups = iter([checked])

    def swapped_get(_store: SessionStore, _game_id: str) -> "GameSession":
        """Returns the checked session first, then the replacement.

        Args:
            _store: The store.
            _game_id: The session looked up.

        Returns:
            GameSession: The session.
        """
        return next(lookups, replacement)

    monkeypatch.setattr(SessionStore, SessionStore.get.__name__, swapped_get)

    _ = vm.add_player(body(game_secret=GAME_SECRET, name=ALICE))

    assert [player.name for player in checked.game.get_players()] == [ALICE]
    assert replacement.game.get_players() == []


def test_delete_running_games_requires_secret(vm: "ViewModelApp") -> None:
    """The admin wipe needs the admin secret: missing is PARAMS_ERROR, wrong is NOT_ALLOWED."""
    resp = vm.delete_running_games(json.dumps({}))
    assert resp.error == ApiError.PARAMS_ERROR

    resp = vm.delete_running_games(json.dumps({"secret": "wrong"}))
    assert resp.error == ApiError.NOT_ALLOWED

    resp = vm.delete_running_games(json.dumps({"secret": NON_ASCII_SECRET}))
    assert resp.error == ApiError.NOT_ALLOWED

    _ = vm.init_set_game(body())
    resp = vm.delete_running_games(json.dumps({"secret": ADMIN_SECRET}))
    assert resp.status == SUCCESS
    assert vm.get_running_games().games == []


def test_delete_running_games_works_even_at_max_sessions(vm: "ViewModelApp") -> None:
    """A full table can still be wiped."""
    vm.config.max_sessions = 1
    _ = vm.init_set_game(body())

    blocked = vm.init_set_game(body(game_id=OTHER_GAME_ID))
    assert blocked.error == ApiError.MAX_SESSIONS_REACHED

    resp = vm.delete_running_games(json.dumps({"secret": ADMIN_SECRET}))
    assert resp.status == SUCCESS


# --- Resets -------------------------------------------------------------------------------------


def test_reset_game_soft_keeps_player_color(vm: "ViewModelApp") -> None:
    """A soft reset keeps each player's color."""
    _ = vm.init_set_game(body())
    _ = vm.add_player(body(name=ALICE, color=PLAYER_COLOR))

    _ = vm.reset_game(body(hard=False))
    resp = vm.get_players_infos(body())

    assert resp.model_dump()["players_stats"][0]["name"] == ALICE
    assert resp.model_dump()["players_stats"][0]["color"] == PLAYER_COLOR


def test_reset_game_hard_clears_roster(vm: "ViewModelApp") -> None:
    """A hard reset drops every player."""
    _ = create_game(vm)

    _ = vm.reset_game(body(hard=True))
    resp = vm.get_players_infos(body())

    assert resp.model_dump()["players_stats"] == []
