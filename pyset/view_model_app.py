#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import hmac
import logging
import time
from typing import TYPE_CHECKING

from pydantic import ValidationError

from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.web import game_actions
from pyset.modules.web.api_export import export
from pyset.modules.web.game_actions import error_response
from pyset.modules.web.models import (
    AddPlayerRequest,
    ApiError,
    ApiResponse,
    ApplyPenaltyRequest,
    BaseGameRequest,
    ChangeGameStateRequest,
    DeleteRunningGamesRequest,
    PublicConfigResponse,
    RemovePlayerRequest,
    RequestLimits,
    ResetGameRequest,
    RunningGameInfo,
    RunningGamesResponse,
    StatusEnumResponse,
    SubmitSetRequest,
    VersionResponse,
)
from pyset.session_store import CreateOutcome, GameSession, LogEvent, SessionStore

if TYPE_CHECKING:
    from collections.abc import Callable

    from pyset.modules.misc.models import AppConfig
    from pyset.modules.web.models import RequestModel

logger = logging.getLogger(__name__)


def _secrets_match(expected: str, given: str) -> bool:
    """Compares two secrets in constant time.

    Args:
        expected (str): The stored secret.
        given (str): The secret sent by the client.

    Returns:
        bool: True if they are equal.
    """
    # Bytes, because compare_digest refuses str holding non-ASCII characters.
    return hmac.compare_digest(expected.encode(), given.encode())


