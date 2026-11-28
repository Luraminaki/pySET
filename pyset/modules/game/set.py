#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import math
import random
from itertools import combinations
from typing import TYPE_CHECKING

from pyset.modules.game.features import Amount, Color, Shading, Shape
from pyset.modules.misc.helpers import int2base, most_frequent_flavor

if TYPE_CHECKING:
    import enum
    from collections.abc import Sequence

#: Fewest flavors a feature may have: with one flavor every card would be identical.
MIN_FLAVORS = 2
#: Most flavors a feature may have: a card is encoded as one decimal digit per feature.
MAX_FLAVORS = 9
#: Cards in a pair: in the classic game any two cards complete exactly one set.
PAIR_SIZE = 2
#: Fewest flavors per feature for which ``rows - 1`` cards have a single completing card (with
#: 2 flavors, one card is completed both by itself and by its opposite on every feature).
MIN_FLAVORS_TO_COMPLETE = 3


class Grid:  # pylint: disable=too-many-instance-attributes  # one deck model
    """The playground: card deck, current display and the valid sets that can be made from it."""

    def __init__(
        self,
        features: list[type["enum.Enum"]] | None = None,
        rand: random.Random | None = None,
    ):
        """Initializes a Grid.

        Args:
            features (list[type[enum.Enum]] | None, optional): The card features (e.g. Shape,
                Color, Shading, Amount). Defaults to None (uses the standard 4 features).
            rand (random.Random | None, optional): Source of the deck shuffles; pass a seeded one
                to replay a game. Defaults to None (a new, unseeded ``random.Random``).

        Raises:
            ValueError: If the provided features are not valid (see :meth:`_is_valid_features`).
        """
        self._rand: random.Random = rand if rand is not None else random.Random()

        self._features: list[type[enum.Enum]] = (
            features if features is not None else [Shape, Color, Shading, Amount]
        )

        if not self._is_valid_features():
            raise ValueError(
                f"Expected N+1 features of N flavors each ({MIN_FLAVORS} <= N <= {MAX_FLAVORS})"
            )

        # A set is as many cards as a feature has flavors: 3 in the classic game.
        self._rows: int = len(self._features[0])
        self._cols: int = len(self._features)  # 4
        self._standard_nb_cards_on_grid: int = self._rows * self._cols  # 12
        self._twist: int = int("1" * self._cols)  # Constant added to every flavor-to-int conversion
        self._cards_on_grid: list[int] = []  # Default Game is played on a 4 x 3 grid

        self._shuffled_cards_id_in_deck: list[
            int
        ] = []  # Deck of random integers (default range 0~80, 81 values)
        self._full_deck: list[int] = []  # Default deck has a total of 81 cards

        self._unique_sets_on_grid: list[list[int]] = []

        self._init_all_cards()
        self.init_grid()

    #
    # INITIALISATION
    #

    def _is_valid_features(self) -> bool:
        """Sanity check of the provided features.

        Returns:
            bool: True if valid, False if not.
        """
        if (
            self._features
            and MIN_FLAVORS <= len(self._features[0]) <= MAX_FLAVORS
            and len(self._features) == len(self._features[0]) + 1
        ):
            return all(len(self._features[0]) == len(feature) for feature in self._features)
        return False

    def _init_all_cards(self) -> None:
        """Creates the cards of the deck."""
        self._full_deck = sorted(
            self._get_int_from_flavors(int2base(pos, self._rows))
            for pos in range(self._rows**self._cols)
        )

    def init_grid(self) -> None:
        """Creates the playground: Card distribution, possible sets on the playground."""
        # Shuffle deck
        self._shuffled_cards_id_in_deck = list(range(len(self._full_deck)))
        self._rand.shuffle(self._shuffled_cards_id_in_deck)

        # Create the grid
        self._cards_on_grid = [
            self._full_deck[card_id]
            for card_id in self._shuffled_cards_id_in_deck[: self._standard_nb_cards_on_grid]
        ]
        del self._shuffled_cards_id_in_deck[: self._standard_nb_cards_on_grid]

        # Find all possible valid set from the current grid
        self._unique_sets_on_grid = self._find_all_valid_set_from(self._cards_on_grid)

        # Draw 3 more cards as long as no set are found in the current grid (and cards are left)
        while not self._unique_sets_on_grid and self.draw_cards_if_possible():
            self._unique_sets_on_grid = self._find_all_valid_set_from(self._cards_on_grid)

    #
    # TOOLS
    #

    def _get_int_from_flavors(self, flavors: str) -> int:
        """Converts a string of numbers (base 2~9) into an integer (same base with a twist).

        This function is necessary as it uses a convenient trick to avoid the loss of the
        0-padded values. Each unit represents a flavor.

        Args:
            flavors (str): Flavors.

        Returns:
            int: Flavors to integer.
        """
        return int(flavors) + self._twist

    def _is_valid_set(self, card_set: "Sequence[int]") -> bool:
        """Sanity check for a set.

        Only a group of exactly ``rows`` (3) distinct cards can be a set. It then abides by the
        following rule: If you can sort a group of X cards into "X - 1 of ____ and 1 of ____",
        then it is not a set.

        Args:
            card_set (Sequence[int]): Cards of the deck (anything else may raise ValueError).

        Returns:
            bool: True if valid, False if not.
        """
        # Without this guard the rule below accepts 1 card, 2 cards that differ on every feature,
        # 4 or more cards, and the same card repeated.
        if len(card_set) != self._rows or len(set(card_set)) != self._rows:
            return False

        # zip(*...) is the transpose (np.transpose equivalent): one tuple of flavors per feature.
        for flavors in zip(*map(str, card_set), strict=True):
            flavor_count = flavors.count(most_frequent_flavor(list(flavors)))
            if flavor_count not in (1, self._rows):
                return False
        return True

    def _find_all_valid_set_from(self, card_list: list[int]) -> list[list[int]]:
        """Returns a list of all the valid set from a list of cards.

        From 3 flavors on, the rule leaves exactly one card able to complete any ``rows - 1``
        cards into a set: on each feature, the flavor they all share, or the one flavor they all
        miss. So each group of ``rows - 1`` cards is completed and looked up, instead of testing
        every group of ``rows`` cards: C(n, rows - 1) groups instead of C(n, rows). With 2
        flavors a single card has no unique completion, so every group is tested.

        Args:
            card_list (list[int]): List of cards (possibly a playground).

        Returns:
            list[list[int]]: Either an empty list or a list of all the valid set found, in the
                order :meth:`_find_all_valid_set_by_testing` gives.
        """
        if self._rows < MIN_FLAVORS_TO_COMPLETE:
            return self._find_all_valid_set_by_testing(card_list)

        position = {card: index for index, card in enumerate(card_list)}
        cards_flavors = [tuple(map(int, str(card))) for card in card_list]
        all_valid_sets: list[list[int]] = []
        for group in combinations(range(len(card_list)), self._rows - 1):
            completing = self._completing_card([cards_flavors[index] for index in group])
            # Only a completing card after the group's last one, so each set is found once.
            if completing is not None and position.get(completing, -1) > group[-1]:
                all_valid_sets.append(sorted([*(card_list[index] for index in group), completing]))
        return all_valid_sets

    def _completing_card(self, group_flavors: list[tuple[int, ...]]) -> int | None:
        """Names the only card that completes ``rows - 1`` cards into a set (3+ flavors).

        Args:
            group_flavors (list[tuple[int, ...]]): Each card's flavors, one digit per feature.

        Returns:
            int | None: The completing card, or None when a feature has neither one shared flavor
                nor all-different flavors (no card can complete the group).
        """
        all_flavors_total = self._rows * (self._rows + 1) // 2  # flavors are the digits 1..rows
        completing = 0
        for flavors in zip(*group_flavors, strict=True):
            distinct = len(set(flavors))
            if distinct == 1:
                flavor = flavors[0]
            elif distinct == len(flavors):
                flavor = all_flavors_total - sum(flavors)  # the one flavor none of them has
            else:
                return None
            completing = completing * 10 + flavor
        return completing

    def _find_all_valid_set_by_testing(self, card_list: list[int]) -> list[list[int]]:
        """Returns every valid set by testing each group of ``rows`` cards with the rule.

        The reference search: :meth:`_find_all_valid_set_from` uses it with 2 flavors, and the
        tests check the faster completion search against it.

        Args:
            card_list (list[int]): List of cards (possibly a playground).

        Returns:
            list[list[int]]: Either an empty list or a list of all the valid set found.
        """
        return [
            sorted(card_set)
            for card_set in combinations(card_list, self._rows)
            if self._is_valid_set(card_set)
        ]

    def _split_list(self, list_to_split: list[int], chunk_size: int) -> list[list[int]]:
        """Returns a list of list of a desired lenght.

        Args:
            list_to_split (list[int]): Flatlist to split.
            chunk_size (int): Lenght of the sublist.

        Returns:
            list[list[int]]: List of sublist.
        """
        return [list_to_split[i : i + chunk_size] for i in range(0, len(list_to_split), chunk_size)]

    #
    # CRUD (PUBLIC)
    #

    def arrange_cards_to_grid(self) -> list[list[int]]:
        """Returns the current state of the grid, but as a list of list.

        Returns:
            list[list[int]]: List of list of 3 cards (or an empty list).
        """
        return self._split_list(self.get_displayed_cards(), self._rows)

    def get_displayed_cards(self) -> list[int]:
        """Returns the list of cards currently on display.

        Returns:
            list[int]: List of cards.
        """
        return list(self._cards_on_grid)

    # TODO(dead?): only the tests call it, to cross-check the brute-force count of sets.
    def get_size_all_time_unique_sets(self) -> int:
        """Returns the number of possible sets one can make from the whole deck.

        Returns:
            int: Number of possible sets from the whole deck.
        """
        n = self._rows**self._cols
        sub_valid = 0

        cptr = self._rows - 1
        while cptr >= PAIR_SIZE:
            sub_valid = sub_valid + math.comb(n, cptr)
            cptr = cptr - 1

        return int(sub_valid / self._rows)

    def get_unique_sets_on_grid(self) -> list[list[int]]:
        """Returns the unique set(s) found from the playground.

        Returns:
            list[list[int]]: List of the unique set(s) found from the playground.
        """
        return [card_set[:] for card_set in self._unique_sets_on_grid]

    def has_unique_sets_on_grid(self) -> bool:
        """Cheaply checks whether at least one valid set exists on the playground.

        Prefer this over ``bool(get_unique_sets_on_grid())`` when the actual sets aren't needed --
        it skips copying the (potentially large) list of sets just to test for emptiness.

        Returns:
            bool: True if at least one valid set is on the grid, False otherwise.
        """
        return bool(self._unique_sets_on_grid)

    def get_number_cards_left_in_deck(self) -> int:
        """Returns the amount of cards left in the drawing pile.

        Returns:
            int: Cards left.
        """
        return len(self._shuffled_cards_id_in_deck)

    def update_unique_sets_on_grid(self) -> None:
        """Update the list of unique set(s) found from the playground."""
        self._unique_sets_on_grid = self._find_all_valid_set_from(self._cards_on_grid)

    def is_missing_cards_on_grid(self) -> bool:
        """Checks if the default amount of cards to be expected on the grid is met.

        Returns:
            bool: True if cards should be added, False if not.
        """
        return len(self._cards_on_grid) < self._standard_nb_cards_on_grid

    def draw_cards_if_possible(self) -> bool:
        """Draws cards from the pile if any card are left in the pile.

        Returns:
            bool: True if successful, False if not.
        """
        if self._shuffled_cards_id_in_deck:
            self._cards_on_grid.extend(
                self._full_deck[card_id]
                for card_id in self._shuffled_cards_id_in_deck[: self._rows]
            )
            del self._shuffled_cards_id_in_deck[: self._rows]
            return True
        return False

    def fold_cards_if_possible(self, card_set: list[int]) -> bool:
        """Folds cards in the provided set from the playground if the set is valid.

        Args:
            card_set (list[int]): Supposedly valid set.

        Returns:
            bool: True if successful, False if not.
        """
        # Both checks run before anything is removed, so a rejected set never alters the grid.
        # Membership comes first: _is_valid_set expects cards of the deck, and it guarantees
        # distinct cards, so each remove() below finds its card.
        if not set(card_set).issubset(self._cards_on_grid) or not self._is_valid_set(card_set):
            return False

        for card in card_set:
            self._cards_on_grid.remove(card)
        return True

    def grid_as_str(self) -> str:
        """Formats the current playground for human-readable display (console or logs).

        Callers decide where this goes (``print()`` for a CLI demo, ``logger.debug()`` for the
        served app) rather than this method printing directly -- see ``ViewModelApp`` for why.

        Returns:
            str: One row per line, e.g. ``"[1121, 2212, 3333]"``.
        """
        return "\n".join(str(line) for line in self.arrange_cards_to_grid())
