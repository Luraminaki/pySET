"""Tests for pyset.session_store.SessionStore."""

import logging
import threading
import time
from typing import TYPE_CHECKING

import pytest

from pyset.modules.game.game import Game
from pyset.modules.game.set import Grid
from pyset.modules.misc.models import AppConfig
from pyset.session_store import CreateOutcome, GameSession, SessionStore

if TYPE_CHECKING:
    from collections.abc import Callable

#: Ids of the sessions of the multi-session scenarios.
GAME_IDS = ("g1", "g2", "g3")
#: Session TTL of the eviction scenarios, in seconds.
TTL_SECONDS = 100
#: ``last_accessed`` of a session idle since 1970: expired under any TTL.
EPOCH = 0
#: Threads racing in the concurrency scenarios.
RACERS = 20
#: Session cap of the concurrent-creation scenario: far below RACERS.
RACE_MAX_SESSIONS = 2
#: Longest any thread of the concurrency scenarios may wait, in seconds (only hit on a bug).
THREAD_TIMEOUT = 5.0
#: How long a thread blocked by a held session lock is watched, in seconds: ample for a lock that
#: doesn't serialize to let it in, and all a passing test pays for the check.
BLOCKED_PROBE_SECONDS = 0.05


def _make_session(last_accessed: int | None = None) -> GameSession:
    """Builds a session.

    Args:
        last_accessed: Its ``last_accessed`` stamp. Defaults to now.

    Returns:
        GameSession: The session.
    """
    return GameSession(
        game=Game(Grid()),
        last_accessed=int(time.time()) if last_accessed is None else last_accessed,
    )


def _config(max_sessions: int, ttl_seconds: int = TTL_SECONDS) -> AppConfig:
    """Builds a small configuration.

    Args:
        max_sessions: Session cap.
        ttl_seconds: Session TTL.

    Returns:
        AppConfig: The configuration.
    """
    return AppConfig.model_validate(
        {"MAX_SESSIONS": max_sessions, "SESSION_TTL_SECONDS": ttl_seconds}
    )


def _store(config: AppConfig) -> SessionStore:
    """Builds a store reading a given configuration.

    Args:
        config: The configuration.

    Returns:
        SessionStore: The store.
    """
    return SessionStore(config=config, logger=logging.getLogger(__name__))


def _full_store_with_an_expired_session() -> SessionStore:
    """Builds a store capped at two sessions, holding an expired one and an active one.

    Returns:
        SessionStore: The store: ``GAME_IDS[0]`` expired, ``GAME_IDS[1]`` active.
    """
    store = _store(_config(max_sessions=2))
    _ = store.create_if_missing(GAME_IDS[0], lambda: _make_session(last_accessed=EPOCH))
    _ = store.create_if_missing(GAME_IDS[1], _make_session)
    return store


class _Workers:
    """Threads whose failures reach the test: an assert or error in a worker fails the test."""

    def __init__(self) -> None:
        """Starts with no thread."""
        self._threads: list[threading.Thread] = []
        self._errors: list[Exception] = []

    def start(self, target: "Callable[[], object]") -> None:
        """Runs a callable in a new thread, keeping whatever it raises for :meth:`join`.

        Args:
            target: What the thread runs.
        """

        def run() -> None:
            """Runs the target, recording its exception instead of losing it in the thread."""
            try:
                _ = target()
            # A thread's top level: whatever a worker raises must reach the test thread.
            except Exception as error:  # pylint: disable=broad-exception-caught  # see above
                self._errors.append(error)

        thread = threading.Thread(target=run)
        self._threads.append(thread)
        thread.start()

    def join(self) -> None:
        """Waits for every thread, then fails if one is stuck or raised."""
        for thread in self._threads:
            thread.join(timeout=THREAD_TIMEOUT)
        assert not any(thread.is_alive() for thread in self._threads), "a thread is stuck"
        assert self._errors == []


