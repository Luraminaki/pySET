"""Tests for the clocks of pyset.modules.game.game.Game: answer times, pauses and penalties.

Every test runs on the ``fake_clock`` fixture, so time only moves when a test says so.
"""

from typing import TYPE_CHECKING

import pytest

from pyset.modules.game.game import Game
from tests.game_support import (
    ALICE,
    BOB,
    PAUSE_SECONDS,
    PENALTY_SECONDS,
    first_set,
    invalid_triple,
    seeded_grid,
    started_game,
)

if TYPE_CHECKING:
    from pyset.modules.game.models import PlayerStats
    from pyset.modules.game.player import Player
    from tests.game_support import FakeClock

#: Seconds Alice takes to find her first set.
FIRST_ANSWER = 4
#: Seconds Alice takes to find her second set; with FIRST_ANSWER the mean is not a whole number.
SECOND_ANSWER = 7
#: Seconds into the round at which Bob submits a wrong set.
WRONG_SET_AT = 30
#: Seconds after Bob's wrong set at which Alice finds hers.
FOUND_AFTER_WRONG_SET = 10
#: A pause much longer than any answer, so counting it would show.
LONG_PAUSE_SECONDS = 100.0
#: A sliver of time: a power of two, so adding it to the fake clock is exact.
EPSILON_SECONDS = 2**-10
#: Error of a submission refused because the player is still serving a penalty.
ALICE_UNDER_PENALTY = f"PLAYER_{ALICE.upper()}_STILL_UNDER_PENALTY"


def _stats(game: Game, player_index: int = 0) -> "PlayerStats":
    """Returns a player's stats.

    Args:
        game: Game to look at.
        player_index: Position of the player in the roster.

    Returns:
        PlayerStats: The stats snapshot.
    """
    return game.get_players()[player_index].get_stats()


def _penalized_alice() -> Game:
    """Starts a PENALTY_SECONDS game and penalizes Alice now (callers run on the fake clock).

    Returns:
        Game: The running game.
    """
    game = started_game(ALICE, penalty=PENALTY_SECONDS)
    _ = game.apply_penalty_from_player_name(ALICE)
    assert game.get_players()[0].is_under_penalty(PENALTY_SECONDS) is True
    return game


def _pause_for(game: Game, clock: "FakeClock", seconds: float) -> None:
    """Pauses the game, lets time pass, and resumes it.

    Args:
        game: A running game.
        clock: The fake clock.
        seconds: How long the pause lasts.
    """
    game.update_game(enable_pause=True)
    clock.advance(seconds)
    game.update_game(enable_pause=False)


def _assert_blocked_for_exactly_the_penalty(player: "Player", clock: "FakeClock") -> None:
    """Checks a player is blocked for exactly PENALTY_SECONDS of play from now, the game running.

    Args:
        player: The penalized player.
        clock: The fake clock.
    """
    clock.advance(PENALTY_SECONDS - EPSILON_SECONDS)
    assert player.is_under_penalty(PENALTY_SECONDS) is True
    clock.advance(EPSILON_SECONDS)
    assert player.is_under_penalty(PENALTY_SECONDS) is False


def _alice_answers_after(game: Game, clock: "FakeClock", seconds: float) -> list[int]:
    """Lets time pass, then has Alice submit the first set on the board.

    Args:
        game: A game Alice plays in.
        clock: The fake clock.
        seconds: Time Alice takes to find the set.

    Returns:
        list[int]: Alice's answer times after the submission.
    """
    clock.advance(seconds)
    _ = game.submit_set_from_player_name(ALICE, first_set(game))
    return _stats(game).answers_time


# --- Answer times -------------------------------------------------------------------------------


def test_answer_time_counts_from_the_game_start(fake_clock: "FakeClock") -> None:
    """The first answer time is the time since the start."""
    game = started_game(ALICE)

    assert _alice_answers_after(game, fake_clock, FIRST_ANSWER) == [FIRST_ANSWER]


def test_each_valid_set_starts_a_new_round(fake_clock: "FakeClock") -> None:
    """The second answer time counts from the first valid set, not from the start."""
    game = started_game(ALICE)
    fake_clock.advance(FIRST_ANSWER)
    _ = game.submit_set_from_player_name(ALICE, first_set(game))

    answers = _alice_answers_after(game, fake_clock, SECOND_ANSWER)

    assert answers == [FIRST_ANSWER, SECOND_ANSWER]


def test_pausing_a_new_game_does_not_count_time_before_the_start(fake_clock: "FakeClock") -> None:
    """A game paused before it ever ran starts its first round at the resume."""
    game = Game(seeded_grid())
    _ = game.set_penalty_time(0)
    _ = game.add_player(ALICE)
    game.update_game(enable_pause=True)
    game.update_game(enable_pause=False)

    assert _alice_answers_after(game, fake_clock, FIRST_ANSWER) == [FIRST_ANSWER]


def test_paused_time_is_left_out_of_the_answer_time(fake_clock: "FakeClock") -> None:
    """Time played before and after a pause adds up; the pause itself doesn't count."""
    game = started_game(ALICE)
    fake_clock.advance(FIRST_ANSWER)
    _pause_for(game, fake_clock, LONG_PAUSE_SECONDS)

    answers = _alice_answers_after(game, fake_clock, SECOND_ANSWER)

    assert answers == [FIRST_ANSWER + SECOND_ANSWER]


