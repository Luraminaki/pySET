"""Tests for pyset.modules.game.game.Game: roster, submissions, board refills and the game end."""

import json
from typing import TYPE_CHECKING

import pytest

from pyset.modules.game.game import Game, GameState
from pyset.modules.web.models import SET_SIZE
from tests.game_support import (
    ALICE,
    BOB,
    DECK_SIZE,
    STANDARD_BOARD_SIZE,
    first_set,
    invalid_triple,
    play_until_ended,
    seeded_grid,
    started_game,
)

if TYPE_CHECKING:
    from pyset.view_model_app import ViewModelApp

#: Session id of the reset scenarios.
GAME_ID = "reset-game"
#: A color other than the default black, to see a soft reset keep it.
ALICE_COLOR = "#00ff00"
#: Roster cap of the roster scenarios: small, so it is easy to reach.
MAX_PLAYERS = 2
#: A player name nobody uses.
UNKNOWN_PLAYER = "nobody"


@pytest.fixture(name="game")
def new_game_fixture() -> Game:
    """A NEW game on a seeded grid, with no penalty and room for two players.

    Returns:
        Game: The game.
    """
    new_game = Game(seeded_grid())
    _ = new_game.set_penalty_time(0)
    _ = new_game.set_max_player(MAX_PLAYERS)
    return new_game


# --- Roster -------------------------------------------------------------------------------------


def test_add_player_success(game: Game) -> None:
    """A named player joins the roster."""
    result = game.add_player(ALICE)

    assert result.status is True
    assert result.error == ""
    assert [player.name for player in game.get_players()] == [ALICE]


def test_add_player_name_is_none(game: Game) -> None:
    """A player needs a name."""
    result = game.add_player(None)

    assert result.status is False
    assert result.error == "PLAYER_NAME_IS_NONE"


def test_add_player_rejects_duplicate_name(game: Game) -> None:
    """Two players can't share a name."""
    _ = game.add_player(ALICE)
    result = game.add_player(ALICE)

    assert result.status is False
    assert result.error == "PLAYER_NAME_ALREADY_EXISTS"


def test_add_player_rejects_once_max_reached(game: Game) -> None:
    """The roster stops at the configured cap."""
    _ = game.add_player(ALICE)
    _ = game.add_player(BOB)
    result = game.add_player(UNKNOWN_PLAYER)

    assert result.status is False
    assert result.error == "MAX_PLAYER_REACHED"


def test_remove_player_success(game: Game) -> None:
    """A player can leave the roster."""
    _ = game.add_player(ALICE)
    result = game.remove_player(ALICE)

    assert result.status is True
    assert game.get_players() == []


def test_remove_player_not_found(game: Game) -> None:
    """Removing an unknown name fails."""
    _ = game.add_player(ALICE)
    result = game.remove_player(UNKNOWN_PLAYER)

    assert result.status is False
    assert result.error == "PLAYER_DOES_NOT_EXIST"


def test_remove_player_no_players_at_all(game: Game) -> None:
    """Removing from an empty roster fails."""
    result = game.remove_player(ALICE)

    assert result.status is False
    assert result.error == "NO_PLAYER"


def test_apply_penalty_from_player_name(game: Game) -> None:
    """A penalty counts as a call for the player."""
    _ = game.add_player(ALICE)
    result = game.apply_penalty_from_player_name(ALICE)

    assert result.status is True
    assert game.get_players()[0].get_stats().calls == 1


def test_apply_penalty_to_unknown_player_fails(game: Game) -> None:
    """Penalizing a name nobody uses fails."""
    result = game.apply_penalty_from_player_name(UNKNOWN_PLAYER)

    assert result.status is False
    assert result.error == "PLAYER_IS_NONE"


# --- Submissions --------------------------------------------------------------------------------


def test_submit_set_from_player_name_valid_set() -> None:
    """A valid set on a running game is accepted."""
    game = started_game(ALICE)

    result = game.submit_set_from_player_name(ALICE, first_set(game))

    assert result.status is True
    assert result.error == ""