def _run_together(targets: "list[Callable[[], object]]") -> None:
    """Runs callables in threads released at the same instant, and waits for all of them.

    Args:
        targets: What each thread runs.
    """
    start = threading.Barrier(len(targets), timeout=THREAD_TIMEOUT)

    def released(target: "Callable[[], object]") -> "Callable[[], None]":
        """Wraps a target so it waits for every other thread before running.

        Args:
            target: The callable.

        Returns:
            Callable[[], None]: What the thread runs.
        """

        def run() -> None:
            """Waits at the barrier, then runs the target."""
            _ = start.wait()
            _ = target()

        return run

    workers = _Workers()
    for target in targets:
        workers.start(released(target))
    workers.join()


def test_starts_empty(session_store: SessionStore) -> None:
    """A new store has no session."""
    assert len(session_store) == 0
    assert session_store.get(GAME_IDS[0]) is None


def test_create_if_missing_creates_a_session(session_store: SessionStore) -> None:
    """A missing session is created, and returned."""
    outcome, session = session_store.create_if_missing(GAME_IDS[0], _make_session)

    assert outcome is CreateOutcome.CREATED
    assert session is session_store.get(GAME_IDS[0])
    assert len(session_store) == 1


def test_create_if_missing_does_not_overwrite_an_existing_session(
    session_store: SessionStore,
) -> None:
    """An existing session is kept, and returned, and the factory isn't used."""
    _ = session_store.create_if_missing(GAME_IDS[0], lambda: _make_session(last_accessed=EPOCH))

    outcome, session = session_store.create_if_missing(GAME_IDS[0], _make_session)

    assert outcome is CreateOutcome.EXISTING
    assert session is not None
    assert session.last_accessed == EPOCH


def test_create_if_missing_refuses_once_full() -> None:
    """Past the cap, nothing is created and the outcome says FULL."""
    store = _store(_config(max_sessions=1))
    _ = store.create_if_missing(GAME_IDS[0], _make_session)

    outcome, session = store.create_if_missing(GAME_IDS[1], _make_session)

    assert (outcome, session) == (CreateOutcome.FULL, None)
    assert store.get(GAME_IDS[1]) is None


def test_create_if_missing_evicts_expired_sessions_to_make_room() -> None:
    """A full table drops its expired sessions (only those) before refusing."""
    store = _full_store_with_an_expired_session()

    outcome, _session = store.create_if_missing(GAME_IDS[2], _make_session)

    assert outcome is CreateOutcome.CREATED
    assert [game_id for game_id, _ in store.items()] == [GAME_IDS[1], GAME_IDS[2]]


def test_create_if_missing_only_calls_factory_once_under_concurrency(
    session_store: SessionStore,
) -> None:
    """Racing creations of one id build it once."""
    calls: list[int] = []
    count_lock = threading.Lock()

    def factory() -> GameSession:
        """Counts its calls.

        Returns:
            GameSession: A fresh session.
        """
        with count_lock:
            calls.append(1)
        return _make_session()

    _run_together(
        [lambda: session_store.create_if_missing(GAME_IDS[0], factory)] * RACERS,
    )

    assert len(calls) == 1
    assert len(session_store) == 1


def test_concurrent_creations_never_exceed_max_sessions() -> None:
    """Racing creations of distinct ids stop exactly at the cap."""
    store = _store(_config(max_sessions=RACE_MAX_SESSIONS))
    outcomes: list[CreateOutcome] = []

    def create(game_id: str) -> "Callable[[], None]":
        """Builds a racer creating one id.

        Args:
            game_id: The id.

        Returns:
            Callable[[], None]: The racer.
        """
        return lambda: outcomes.append(store.create_if_missing(game_id, _make_session)[0])

    _run_together([create(f"game-{index}") for index in range(RACERS)])

    assert len(store) == RACE_MAX_SESSIONS
    assert outcomes.count(CreateOutcome.CREATED) == RACE_MAX_SESSIONS
    assert outcomes.count(CreateOutcome.FULL) == RACERS - RACE_MAX_SESSIONS


def test_clear_removes_everything(session_store: SessionStore) -> None:
    """clear() empties the table."""
    for game_id in GAME_IDS[:2]:
        _ = session_store.create_if_missing(game_id, _make_session)

    session_store.clear()

    assert len(session_store) == 0
    assert all(session_store.get(game_id) is None for game_id in GAME_IDS[:2])