def test_pausing_twice_counts_the_round_time_once(fake_clock: "FakeClock") -> None:
    """A second pause request (double click, two tabs) changes nothing."""
    game = started_game(ALICE)
    fake_clock.advance(FIRST_ANSWER)
    game.update_game(enable_pause=True)
    game.update_game(enable_pause=True)
    game.update_game(enable_pause=False)

    _ = game.submit_set_from_player_name(ALICE, first_set(game))

    assert _stats(game).answers_time == [FIRST_ANSWER]


def test_a_wrong_set_does_not_restart_the_round_clock(fake_clock: "FakeClock") -> None:
    """Bob's wrong set at 30 s doesn't reset the round: Alice's answer at 40 s counts 40 s."""
    game = started_game(ALICE, BOB)
    fake_clock.advance(WRONG_SET_AT)
    _ = game.submit_set_from_player_name(BOB, invalid_triple(game.grid))

    answers = _alice_answers_after(game, fake_clock, FOUND_AFTER_WRONG_SET)

    assert answers == [WRONG_SET_AT + FOUND_AFTER_WRONG_SET]


def test_scoring_counts_every_call_and_averages_answer_times(fake_clock: "FakeClock") -> None:
    """Valid, wrong, valid: 3 calls, the wrong one has no answer time, the mean is truncated."""
    game = started_game(ALICE)
    fake_clock.advance(FIRST_ANSWER)
    _ = game.submit_set_from_player_name(ALICE, first_set(game))
    _ = game.submit_set_from_player_name(ALICE, invalid_triple(game.grid))
    fake_clock.advance(SECOND_ANSWER)
    _ = game.submit_set_from_player_name(ALICE, first_set(game))

    stats = _stats(game)
    assert stats.answers_time == [FIRST_ANSWER, SECOND_ANSWER]
    assert stats.average_answers_time == (FIRST_ANSWER + SECOND_ANSWER) // 2
    assert (stats.number_valid_sets, stats.number_invalid_sets) == (2, 1)
    assert stats.calls == stats.number_valid_sets + stats.number_invalid_sets
    assert len(stats.valid_sets) == stats.number_valid_sets


# --- Penalties ----------------------------------------------------------------------------------


def test_penalty_blocks_until_exactly_its_duration(fake_clock: "FakeClock") -> None:
    """A P-second penalty still blocks just before P seconds and is over at exactly P."""
    game = _penalized_alice()

    fake_clock.advance(PENALTY_SECONDS - EPSILON_SECONDS)
    blocked = game.submit_set_from_player_name(ALICE, first_set(game))
    fake_clock.advance(EPSILON_SECONDS)
    accepted = game.submit_set_from_player_name(ALICE, first_set(game))

    assert (blocked.status, blocked.error) == (False, ALICE_UNDER_PENALTY)
    assert (accepted.status, accepted.error) == (True, "")


@pytest.mark.usefixtures("fake_clock")
def test_no_penalty_time_never_blocks() -> None:
    """With a 0 s penalty, a player can submit at the very instant of their wrong set."""
    game = started_game(ALICE)
    _ = game.submit_set_from_player_name(ALICE, invalid_triple(game.grid))

    result = game.submit_set_from_player_name(ALICE, first_set(game))

    assert result.status is True


def test_paused_time_does_not_count_towards_a_penalty(fake_clock: "FakeClock") -> None:
    """A pause longer than the penalty doesn't serve it."""
    game = _penalized_alice()
    _pause_for(game, fake_clock, LONG_PAUSE_SECONDS)

    result = game.submit_set_from_player_name(ALICE, first_set(game))

    assert result.error == ALICE_UNDER_PENALTY


def test_each_resume_shifts_penalties_by_that_pause_only(fake_clock: "FakeClock") -> None:
    """Two 5 s pauses push a penalty by 10 s in total, not 5 + (5 + 5)."""
    game = _penalized_alice()

    _pause_for(game, fake_clock, PAUSE_SECONDS)
    _pause_for(game, fake_clock, PAUSE_SECONDS)

    # No running time has passed since the penalty: all of it is still to serve, no more.
    _assert_blocked_for_exactly_the_penalty(game.get_players()[0], fake_clock)


def test_a_penalty_applied_during_a_pause_starts_at_the_resume(fake_clock: "FakeClock") -> None:
    """The part of the pause before the penalty doesn't lengthen it: it lasts P seconds of play."""
    game = started_game(ALICE, penalty=PENALTY_SECONDS)
    game.update_game(enable_pause=True)
    fake_clock.advance(PAUSE_SECONDS)
    _ = game.apply_penalty_from_player_name(ALICE)
    fake_clock.advance(PAUSE_SECONDS)
    game.update_game(enable_pause=False)

    _assert_blocked_for_exactly_the_penalty(game.get_players()[0], fake_clock)


def test_a_penalty_applied_before_the_start_starts_with_the_game(fake_clock: "FakeClock") -> None:
    """Time spent in a NEW game doesn't serve a penalty: it lasts P seconds from the start."""
    game = Game(seeded_grid())
    _ = game.set_penalty_time(PENALTY_SECONDS)
    _ = game.add_player(ALICE)
    _ = game.apply_penalty_from_player_name(ALICE)
    fake_clock.advance(LONG_PAUSE_SECONDS)
    game.update_game(enable_pause=False)

    _assert_blocked_for_exactly_the_penalty(game.get_players()[0], fake_clock)
