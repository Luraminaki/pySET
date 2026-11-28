#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import dataclasses
import enum
from typing import TYPE_CHECKING, Annotated, ClassVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    StrictInt,
    StringConstraints,
)

from pyset.modules.game.models import PlayerStats

if TYPE_CHECKING:
    from pydantic import ValidationInfo

#: Cards in a submitted set. The API only deals classic grids (``Grid()``: 4 features of 3
#: flavors), whose sets are always 3 cards.
SET_SIZE = 3
#: Fewest characters in a new player's name, as the frontend asks (``PlayerCRUD.vue``).
PLAYER_NAME_MIN_CHARS = 3
#: ``#rrggbb``: what the frontend's ``<input type="color">`` sends. The color ends up in a
#: ``style`` attribute, so anything else (``red;background:url(...)``) is refused.
HEX_COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
#: Color of a player added without one.
DEFAULT_PLAYER_COLOR = "#000000"


class ApiError(enum.StrEnum):
    """Stable error codes returned to the client in the ``error`` field of a response.

    Values are part of the wire contract: the frontend matches them (``flask/assets/api.js`` maps
    them to messages, ``flask/stores/`` reacts to some), so none of these values may change even if
    renamed on the Python side.
    """

    PARAMS_ERROR = "PARAMS_ERROR"
    MAX_SESSIONS_REACHED = "MAX_SESSIONS_REACHED"
    INVALID_GAME_ID = "INVALID_GAME_ID"
    GAME_ID_DOES_NOT_EXIST = "GAME_ID_DOES_NOT_EXIST"
    NOT_ALLOWED = "NOT_ALLOWED"
    INVALID_PLAYER_NAME = "INVALID_PLAYER_NAME"
    PLAYER_NOT_FOUND = "PLAYER_NOT_FOUND"
    PLAYER_UNDER_PENALTY = "PLAYER_UNDER_PENALTY"
    CARDS_NOT_FOUND = "CARDS_NOT_FOUND"
    INVALID_SECRET = "INVALID_SECRET"
    NOT_FOUND = "NOT_FOUND"
    INTERNAL_ERROR = "INTERNAL_ERROR"


#
# REQUEST VALIDATION
#


@dataclasses.dataclass(frozen=True, slots=True)
class RequestLimits:
    """Configured length limits, passed as the pydantic ``context`` of every request validation.

    The limits come from :class:`pyset.modules.misc.models.AppConfig`, known only at runtime, so
    they can't be static ``Field`` bounds.
    """

    player_name_max_chars: int
    session_name_max_chars: int


def _limits(info: "ValidationInfo") -> RequestLimits:
    """Returns the limits a request is validated against.

    Args:
        info (ValidationInfo): Pydantic's validation info, whose context holds the limits.

    Returns:
        RequestLimits: The limits.

    Raises:
        TypeError: If the request was validated without a :class:`RequestLimits` context, a
            programming error that must not pass silently as "no limit".
    """
    context = info.context
    if not isinstance(context, RequestLimits):
        raise TypeError("Request models must be validated with a RequestLimits context")
    return context


def _at_most(value: str, max_chars: int) -> str:
    """Rejects a value longer than `max_chars`.

    Args:
        value (str): The (already stripped) value.
        max_chars (int): Longest value allowed.

    Returns:
        str: `value`, unchanged.

    Raises:
        ValueError: If `value` is too long (pydantic turns it into a validation error).
    """
    if len(value) > max_chars:
        raise ValueError(f"must be at most {max_chars} characters")
    return value


def _check_player_name(value: str, info: "ValidationInfo") -> str:
    """Bounds a player name by ``PLAYER_NAME_MAX_CHARS``.

    Args:
        value (str): The stripped name.
        info (ValidationInfo): Pydantic's validation info.

    Returns:
        str: `value`, unchanged.
    """
    return _at_most(value, _limits(info).player_name_max_chars)


def _check_session_text(value: str, info: "ValidationInfo") -> str:
    """Bounds a game id or game secret by ``SESSION_NAME_MAX_CHARS``.

    Args:
        value (str): The stripped value.
        info (ValidationInfo): Pydantic's validation info.

    Returns:
        str: `value`, unchanged.
    """
    return _at_most(value, _limits(info).session_name_max_chars)


