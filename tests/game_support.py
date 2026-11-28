"""Constants, test doubles and helpers shared by the game-logic tests."""

import random
from itertools import combinations
from typing import TYPE_CHECKING

from pyset.modules.game.game import Game, GameState
from pyset.modules.game.set import Grid

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

#: Cards in a classic deck: 3 flavors on each of 4 features.
DECK_SIZE = 81
#: Cards dealt on a fresh grid (4 x 3) and kept on display after each set.
STANDARD_BOARD_SIZE = 12
#: Cards in a set, and cards drawn at a time.
SET_SIZE = 3
#: Sets that can be made from the classic deck (C(81, 2) / 3: any two cards complete one set).
SETS_IN_DECK = 1080
#: Shuffle seed for the replayable games. With it the first deal is exactly 12 cards and holds a
#: set, and after 3 extra cards and one set the remaining 12 still hold one.
GRID_SEED = 0
#: Shuffle seed whose first 12 cards hold no set, so the grid draws 3 more before play starts.
NO_SET_DEAL_SEED = 1
#: Where the fake clock starts. Far from 0, so a timer left at 0 shows up as a huge elapsed time.
FAKE_CLOCK_START = 1_000_000.0
#: Penalty duration used by the penalty and pause scenarios, in seconds.
PENALTY_SECONDS = 10.0
#: How long each pause lasts in the pause scenarios, in seconds.
PAUSE_SECONDS = 5.0
#: Encoded flavors of the classic deck: one digit per feature, flavors 1 to 3.
CLASSIC_FLAVORS = frozenset("123")
#: Players of the two-player scenarios.
ALICE = "alice"
BOB = "bob"


class FakeClock:
    """Stand-in for the ``time`` module of the game modules, moved forward by hand."""

    def __init__(self, now: float) -> None:
        """Starts the clock.

        Args:
            now: Initial reading, in seconds.
        """
        self.now: float = now

    def monotonic(self) -> float:
        """Returns the current reading, like ``time.monotonic``.

        Returns:
            float: Seconds.
        """
        return self.now

    def time(self) -> float:
        """Returns the current reading, like ``time.time``, so a wall-clock read is faked too.

        Returns:
            float: Seconds.
        """
        return self.now

    def advance(self, seconds: float) -> None:
        """Moves the clock forward.

        Args:
            seconds: How far to move it.
        """
        self.now += seconds


def seeded_grid(seed: int = GRID_SEED) -> Grid:
    """Builds a grid whose shuffle is replayable.

    Args:
        seed: Shuffle seed.

    Returns:
        Grid: The dealt grid.
    """
    return Grid(rand=random.Random(seed))


def started_game(*player_names: str, penalty: float = 0.0) -> Game:
    """Builds a RUNNING game on a seeded grid.

    Args:
        *player_names: Players to add, in order.
        penalty: Penalty duration, in seconds.

    Returns:
        Game: The started game.
    """
    game = Game(seeded_grid())
    _ = game.set_penalty_time(penalty)
    for name in player_names:
        _ = game.add_player(name)
    game.update_game(enable_pause=False)
    return game


def first_set(game: Game) -> list[int]:
    """Returns a valid set on the game's grid.

    Args:
        game: Game to look at.

    Returns:
        list[int]: The first valid set found.
    """
    return game.grid.get_unique_sets_on_grid()[0]


def invalid_triple(grid: Grid) -> list[int]:
    """Returns three displayed cards that are not a set.

    Args:
        grid: Grid to pick from.

    Returns:
        list[int]: Three distinct displayed cards.
    """
    valid = {tuple(card_set) for card_set in grid.get_unique_sets_on_grid()}
    return next(
        list(triple)
        for triple in combinations(sorted(grid.get_displayed_cards()), SET_SIZE)
        if triple not in valid
    )


def is_set_by_rules(cards: "Sequence[int]") -> bool:
    """Independent oracle of the SET rule: on every feature, all the same or all different.

    Args:
        cards: Encoded cards (one digit per feature).

    Returns:
        bool: True if the cards form a set.
    """
    return all(
        len(set(flavors)) in {1, len(cards)} for flavors in zip(*map(str, cards), strict=True)
    )


def all_different_pair(cards: "Iterable[int]") -> list[int]:
    """Returns two cards that differ on every feature.

    Args:
        cards: Cards to pick from.

    Returns:
        list[int]: The pair.
    """
    return next(
        list(pair)
        for pair in combinations(cards, 2)
        if all(a != b for a, b in zip(str(pair[0]), str(pair[1]), strict=True))
    )


def play_until_ended(game: Game, player_name: str) -> int:
    """Has one player submit a valid set every round until the game ends.

    Args:
        game: A RUNNING game.
        player_name: Player who submits.

    Returns:
        int: Number of valid sets submitted.
    """
    valid_sets = 0
    while game.get_game_state() != GameState.ENDED.name:
        result = game.submit_set_from_player_name(player_name, first_set(game))
        assert result.status, result.error
        valid_sets += 1
    return valid_sets