def test_submit_set_from_player_name_unknown_player(game: Game) -> None:
    """A submission needs a known player."""
    result = game.submit_set_from_player_name(UNKNOWN_PLAYER, first_set(game))

    assert result.status is False
    assert result.error == "PLAYER_IS_NONE"


def test_submit_set_with_the_same_card_three_times_is_an_invalid_set() -> None:
    """[x, x, x] is an ordinary invalid set: penalty, and the board keeps every card."""
    game = started_game(ALICE)
    displayed = game.grid.get_displayed_cards()

    result = game.submit_set_from_player_name(ALICE, [displayed[0]] * SET_SIZE)

    assert result.status is False
    assert result.error == f"INVALID_SET_PENALTY_APPLIED_TO_{ALICE.upper()}"
    assert game.grid.get_displayed_cards() == displayed


def _assert_submission_refused(game: Game, state: GameState) -> None:
    """Submits Alice's first set to a game that isn't running, and checks nothing changes.

    Args:
        game: A game Alice plays in, in `state`.
        state: The state the game must keep.
    """
    displayed = game.grid.get_displayed_cards()

    result = game.submit_set_from_player_name(ALICE, first_set(game))

    assert (result.status, result.error) == (False, "GAME_NOT_RUNNING")
    assert game.get_game_state() == state.name
    assert game.grid.get_displayed_cards() == displayed


def test_submit_set_on_a_new_game_is_refused_and_does_not_start_it(game: Game) -> None:
    """Before the start, a set is not taken and the game stays NEW."""
    _ = game.add_player(ALICE)

    _assert_submission_refused(game, GameState.NEW)


def test_submit_set_on_a_paused_game_is_refused_and_does_not_resume_it() -> None:
    """During a pause, a set is not taken and the game stays PAUSED."""
    game = started_game(ALICE)
    game.update_game(enable_pause=True)

    _assert_submission_refused(game, GameState.PAUSED)


def test_ai_submission_on_a_board_without_a_set_is_an_invalid_set() -> None:
    """An AI player facing no set fails its submission instead of crashing."""
    game = started_game()
    _ = game.add_player(BOB, is_ai=True)
    # Fold every set behind the game's back, so the board has none and nobody refilled it.
    while game.grid.has_unique_sets_on_grid():
        assert game.grid.fold_cards_if_possible(first_set(game))
        game.grid.update_unique_sets_on_grid()

    result = game.submit_set_from_player_name(BOB)

    assert result.status is False
    assert result.cards_set == []


# --- Board refills and the game end -------------------------------------------------------------


def test_valid_set_on_the_standard_board_draws_three_cards() -> None:
    """12 cards, a set leaves: 9 remain and 3 are drawn back to 12, without update_game."""
    game = started_game(ALICE)
    deck_before = game.grid.get_number_cards_left_in_deck()
    assert len(game.grid.get_displayed_cards()) == STANDARD_BOARD_SIZE

    _ = game.submit_set_from_player_name(ALICE, first_set(game))

    assert len(game.grid.get_displayed_cards()) == STANDARD_BOARD_SIZE
    assert game.grid.get_number_cards_left_in_deck() == deck_before - SET_SIZE
    assert game.grid.has_unique_sets_on_grid()


def test_valid_set_on_an_extended_board_does_not_draw() -> None:
    """15 cards, a set leaves: the 12 left are the standard board, so no card is drawn."""
    game = started_game(ALICE)
    _ = game.grid.draw_cards_if_possible()
    game.grid.update_unique_sets_on_grid()
    deck_before = game.grid.get_number_cards_left_in_deck()

    _ = game.submit_set_from_player_name(ALICE, first_set(game))

    assert len(game.grid.get_displayed_cards()) == STANDARD_BOARD_SIZE
    assert game.grid.get_number_cards_left_in_deck() == deck_before


def test_invalid_set_leaves_the_board_alone() -> None:
    """A wrong set neither removes nor draws cards."""
    game = started_game(ALICE)
    displayed = game.grid.get_displayed_cards()

    _ = game.submit_set_from_player_name(ALICE, invalid_triple(game.grid))
    game.update_game(enable_pause=False)

    assert game.grid.get_displayed_cards() == displayed


