"""Tests for pyset.modules.game.player.Player."""

from typing import TYPE_CHECKING

from pyset.modules.game.player import Player
from pyset.modules.game.round_clock import Pause
from tests.game_support import ALICE, PAUSE_SECONDS, PENALTY_SECONDS

if TYPE_CHECKING:
    from tests.game_support import FakeClock

#: A stand-in set: Player trusts the fold callback, so any three ints will do.
SOME_SET = [1, 2, 3]
#: Seconds a player takes to find a set in the answer-time scenarios.
ANSWER_SECONDS = 7
#: A color other than the default black, to see it stored.
ALICE_COLOR = "#ff0000"
#: A sliver of time: the penalty must still hold this long before it ends. A power of two, so
#: adding it to the fake clock is exact and the boundary is hit to the bit.
EPSILON_SECONDS = 2**-10


def _accept(_cards: list[int]) -> bool:
    """Fold callback that accepts every set.

    Args:
        _cards: Ignored.

    Returns:
        bool: Always True.
    """
    return True


def _reject(_cards: list[int]) -> bool:
    """Fold callback that refuses every set.

    Args:
        _cards: Ignored.

    Returns:
        bool: Always False.
    """
    return False


def _pause_from_now(clock: "FakeClock") -> Pause:
    """Lets PAUSE_SECONDS pass as a pause starting now.

    Args:
        clock: The fake clock.

    Returns:
        Pause: The pause that just ended.
    """
    start = clock.now
    clock.advance(PAUSE_SECONDS)
    return Pause(start=start, end=clock.now)


def test_get_stats_defaults() -> None:
    """A new player has an identity and empty stats."""
    stats = Player(ALICE, ALICE_COLOR).get_stats()

    assert stats.name == ALICE
    assert stats.color == ALICE_COLOR
    assert stats.is_ai is False
    assert stats.calls == 0
    assert stats.number_valid_sets == 0
    assert stats.number_invalid_sets == 0
    assert stats.average_answers_time == 0
    assert stats.answers_time == []


def test_submit_set_valid_records_the_set_and_its_answer_time(fake_clock: "FakeClock") -> None:
    """A valid set is stored with the seconds since the round started."""
    player = Player(ALICE)
    round_start = fake_clock.now
    fake_clock.advance(ANSWER_SECONDS)

    assert player.submit_set(SOME_SET, timer=round_start, fold_cards_if_possible=_accept) is True

    stats = player.get_stats()
    assert stats.valid_sets == [SOME_SET]
    assert stats.answers_time == [ANSWER_SECONDS]
    assert (stats.calls, stats.number_valid_sets, stats.number_invalid_sets) == (1, 1, 0)


def test_submit_set_invalid_applies_a_penalty(fake_clock: "FakeClock") -> None:
    """An invalid set counts as an invalid call and starts a penalty now."""
    player = Player(ALICE)

    assert (
        player.submit_set(SOME_SET, timer=fake_clock.now, fold_cards_if_possible=_reject) is False
    )

    stats = player.get_stats()
    assert (stats.calls, stats.number_valid_sets, stats.number_invalid_sets) == (1, 0, 1)
    assert player.is_under_penalty(PENALTY_SECONDS) is True


def test_never_penalized_player_is_free() -> None:
    """Without any penalty, a player is never blocked."""
    player = Player(ALICE)

    assert player.is_under_penalty(PENALTY_SECONDS) is False


def test_penalty_blocks_until_exactly_its_duration(fake_clock: "FakeClock") -> None:
    """A P-second penalty blocks just before P seconds and frees the player at exactly P."""
    player = Player(ALICE)
    _ = player.apply_penalty()

    fake_clock.advance(PENALTY_SECONDS - EPSILON_SECONDS)
    assert player.is_under_penalty(PENALTY_SECONDS) is True
    fake_clock.advance(EPSILON_SECONDS)
    assert player.is_under_penalty(PENALTY_SECONDS) is False


def test_resume_penalty_is_a_noop_when_never_penalized(fake_clock: "FakeClock") -> None:
    """Shifting a penalty that doesn't exist leaves the player free."""
    player = Player(ALICE)

    assert player.resume_penalty(_pause_from_now(fake_clock)) is None


def test_resume_penalty_shifts_an_earlier_penalty_by_the_whole_pause(
    fake_clock: "FakeClock",
) -> None:
    """A penalty applied before the pause moves forward by the pause length."""
    player = Player(ALICE)
    penalized_at = player.apply_penalty()

    assert player.resume_penalty(_pause_from_now(fake_clock)) == penalized_at + PAUSE_SECONDS


def test_resume_penalty_moves_a_penalty_applied_during_the_pause_to_its_end(
    fake_clock: "FakeClock",
) -> None:
    """A penalty applied mid-pause is served from the resume: the pause before it doesn't count."""
    player = Player(ALICE)
    pause_start = fake_clock.now
    fake_clock.advance(PAUSE_SECONDS)
    _ = player.apply_penalty()
    fake_clock.advance(PAUSE_SECONDS)

    assert player.resume_penalty(Pause(start=pause_start, end=fake_clock.now)) == fake_clock.now
