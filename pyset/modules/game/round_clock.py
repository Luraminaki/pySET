"""Round clock of a SET game: how long the players have been looking for the current set."""

import time
from typing import NamedTuple


class Pause(NamedTuple):
    """A stretch of time during which the game clock didn't run: ``time.monotonic()`` stamps."""

    start: float
    end: float


class RoundClock:
    """Measures the play time of the current round, leaving pauses out.

    A round runs from the start of the game, or from the last valid set or refill, to the next
    valid set. All stamps are ``time.monotonic()`` seconds, so a wall-clock change can't skew them.
    Pausing twice, or running a clock that already runs, changes nothing. A clock that never ran
    counts as paused since its creation, so the time before the start is no play time either.
    """

    def __init__(self) -> None:
        """Initializes a clock that has not started yet (paused since now)."""
        self._round_start: float | None = None  # Paused time excluded; None unless running
        self._banked_seconds: float = 0.0  # Round time played before the current pause
        self._pause_start: float | None = time.monotonic()  # None unless paused

    @property
    def round_start(self) -> float | None:
        """Float | None: Stamp the round started at, paused time excluded; None unless running."""
        return self._round_start

    def run(self) -> Pause | None:
        """Starts or resumes the clock.

        Returns:
            Pause | None: The pause that just ended (from the creation if the clock never ran),
                None if the clock was already running.
        """
        if self._pause_start is None:
            return None  # Already running: restarting would erase the round time played so far.

        now = time.monotonic()
        pause = Pause(start=self._pause_start, end=now)
        self._pause_start = None
        self._round_start = now - self._banked_seconds
        self._banked_seconds = 0.0
        return pause

    def pause(self) -> None:
        """Stops the clock, banking the round time played so far (none if it never ran)."""
        if self._pause_start is not None:
            return  # A second pause must neither bank the round time again nor move the start.

        now = time.monotonic()
        if self._round_start is not None:
            self._banked_seconds = now - self._round_start
        self._round_start = None
        self._pause_start = now

    def new_round(self) -> None:
        """Restarts the round time from 0: now if running, else when the clock next runs."""
        self._banked_seconds = 0.0
        if self._round_start is not None:
            self._round_start = time.monotonic()