def test_items_returns_a_snapshot_not_a_live_view(session_store: SessionStore) -> None:
    """items() is a copy: later creations don't show in it."""
    _ = session_store.create_if_missing(GAME_IDS[0], _make_session)

    snapshot = session_store.items()
    _ = session_store.create_if_missing(GAME_IDS[1], _make_session)

    assert len(snapshot) == 1
    assert len(session_store.items()) == 2


def test_is_full(session_store: SessionStore, app_config: AppConfig) -> None:
    """is_full() turns True at exactly the cap."""
    for index in range(app_config.max_sessions):
        assert not session_store.is_full()
        _ = session_store.create_if_missing(f"game-{index}", _make_session)

    assert session_store.is_full()


def test_is_full_reads_the_config_live() -> None:
    """Changing the config after construction takes effect immediately (no snapshot)."""
    config = _config(max_sessions=1)
    store = _store(config)
    _ = store.create_if_missing(GAME_IDS[0], _make_session)
    assert store.is_full()

    config.max_sessions = 2

    assert not store.is_full()


def test_evict_inactive_is_a_noop_when_not_full(session_store: SessionStore) -> None:
    """Expired sessions stay while there is room."""
    _ = session_store.create_if_missing(GAME_IDS[0], lambda: _make_session(last_accessed=EPOCH))

    session_store.evict_inactive()

    assert session_store.get(GAME_IDS[0]) is not None


def test_evict_inactive_removes_only_stale_sessions_once_full() -> None:
    """Once full, the expired sessions go and the active ones stay."""
    store = _full_store_with_an_expired_session()

    store.evict_inactive()

    assert store.get(GAME_IDS[0]) is None
    assert store.get(GAME_IDS[1]) is not None


def test_locked_yields_none_for_a_missing_session(session_store: SessionStore) -> None:
    """locked() on an unknown id yields None."""
    with session_store.locked(GAME_IDS[0]) as session:
        assert session is None


def test_locked_yields_the_session_when_found(session_store: SessionStore) -> None:
    """locked() yields the stored session."""
    _, created = session_store.create_if_missing(GAME_IDS[0], _make_session)

    with session_store.locked(GAME_IDS[0]) as session:
        assert session is created


def test_locked_releases_the_lock_even_if_the_body_raises(session_store: SessionStore) -> None:
    """An exception inside the block still releases the session's lock."""
    _, created = session_store.create_if_missing(GAME_IDS[0], _make_session)
    assert created is not None

    with pytest.raises(ValueError, match="boom"), session_store.locked(GAME_IDS[0]):
        raise ValueError("boom")

    assert not created.lock.locked()


def test_locked_serializes_concurrent_access_to_the_same_session(
    session_store: SessionStore,
) -> None:
    """A second holder waits until the first one leaves the block."""
    _ = session_store.create_if_missing(GAME_IDS[0], _make_session)
    order: list[str] = []
    first_is_in, second_is_starting = threading.Event(), threading.Event()
    second_is_in, release_first = threading.Event(), threading.Event()
    workers = _Workers()

    def hold_the_lock() -> None:
        """Holds the session until told to leave."""
        with session_store.locked(GAME_IDS[0]):
            order.append("first-in")
            first_is_in.set()
            assert release_first.wait(timeout=THREAD_TIMEOUT)
            order.append("first-out")

    def acquire_afterwards() -> None:
        """Enters once the first holder has left."""
        second_is_starting.set()
        with session_store.locked(GAME_IDS[0]):
            order.append("second-in")
            second_is_in.set()

    workers.start(hold_the_lock)
    assert first_is_in.wait(timeout=THREAD_TIMEOUT)
    workers.start(acquire_afterwards)
    assert second_is_starting.wait(timeout=THREAD_TIMEOUT)

    # The second thread is on its way in: a lock that doesn't serialize lets it through.
    assert not second_is_in.wait(timeout=BLOCKED_PROBE_SECONDS)
    release_first.set()
    workers.join()

    assert order == ["first-in", "first-out", "second-in"]


def test_touch_updates_last_accessed(session_store: SessionStore) -> None:
    """touch() stamps the session with now."""
    _, session = session_store.create_if_missing(
        GAME_IDS[0], lambda: _make_session(last_accessed=EPOCH)
    )
    assert session is not None

    SessionStore.touch(session)

    assert session.last_accessed > EPOCH