class ViewModelApp:
    """Bridges the Flask API (see :mod:`pyset.modules.web.app_factory`) and the game engine."""

    def __init__(self, conf: "AppConfig"):
        """Initializes the ViewModelApp.

        Args:
            conf (AppConfig): Application configuration.
        """
        self.config: AppConfig = conf
        self.sessions: SessionStore = SessionStore(config=conf, logger=logger)
        logger.info("%s version %s", self.__class__.__name__, conf.version)

    ################################################
    #              PRIVATE  FUNCTIONS              #
    ################################################

    def _parse[ReqT: "RequestModel"](
        self, request_model: type[ReqT], params: bytes | str | None
    ) -> ReqT | ApiError:
        """Parses a raw JSON payload, bounded by the configured limits.

        Args:
            request_model (type[ReqT]): Pydantic model the payload is parsed into.
            params (bytes | str | None): Raw JSON payload; empty means ``{}``.

        Returns:
            ReqT | ApiError: The request, or ``PARAMS_ERROR``.
        """
        limits = RequestLimits(
            player_name_max_chars=self.config.player_name_max_chars,
            session_name_max_chars=self.config.session_name_max_chars,
        )
        try:
            request = request_model.model_validate_json(params or "{}", context=limits)
        except ValidationError as err:
            # The models hide the input in their errors: the raw body may hold secrets.
            logger.warning("%s: %s", ApiError.PARAMS_ERROR.value, err)
            return ApiError.PARAMS_ERROR

        logger.debug("%s: %r", LogEvent.DATA_RECEIVED.value, request)
        return request

    def _parse_game_request[ReqT: BaseGameRequest](
        self, request_model: type[ReqT], params: bytes | str | None
    ) -> ReqT | ApiResponse:
        """Parses a request that names a game, refusing one without a game id.

        Args:
            request_model (type[ReqT]): Pydantic model the payload is parsed into.
            params (bytes | str | None): Raw JSON payload.

        Returns:
            ReqT | ApiResponse: The request, or the error envelope to answer with.
        """
        request = self._parse(request_model, params)
        if isinstance(request, ApiError):
            return error_response(request)
        if not request.game_id:
            return error_response(ApiError.INVALID_GAME_ID)
        return request

    def _with_session[ReqT: BaseGameRequest](
        self,
        request_model: type[ReqT],
        params: bytes | str | None,
        action: "Callable[[ReqT, GameSession], ApiResponse]",
    ) -> ApiResponse:
        """Runs `action` on the session a request names, once its secret is checked.

        The session is looked up, locked, checked and handed to `action` as one object: it can't
        be swapped (cleared, evicted, recreated) between the check and the action.

        Args:
            request_model (type[ReqT]): Pydantic model the payload is parsed into.
            params (bytes | str | None): Raw JSON payload.
            action (Callable[[ReqT, GameSession], ApiResponse]): Runs under the session's lock.

        Returns:
            ApiResponse: The result of `action`, or the error envelope.
        """
        request = self._parse_game_request(request_model, params)
        if isinstance(request, ApiResponse):
            return request

        with self.sessions.locked(request.game_id) as session:
            if session is None:
                return error_response(ApiError.GAME_ID_DOES_NOT_EXIST)
            if not _secrets_match(session.game_secret, request.game_secret):
                return error_response(ApiError.INVALID_SECRET)
            SessionStore.touch(session)
            return action(request, session)

    ################################################
    #                  BASIC  API                  #
    ################################################

    @export
    def get_version(self) -> VersionResponse:
        """Returns the service version.

        Returns:
            VersionResponse: Service version.
        """
        return VersionResponse(status=StatusFunction.SUCCESS.name, version=self.config.version)

    @export
    def get_config(self) -> PublicConfigResponse:
        """Returns the public (secret-free) application configuration, flat, no envelope.

        Returns:
            PublicConfigResponse: Public configuration.
        """
        return PublicConfigResponse(self.config.model_dump(by_alias=True, exclude={"secret"}))

    @export
    def get_status_enum(self) -> StatusEnumResponse:
        """Returns the {name: name} mapping of every :class:`StatusFunction` value.

        Returns:
            StatusEnumResponse: The status enum, dumped as a name-to-name mapping.
        """
        return StatusEnumResponse({status.name: status.name for status in StatusFunction})

    @export
    def get_running_games(self) -> RunningGamesResponse:
        """Returns the list of currently running game sessions.

        Returns:
            RunningGamesResponse: Running sessions summary.
        """
        self.sessions.evict_inactive()

        games = [
            RunningGameInfo(game_id=game_id, has_secret=session.game_secret != "")
            for game_id, session in self.sessions.items()
        ]

        return RunningGamesResponse(status=StatusFunction.SUCCESS.name, games=games)

    @export
    def init_set_game(self, params: bytes | str | None = None) -> ApiResponse:
        """Creates a game session, or joins it if it exists and the secret matches.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: Outcome of the operation.
        """
        request = self._parse_game_request(BaseGameRequest, params)
        if isinstance(request, ApiResponse):
            return request

        def build_session() -> GameSession:
            """Builds the new session, protected by the request's secret.

            Returns:
                GameSession: The session.
            """
            return GameSession(
                game=game_actions.new_game(self.config),
                game_secret=request.game_secret,
                last_accessed=int(time.time()),
            )

        outcome, session = self.sessions.create_if_missing(request.game_id, build_session)
        if session is None:
            return error_response(ApiError.MAX_SESSIONS_REACHED)
        if outcome is CreateOutcome.EXISTING and not _secrets_match(
            session.game_secret, request.game_secret
        ):
            return error_response(ApiError.INVALID_SECRET)

        return ApiResponse(status=StatusFunction.SUCCESS.name)

    @export
    def delete_running_games(self, params: bytes | str | None = None) -> ApiResponse:
        """Wipes every running game session. Requires the admin secret.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: Outcome of the operation.
        """
        request = self._parse(DeleteRunningGamesRequest, params)
        if isinstance(request, ApiError):
            return error_response(request)
        if not request.secret:
            return error_response(ApiError.PARAMS_ERROR)
        if not _secrets_match(self.config.secret, request.secret):
            return error_response(ApiError.NOT_ALLOWED)

        self.sessions.clear()
        logger.info("%s: Lord Vader will be pleased", LogEvent.ORDER_66.value)

        return ApiResponse(status=StatusFunction.SUCCESS.name)

    ################################################
    #             PLAYER  AND  GAME  API           #
    ################################################

    @export
    def remove_player(self, params: bytes | str | None = None) -> ApiResponse:
        """Removes a player from a game session that isn't running.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The roster, or the error envelope.
        """
        return self._with_session(RemovePlayerRequest, params, game_actions.remove_player)

    @export
    def add_player(self, params: bytes | str | None = None) -> ApiResponse:
        """Adds a player to a game session that isn't running.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The roster, or the error envelope.
        """
        return self._with_session(AddPlayerRequest, params, game_actions.add_player)

    @export
    def get_players_infos(self, params: bytes | str | None = None) -> ApiResponse:
        """Returns the roster and state of a game session.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The roster, or the error envelope.
        """
        return self._with_session(BaseGameRequest, params, game_actions.players_infos)

    @export
    def submit_set(self, params: bytes | str | None = None) -> ApiResponse:
        """Submits a candidate set on behalf of a player, in a running game.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The verdict, or the error envelope.
        """
        return self._with_session(SubmitSetRequest, params, game_actions.submit_set)

    @export
    def apply_penalty(self, params: bytes | str | None = None) -> ApiResponse:
        """Applies a penalty to a player.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The game state, or the error envelope.
        """
        return self._with_session(ApplyPenaltyRequest, params, game_actions.apply_penalty)

    @export
    def change_game_state(self, params: bytes | str | None = None) -> ApiResponse:
        """Starts, resumes or pauses a game session.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The grid, or the error envelope.
        """
        return self._with_session(ChangeGameStateRequest, params, game_actions.change_game_state)

    @export
    def reset_game(self, params: bytes | str | None = None) -> ApiResponse:
        """Resets a game session, optionally keeping the current roster.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The new game state, or the error envelope.
        """
        return self._with_session(
            ResetGameRequest,
            params,
            lambda request, session: game_actions.reset_game(request, session, self.config),
        )

    @export
    def get_game(self, params: bytes | str | None = None) -> ApiResponse:
        """Returns the current grid and draw pile of a game session.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The grid, or the error envelope.
        """
        return self._with_session(BaseGameRequest, params, game_actions.grid)

    @export
    def get_game_state(self, params: bytes | str | None = None) -> ApiResponse:
        """Returns the current state of a game session.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The game state, or the error envelope.
        """
        return self._with_session(BaseGameRequest, params, game_actions.game_state)

    @export
    def get_hints(self, params: bytes | str | None = None) -> ApiResponse:
        """Returns every valid set currently on the grid of a game session.

        Args:
            params (bytes | str | None, optional): Raw JSON payload. Defaults to None.

        Returns:
            ApiResponse: The sets, or the error envelope.
        """
        return self._with_session(BaseGameRequest, params, game_actions.hints)