#: A player name: stripped, not blank, at most ``PLAYER_NAME_MAX_CHARS``.
PlayerName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1), AfterValidator(_check_player_name)
]
#: A game id or game secret: stripped, at most ``SESSION_NAME_MAX_CHARS`` (may be empty).
SessionText = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_check_session_text)
]
#: A player color, ``#rrggbb``.
HexColor = Annotated[str, StringConstraints(pattern=HEX_COLOR_PATTERN)]
#: The cards of a submitted set: exactly ``SET_SIZE`` integers (no bools, floats or strings).
CardSet = Annotated[list[StrictInt], Field(min_length=SET_SIZE, max_length=SET_SIZE)]


#
# REQUESTS
#


class RequestModel(BaseModel):
    """Base of every request payload.

    ``hide_input_in_errors`` keeps the raw input (secrets included) out of validation error
    messages, which get logged.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(
        populate_by_name=True, hide_input_in_errors=True
    )


class BaseGameRequest(RequestModel):
    """Common payload shape shared by every session-scoped endpoint."""

    game_id: SessionText = Field(default="", alias="gameID")
    game_secret: SessionText = Field(default="", alias="gameSecret", repr=False)


class DeleteRunningGamesRequest(RequestModel):
    """Payload for the admin ``delete_running_games`` endpoint."""

    secret: str = Field(default="", repr=False)


class AddPlayerRequest(BaseGameRequest):
    """Payload for ``add_player``."""

    name: PlayerName
    color: HexColor = DEFAULT_PLAYER_COLOR


class RemovePlayerRequest(BaseGameRequest):
    """Payload for ``remove_player``."""

    name: PlayerName


class SubmitSetRequest(BaseGameRequest):
    """Payload for ``submit_set``."""

    player_name: PlayerName = Field(alias="playerName")
    cards_set: CardSet = Field(alias="set")


class ApplyPenaltyRequest(BaseGameRequest):
    """Payload for ``apply_penalty``."""

    player_name: PlayerName = Field(alias="playerName")


class ChangeGameStateRequest(BaseGameRequest):
    """Payload for ``change_game_state``."""

    enable_pause: bool = Field(default=False, alias="enablePause")


class ResetGameRequest(BaseGameRequest):
    """Payload for ``reset_game``."""

    hard: bool = True


#
# RESPONSES
#


class ApiResponse(BaseModel):
    """Common response envelope: every endpoint (except ``get_config``) returns at least this."""

    status: str
    error: str = ""


class VersionResponse(ApiResponse):
    """Response for ``get_version``."""

    version: str = ""


class RunningGameInfo(BaseModel):
    """Public summary of a single running game session."""

    game_id: str
    has_secret: bool


class RunningGamesResponse(ApiResponse):
    """Response for ``get_running_games``."""

    games: list[RunningGameInfo] = []


class PlayersInfosResponse(ApiResponse):
    """Response for ``get_players_infos``, and the shape returned by add/remove player."""

    players_stats: list[PlayerStats] = []
    game_state: str = ""


class SubmitSetResponse(ApiResponse):
    """Response for ``submit_set``."""

    is_valid: bool = False
    set: list[int] = []
    player_name: str = ""
    game_state: str = ""


class GameGridResponse(ApiResponse):
    """Response shape shared by ``change_game_state`` and ``get_game``."""

    grid: list[list[int]] = []
    draw_pile: int = 0
    game_state: str = ""


class GameStateResponse(ApiResponse):
    """Response for ``get_game_state``, ``reset_game`` and ``apply_penalty``."""

    game_state: str = ""


class HintsResponse(ApiResponse):
    """Response for ``get_hints``."""

    sets: list[list[int]] = []
    game_state: str = ""


class StatusEnumResponse(RootModel[dict[str, str]]):
    """Response for ``get_status_enum``: a dynamic {name: name} mapping, not a fixed field set."""


class PublicConfigResponse(RootModel[dict[str, object]]):
    """Secret-free view of :class:`pyset.modules.misc.models.AppConfig`, flat (no envelope)."""
