"""Tests for pyset.modules.game.set.Grid."""

import enum
import random
from itertools import combinations
from typing import TYPE_CHECKING

import pytest

from pyset.modules.game.set import Grid
from tests.game_support import (
    CLASSIC_FLAVORS,
    DECK_SIZE,
    GRID_SEED,
    NO_SET_DEAL_SEED,
    SET_SIZE,
    SETS_IN_DECK,
    STANDARD_BOARD_SIZE,
    all_different_pair,
    invalid_triple,
    is_set_by_rules,
    seeded_grid,
)

if TYPE_CHECKING:
    from collections.abc import Callable

#: Four cards where every feature shows flavor 1 three times and flavor 2 once. The flavor rule
#: alone accepts them: on each feature the most frequent flavor shows 3 times, a set's size.
THREE_PLUS_ONE_CARDS = (1112, 1121, 1211, 2111)
#: Largest board the variant-deck test checks against the oracle: past it, testing every group
#: of 4 cards (4 flavors) gets slow, and 21 is already more than any real game displays.
MAX_BOARD_FOR_ORACLE = 21


def _whole_deck_on_display() -> Grid:
    """Builds a grid with every card of the deck drawn onto the display.

    Returns:
        Grid: The grid, its sets on display up to date.
    """
    grid = seeded_grid()
    while grid.draw_cards_if_possible():
        pass
    grid.update_unique_sets_on_grid()
    return grid


def test_seeded_deal_is_the_standard_layout() -> None:
    """The replay seed deals exactly the 4 x 3 layout and keeps the rest in the deck."""
    grid = seeded_grid()

    assert len(grid.get_displayed_cards()) == STANDARD_BOARD_SIZE
    assert grid.get_number_cards_left_in_deck() == DECK_SIZE - STANDARD_BOARD_SIZE


def test_same_seed_replays_the_same_game() -> None:
    """Two grids with the same seed deal and draw the same cards."""
    first, second = seeded_grid(), seeded_grid()
    _ = first.draw_cards_if_possible()
    _ = second.draw_cards_if_possible()

    assert first.get_displayed_cards() == second.get_displayed_cards()


def test_default_grid_gets_its_own_random_source() -> None:
    """Without a seed the grid still deals a playable layout (rand defaults to a new Random)."""
    grid = Grid()

    assert len(grid.get_displayed_cards()) % SET_SIZE == 0
    assert grid.has_unique_sets_on_grid()


def test_deal_without_a_set_draws_three_more_cards() -> None:
    """A first deal with no set gets 3 more cards, and then holds one."""
    grid = Grid(rand=random.Random(NO_SET_DEAL_SEED))

    assert len(grid.get_displayed_cards()) == STANDARD_BOARD_SIZE + SET_SIZE
    assert grid.has_unique_sets_on_grid()


def test_whole_deck_holds_exactly_the_sets_the_rules_define() -> None:
    """Oracle: the full deck has 1080 sets, all and only the triples the SET rule accepts."""
    grid = _whole_deck_on_display()
    deck = grid.get_displayed_cards()
    found = {tuple(card_set) for card_set in grid.get_unique_sets_on_grid()}
    expected = {
        triple for triple in combinations(sorted(deck), SET_SIZE) if is_set_by_rules(triple)
    }

    assert len(found) == SETS_IN_DECK
    assert found == expected
    assert grid.get_size_all_time_unique_sets() == SETS_IN_DECK


class _TwoFlavors(enum.Enum):
    """A feature of a 2-flavor variant deck (Grid only reads how many flavors it has)."""

    FIRST = enum.auto()
    SECOND = enum.auto()


class _FourFlavors(enum.Enum):
    """A feature of a 4-flavor variant deck (Grid only reads how many flavors it has)."""

    FIRST = enum.auto()
    SECOND = enum.auto()
    THIRD = enum.auto()
    FOURTH = enum.auto()


#: One feature enum per variant, by flavors per feature (3 is the classic deck, Grid's default).
_VARIANT_FEATURE: dict[int, type[enum.Enum] | None] = {2: _TwoFlavors, 3: None, 4: _FourFlavors}


def _variant_grid(flavors: int) -> Grid:
    """Builds a seeded grid of ``flavors + 1`` features with ``flavors`` flavors each.

    Args:
        flavors: Flavors per feature (a key of :data:`_VARIANT_FEATURE`).

    Returns:
        Grid: The dealt grid.
    """
    feature = _VARIANT_FEATURE[flavors]
    features = None if feature is None else [feature] * (flavors + 1)
    return Grid(features=features, rand=random.Random(GRID_SEED))


@pytest.mark.parametrize("flavors", [2, 3, 4])
def test_set_search_finds_exactly_the_rules_sets_on_every_board_size(flavors: int) -> None:
    """Board after board, the search returns the oracle's sets, in combinations order.

    3+ flavors use the completion search, 2 flavors the reference search; the oracle tests
    every group of cards with the rule itself.
    """
    grid = _variant_grid(flavors)
    while True:
        grid.update_unique_sets_on_grid()
        displayed = grid.get_displayed_cards()
        expected = [
            sorted(group) for group in combinations(displayed, flavors) if is_set_by_rules(group)
        ]
        assert grid.get_unique_sets_on_grid() == expected, f"{len(displayed)} cards"
        if len(displayed) >= MAX_BOARD_FOR_ORACLE or not grid.draw_cards_if_possible():
            break