def test_seeded_game_plays_to_the_end() -> None:
    """A full game ends with an empty deck, no set left, and every card accounted for."""
    game = started_game(ALICE)

    valid_sets = play_until_ended(game, ALICE)

    assert game.get_game_state() == GameState.ENDED.name
    assert game.is_game_ended()
    assert game.grid.get_number_cards_left_in_deck() == 0
    assert not game.grid.has_unique_sets_on_grid()
    assert len(game.grid.get_displayed_cards()) + SET_SIZE * valid_sets == DECK_SIZE
    assert game.get_players()[0].get_stats().number_valid_sets == valid_sets


def test_ended_game_refuses_submissions() -> None:
    """Once ENDED, a submission is refused as such."""
    game = started_game(ALICE)
    _ = play_until_ended(game, ALICE)

    result = game.submit_set_from_player_name(ALICE, game.grid.get_displayed_cards()[:SET_SIZE])

    assert (result.status, result.error) == (False, "GAME_ENDED")


def test_ended_game_stays_ended_when_asked_to_resume() -> None:
    """update_game can't bring an ENDED game back to RUNNING."""
    game = started_game(ALICE)
    _ = play_until_ended(game, ALICE)

    game.update_game(enable_pause=False)

    assert game.get_game_state() == GameState.ENDED.name


def test_game_state_transitions_through_pause_and_resume(game: Game) -> None:
    """NEW -> RUNNING -> PAUSED -> RUNNING."""
    assert game.get_game_state() == GameState.NEW.name

    game.update_game(enable_pause=False)
    assert game.get_game_state() == GameState.RUNNING.name

    game.update_game(enable_pause=True)
    assert game.get_game_state() == GameState.PAUSED.name

    game.update_game(enable_pause=False)
    assert game.get_game_state() == GameState.RUNNING.name


# --- Resets (through the API, which rebuilds the Game) ------------------------------------------


def _played_session(vm: "ViewModelApp") -> None:
    """Creates GAME_ID with ALICE, starts it and plays one valid set.

    Args:
        vm: The view model to play on.
    """
    _ = vm.init_set_game(json.dumps({"gameID": GAME_ID}))
    _ = vm.add_player(json.dumps({"gameID": GAME_ID, "name": ALICE, "color": ALICE_COLOR}))
    _ = vm.change_game_state(json.dumps({"gameID": GAME_ID}))
    hints = vm.get_hints(json.dumps({"gameID": GAME_ID})).model_dump()
    _ = vm.submit_set(json.dumps({"gameID": GAME_ID, "playerName": ALICE, "set": hints["sets"][0]}))


def _reset(vm: "ViewModelApp", *, hard: bool) -> dict[str, object]:
    """Resets GAME_ID.

    Args:
        vm: The view model to reset on.
        hard: True to drop the roster, False to keep it.

    Returns:
        dict[str, object]: The reset response.
    """
    return vm.reset_game(json.dumps({"gameID": GAME_ID, "hard": hard})).model_dump()


def test_soft_reset_keeps_the_roster_with_fresh_stats(vm: "ViewModelApp") -> None:
    """A soft reset starts a NEW game with the same players and zeroed stats."""
    _played_session(vm)

    response = _reset(vm, hard=False)

    assert response["game_state"] == GameState.NEW.name
    stats = vm.get_players_infos(json.dumps({"gameID": GAME_ID})).model_dump()["players_stats"]
    assert [(p["name"], p["color"], p["calls"]) for p in stats] == [(ALICE, ALICE_COLOR, 0)]
    grid = vm.get_game(json.dumps({"gameID": GAME_ID})).model_dump()
    assert grid["draw_pile"] + sum(map(len, grid["grid"])) == DECK_SIZE


def test_hard_reset_drops_the_roster(vm: "ViewModelApp") -> None:
    """A hard reset starts a NEW game with nobody in it."""
    _played_session(vm)

    response = _reset(vm, hard=True)

    assert response["game_state"] == GameState.NEW.name
    stats = vm.get_players_infos(json.dumps({"gameID": GAME_ID})).model_dump()["players_stats"]
    assert stats == []
