"""Logging: secrets stay out of the logs, request data is DEBUG only, handlers get closed."""

import json
import logging
from typing import TYPE_CHECKING, override

from pyset.modules.misc import logreset
from pyset.session_store import LogEvent
from tests.api_support import ADMIN_SECRET, GAME_SECRET, body, create_game
from tests.game_support import ALICE

if TYPE_CHECKING:
    import pytest

    from pyset.view_model_app import ViewModelApp

#: A game secret over SESSION_NAME_MAX_CHARS: its request fails validation, whose error is logged.
OVERSIZED_SECRET = "oversized-" * 10


def _exercise_every_secret_path(vm: "ViewModelApp") -> None:
    """Sends requests carrying secrets through every logged path: success, refusal, bad input.

    Args:
        vm: The view model.
    """
    _ = create_game(vm, ALICE, game_secret=GAME_SECRET)
    _ = vm.get_game(body(game_secret=GAME_SECRET))
    _ = vm.get_game(body(game_secret="wrong"))
    _ = vm.init_set_game(body(game_secret=OVERSIZED_SECRET))
    _ = vm.init_set_game('{"gameID": "x", "gameSecret": "' + GAME_SECRET)  # invalid JSON
    _ = vm.delete_running_games(json.dumps({"secret": "wrong"}))
    _ = vm.delete_running_games(json.dumps({"secret": ADMIN_SECRET}))


def test_secrets_never_reach_the_logs(
    vm: "ViewModelApp", caplog: "pytest.LogCaptureFixture"
) -> None:
    """No log record, at any level, holds a game secret or the admin secret."""
    caplog.set_level(logging.DEBUG)

    _exercise_every_secret_path(vm)

    assert caplog.records, "nothing was logged: the test would prove nothing"
    for record in caplog.records:
        message = record.getMessage()
        for secret in (GAME_SECRET, OVERSIZED_SECRET, ADMIN_SECRET):
            assert secret not in message, f"{secret!r} logged by {record.name}: {message}"


def test_received_data_is_logged_at_debug_level_only(
    vm: "ViewModelApp", caplog: "pytest.LogCaptureFixture"
) -> None:
    """At INFO, request payloads aren't logged at all."""
    caplog.set_level(logging.INFO)

    _ = create_game(vm, ALICE)

    assert not [r for r in caplog.records if LogEvent.DATA_RECEIVED.value in r.getMessage()]


class _ClosingHandler(logging.NullHandler):
    """Handler recording whether it was closed (and dropping every record)."""

    def __init__(self) -> None:
        """Starts open."""
        super().__init__()
        self.was_closed: bool = False

    @override
    def close(self) -> None:
        """Records the close."""
        self.was_closed = True
        super().close()


def test_reset_logging_closes_the_handlers_it_removes(monkeypatch: "pytest.MonkeyPatch") -> None:
    """Removed handlers are closed, so their files and streams don't leak (ResourceWarning)."""
    handler = _ClosingHandler()
    root = logging.getLogger()
    # The root's own list is swapped, and restored afterwards, to keep pytest's handlers intact.
    monkeypatch.setattr(root, "handlers", [handler])

    logreset.reset_logging()

    assert root.handlers == []
    assert handler.was_closed