def test_deck_is_every_combination_of_flavors_once() -> None:
    """The deck holds 81 distinct cards, each one digit from 1 to 3 per feature."""
    deck = _whole_deck_on_display().get_displayed_cards()

    assert len(set(deck)) == DECK_SIZE
    assert all(set(str(card)) <= CLASSIC_FLAVORS for card in deck)


def test_invalid_features_raise_value_error() -> None:
    """An empty feature list is refused with an explanation."""
    with pytest.raises(ValueError, match="features"):
        _ = Grid(features=[])


def test_draw_cards_if_possible_grows_grid_and_shrinks_deck() -> None:
    """A draw moves 3 cards from the deck to the display."""
    grid = seeded_grid()
    displayed_before = len(grid.get_displayed_cards())
    deck_before = grid.get_number_cards_left_in_deck()

    assert grid.draw_cards_if_possible() is True
    assert len(grid.get_displayed_cards()) == displayed_before + SET_SIZE
    assert grid.get_number_cards_left_in_deck() == deck_before - SET_SIZE


def test_draw_cards_if_possible_false_when_deck_empty() -> None:
    """Once the deck is empty, a draw does nothing and says so."""
    grid = _whole_deck_on_display()

    assert grid.get_number_cards_left_in_deck() == 0
    assert grid.draw_cards_if_possible() is False
    assert len(grid.get_displayed_cards()) == DECK_SIZE


def test_fold_cards_if_possible_removes_a_valid_set() -> None:
    """A valid set leaves the display, which then misses cards."""
    grid = seeded_grid()
    valid_set = grid.get_unique_sets_on_grid()[0]

    assert grid.fold_cards_if_possible(valid_set) is True
    displayed = grid.get_displayed_cards()
    assert len(displayed) == STANDARD_BOARD_SIZE - SET_SIZE
    assert not set(valid_set) & set(displayed)
    assert grid.is_missing_cards_on_grid()


@pytest.mark.parametrize(
    "pick",
    [
        pytest.param(lambda _cards: [], id="no-card"),
        pytest.param(lambda cards: cards[:1], id="one-card"),
        pytest.param(all_different_pair, id="two-cards-all-different"),
        pytest.param(lambda cards: [cards[0]] * SET_SIZE, id="same-card-three-times"),
        pytest.param(lambda cards: [cards[0], cards[0], cards[1]], id="a-card-twice"),
    ],
)
def test_fold_rejects_groups_that_are_not_three_distinct_cards(
    pick: "Callable[[list[int]], list[int]]",
) -> None:
    """Only 3 distinct cards can be a set; anything else is refused and the display is kept."""
    grid = seeded_grid()
    displayed = grid.get_displayed_cards()

    assert grid.fold_cards_if_possible(pick(displayed)) is False
    assert grid.get_displayed_cards() == displayed


def test_fold_rejects_a_set_plus_one_card() -> None:
    """A valid set with a 4th card added is not a set."""
    grid = seeded_grid()
    valid_set = grid.get_unique_sets_on_grid()[0]
    extra = next(card for card in grid.get_displayed_cards() if card not in valid_set)
    displayed = grid.get_displayed_cards()

    assert grid.fold_cards_if_possible([*valid_set, extra]) is False
    assert grid.get_displayed_cards() == displayed


def test_fold_rejects_four_cards_that_show_one_flavor_three_times_per_feature() -> None:
    """Four cards that are "3 of one and 1 of another" on every feature are not a set."""
    grid = _whole_deck_on_display()

    assert grid.fold_cards_if_possible(list(THREE_PLUS_ONE_CARDS)) is False
    assert len(grid.get_displayed_cards()) == DECK_SIZE


def test_fold_rejects_a_set_that_is_not_on_display() -> None:
    """A valid set made of cards still in the deck is refused."""
    grid = seeded_grid()
    on_display = set(grid.get_displayed_cards())
    whole_deck = _whole_deck_on_display().get_unique_sets_on_grid()
    off_display = next(s for s in whole_deck if not set(s) & on_display)

    assert grid.fold_cards_if_possible(off_display) is False
    assert set(grid.get_displayed_cards()) == on_display


def test_fold_cards_if_possible_rejects_invalid_set() -> None:
    """Three displayed cards that break the rule are refused and the display is kept."""
    grid = seeded_grid()
    displayed = grid.get_displayed_cards()

    assert grid.fold_cards_if_possible(invalid_triple(grid)) is False
    assert grid.get_displayed_cards() == displayed


def test_arrange_cards_to_grid_shape() -> None:
    """The display is laid out in full rows of 3 cards."""
    grid = seeded_grid()
    rows = grid.arrange_cards_to_grid()

    assert len(rows) * SET_SIZE == len(grid.get_displayed_cards())
    assert all(len(row) == SET_SIZE for row in rows)
