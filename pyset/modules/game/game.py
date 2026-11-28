#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import enum
import random
from typing import TYPE_CHECKING
from uuid import uuid4

from pyset.modules.game.models import PlayerActionResult, SubmitSetResult
from pyset.modules.game.player import Player
from pyset.modules.game.round_clock import RoundClock

if TYPE_CHECKING:
    from pyset.modules.game.set import Grid

#: Players allowed in a game until :meth:`Game.set_max_player` says otherwise.
DEFAULT_MAX_PLAYERS = 4
#: Seconds a penalized player is blocked until :meth:`Game.set_penalty_time` says otherwise.
DEFAULT_PENALTY_SECONDS = 20


class GameState(enum.Enum):
    """Lifecycle states a :class:`Game` moves through."""

    NEW = enum.auto()
    RUNNING = enum.auto()
    PAUSED = enum.auto()
    ENDED = enum.auto()
    UNDEFINED = enum.auto()


class Game:
    """Orchestrates players, timers and penalties around a :class:`pyset.modules.game.set.Grid`."""

    def __init__(self, grid: "Grid", rand: random.Random | None = None):
        """Initializes a Game.

        Args:
            grid (Grid): Playground the game is played on.
            rand (random.Random | None, optional): Source of the AI players' picks; pass a seeded
                one to replay a game. Defaults to None (a new, unseeded ``random.Random``).
        """
        self._rand: random.Random = rand if rand is not None else random.Random()

        self._clock: RoundClock = RoundClock()

        self._max_players: int = DEFAULT_MAX_PLAYERS
        self._penalty_time: float = DEFAULT_PENALTY_SECONDS
        self._players: list[Player] = []

        self._game_state: GameState = GameState.NEW

        self.grid: Grid = grid

    def _select_player_from_name(self, player_name: str) -> tuple[Player | None, int]:
        """Finds a live player by name.

        Args:
            player_name (str): Name to look for.

        Returns:
            tuple[Player | None, int]: The player and its index, or (None, -1) if not found.
        """
        for player_id, player in enumerate(self._players):
            if player.name == player_name:
                return player, player_id
        return None, -1

    def set_penalty_time(self, penalty_time: float) -> float:
        """Sets the penalty duration.

        Args:
            penalty_time (float): Penalty duration, in seconds.

        Returns:
            float: The penalty duration that was set.
        """
        self._penalty_time = penalty_time
        return self._penalty_time

    def set_max_player(self, max_players: int) -> int:
        """Sets the maximum number of players allowed in this game.

        Args:
            max_players (int): Maximum number of players.

        Returns:
            int: The maximum that was set.
        """
        self._max_players = max_players
        return self._max_players

    def get_players(self) -> list[Player]:
        """Returns a shallow copy of the current player roster.

        A shallow copy is enough: callers only ever read the players (e.g. via ``get_stats()``),
        never mutate them, so there's no need to deep-copy each ``Player``'s internal state -- this
        just protects the internal list itself from being appended to/removed from externally.

        Returns:
            list[Player]: Players currently in the game.
        """
        return list(self._players)

    def add_player(
        self,
        player_name: str | None,
        player_color: str = "#000000",
        is_ai: bool = False,
        difficulty: str | None = None,
    ) -> PlayerActionResult:
        """Adds a new player to the game.

        Args:
            player_name (str | None): Desired display name.
            player_color (str, optional): Hex color used by the frontend. Defaults to '#000000'.
            is_ai (bool, optional): Whether this player is bot-controlled. Defaults to False.
            difficulty (str | None, optional): AI difficulty tier, if any. Defaults to None.

        Returns:
            PlayerActionResult: Outcome of the operation.
        """
        if player_name is None:
            return PlayerActionResult(status=False, error="PLAYER_NAME_IS_NONE")

        if len(self._players) >= self._max_players:
            return PlayerActionResult(status=False, error="MAX_PLAYER_REACHED")

        if is_ai:
            player_name = player_name if player_name else f"bot-{str(uuid4()).split('-', 1)[0]}"

        player, _ = self._select_player_from_name(player_name=player_name)
        if player is not None:
            return PlayerActionResult(status=False, error="PLAYER_NAME_ALREADY_EXISTS")

        self._players.append(Player(player_name, player_color, is_ai, difficulty))

        return PlayerActionResult(status=True)

    def remove_player(self, player_name: str) -> PlayerActionResult:
        """Removes a player from the game by name.

        Args:
            player_name (str): Name of the player to remove.

        Returns:
            PlayerActionResult: Outcome of the operation.
        """
        if not self._players:
            return PlayerActionResult(status=False, error="NO_PLAYER")

        player, player_id = self._select_player_from_name(player_name=player_name)
        if player is None:
            return PlayerActionResult(status=False, error="PLAYER_DOES_NOT_EXIST")

        del self._players[player_id]

        return PlayerActionResult(status=True)

    def submit_set_from_player_name(
        self, player_name: str, card_set: list[int] | None = None
    ) -> SubmitSetResult:
        """Attempts to submit a set on behalf of a named player.

        Only a RUNNING game takes submissions. A valid set refills the grid and starts a new
        round; an invalid one penalizes the player and leaves the round clock alone.

        Args:
            player_name (str): Name of the player submitting.
            card_set (list[int] | None, optional): Cards claimed to form a valid set. Ignored (and
                replaced by a random valid set) if the player is AI-controlled. Defaults to None.

        Returns:
            SubmitSetResult: Outcome of the submission.
        """
        card_set = [] if card_set is None else card_set

        if self._game_state == GameState.ENDED:
            return SubmitSetResult(status=False, cards_set=card_set, error="GAME_ENDED")

        player, _ = self._select_player_from_name(player_name=player_name)
        if player is None:
            return SubmitSetResult(status=False, cards_set=card_set, error="PLAYER_IS_NONE")

        # The round clock only has a start while RUNNING: answer times need one.
        round_start = self._clock.round_start
        if self._game_state != GameState.RUNNING or round_start is None:
            return SubmitSetResult(status=False, cards_set=card_set, error="GAME_NOT_RUNNING")

        if player.is_ai:  # TODO(dead?): AI players can't be added through the API yet
            card_set = self._pick_ai_set()

        if player.is_under_penalty(self._penalty_time):
            player_name_upper = player.name.upper()
            return SubmitSetResult(
                status=False,
                cards_set=card_set,
                error=f"PLAYER_{player_name_upper}_STILL_UNDER_PENALTY",
            )

        status = player.submit_set(card_set, round_start, self.grid.fold_cards_if_possible)

        if status:
            _ = self._refill_grid()
            self.reset_timer()

        error = "" if status else f"INVALID_SET_PENALTY_APPLIED_TO_{player.name.upper()}"
        return SubmitSetResult(status=status, cards_set=card_set, error=error)

    # TODO(dead?): AI players can't be added through the API yet
    def _pick_ai_set(self) -> list[int]:
        """Picks a random valid set from the grid for an AI player.

        Returns:
            list[int]: A valid set, or an empty (so invalid) one if the grid holds none.
        """
        possible_sets = self.grid.get_unique_sets_on_grid()
        return self._rand.choice(possible_sets) if possible_sets else []

    def apply_penalty_from_player_name(self, player_name: str) -> PlayerActionResult:
        """Applies a penalty to a named player.

        Args:
            player_name (str): Name of the player to penalize.

        Returns:
            PlayerActionResult: Outcome of the operation.
        """
        player, _ = self._select_player_from_name(player_name=player_name)
        if player is None:
            return PlayerActionResult(status=False, error="PLAYER_IS_NONE")

        _ = player.apply_penalty()
        return PlayerActionResult(status=True)

    def _refill_grid(self) -> bool:
        """Draws cards up to the standard layout, then until a set shows, and detects the end.

        Returns:
            bool: True if any card was drawn.
        """
        self.grid.update_unique_sets_on_grid()
        drew = False

        if self.grid.is_missing_cards_on_grid() and self.grid.draw_cards_if_possible():
            drew = True
            self.grid.update_unique_sets_on_grid()

        while not self.grid.has_unique_sets_on_grid() and self.grid.draw_cards_if_possible():
            drew = True
            self.grid.update_unique_sets_on_grid()

        if self.is_game_ended():
            self._game_state = GameState.ENDED
        return drew

    def update_game(self, enable_pause: bool = False) -> None:
        """Refreshes the grid (drawing cards as needed) and starts, pauses or resumes the game.

        Drawing cards starts a new round. Asking a RUNNING game to run, or a PAUSED game to pause,
        leaves the round clock untouched.

        Args:
            enable_pause (bool, optional): Whether to pause the game. Defaults to False.
        """
        drew = self._refill_grid()
        if self._game_state == GameState.ENDED:
            return

        self.toggle_timer(enable_pause)
        if drew:
            self.reset_timer()

    def toggle_timer(self, enable_pause: bool = False) -> None:
        """Pauses or starts/resumes the game timer.

        Resuming shifts every penalty by the part of the pause that just ended (or of the time
        before the start) it was waiting through, so only play time serves it.

        Args:
            enable_pause (bool, optional): Whether to pause the game. Defaults to False.
        """
        if self._game_state in {GameState.ENDED, GameState.UNDEFINED}:
            return

        if enable_pause:
            self._clock.pause()
            self._game_state = GameState.PAUSED
            return

        pause = self._clock.run()
        if pause is not None:
            for player in self._players:
                _ = player.resume_penalty(pause)
        self._game_state = GameState.RUNNING

    def reset_timer(self) -> None:
        """Starts a new round: its clock restarts from 0 (now if RUNNING, else at the resume)."""
        self._clock.new_round()

    def is_game_ended(self) -> bool:
        """Checks whether the game has ended (no cards left, no set on the grid).

        Returns:
            bool: True if the game has ended, False otherwise.
        """
        return (
            self.grid.get_number_cards_left_in_deck() == 0
            and not self.grid.has_unique_sets_on_grid()
        )

    def get_game_state(self) -> str:
        """Returns the current game state.

        Returns:
            str: Name of the current :class:`GameState`.
        """
        return self._game_state.name
