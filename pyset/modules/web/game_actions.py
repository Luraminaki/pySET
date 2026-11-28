#!/usr/bin/env python3
"""What each session endpoint does to its game, once the request is parsed and authorized.

Every action takes the parsed request and the locked :class:`~pyset.session_store.GameSession`
(see ``ViewModelApp._with_session``) and returns the response to send.
"""

import logging
from typing import TYPE_CHECKING

from pyset.modules.game.game import Game, GameState
from pyset.modules.game.set import Grid
from pyset.modules.misc.helpers import StatusFunction
from pyset.modules.web.models import (
    PLAYER_NAME_MIN_CHARS,
    ApiError,
    ApiResponse,
    GameGridResponse,
    GameStateResponse,
    HintsResponse,
    PlayersInfosResponse,
    SubmitSetResponse,
)

if TYPE_CHECKING:
    from pyset.modules.misc.models import AppConfig
    from pyset.modules.web.models import (
        AddPlayerRequest,
        ApplyPenaltyRequest,
        BaseGameRequest,
        ChangeGameStateRequest,
        RemovePlayerRequest,
        ResetGameRequest,
        SubmitSetRequest,
    )
    from pyset.session_store import GameSession

logger = logging.getLogger(__name__)

#: Refusals ``Game.submit_set_from_player_name`` reports in ``SubmitSetResult.error`` that don't
#: answer NOT_ALLOWED: the set wasn't played, so the answer is an ERROR (the frontend penalises
#: only a SUCCESS with ``is_valid=False``). Its ``GAME_ENDED``/``GAME_NOT_RUNNING`` can't reach
#: here: :func:`submit_set` refuses a game that isn't RUNNING before asking it.
SUBMIT_REFUSALS: dict[str, ApiError] = {"PLAYER_IS_NONE": ApiError.PLAYER_NOT_FOUND}
#: Suffix of the game's ``PLAYER_<NAME>_STILL_UNDER_PENALTY`` refusal.
UNDER_PENALTY_SUFFIX = "_STILL_UNDER_PENALTY"
#: Prefix of the game's ``INVALID_SET_PENALTY_APPLIED_TO_<NAME>``: a set played, and wrong.
WRONG_SET_PREFIX = "INVALID_SET_PENALTY_APPLIED_TO_"


def error_response(error: ApiError) -> ApiResponse:
    """Builds the error envelope.

    Args:
        error (ApiError): What went wrong.

    Returns:
        ApiResponse: Status ERROR with `error`.
    """
    return ApiResponse(status=StatusFunction.ERROR.name, error=error)


def new_game(config: "AppConfig") -> Game:
    """Builds a fresh game with the configured penalty and player cap.

    Args:
        config (AppConfig): Application configuration.

    Returns:
        Game: The game.
    """
    game = Game(Grid())
    _ = game.set_penalty_time(config.penalty_timeout_seconds)
    _ = game.set_max_player(config.max_players)
    return game


def _submit_refusal(game_error: str) -> ApiError | None:
    """Tells a refused submission from a wrong set, given the game's error code.

    Args:
        game_error (str): ``SubmitSetResult.error`` of a failed submission.

    Returns:
        ApiError | None: The error to answer, or None if a wrong set was played. An unknown code
        is a refusal: answering SUCCESS would make the frontend penalise the player.
    """
    if game_error.startswith(WRONG_SET_PREFIX):
        return None
    if game_error.endswith(UNDER_PENALTY_SUFFIX):
        return ApiError.PLAYER_UNDER_PENALTY
    return SUBMIT_REFUSALS.get(game_error, ApiError.NOT_ALLOWED)


def _players_infos(game: Game, error: str = "") -> PlayersInfosResponse:
    """Builds the roster response.

    Args:
        game (Game): The game.
        error (str, optional): The game's error code, if the action failed. Defaults to ''.

    Returns:
        PlayersInfosResponse: SUCCESS without `error`, ERROR with it.
    """
    status = StatusFunction.ERROR if error else StatusFunction.SUCCESS
    return PlayersInfosResponse(
        status=status.name,
        players_stats=[player.get_stats() for player in game.get_players()],
        game_state=game.get_game_state(),
        error=error,
    )


def _grid_response(game: Game) -> GameGridResponse:
    """Builds the grid response, logging the layout at DEBUG level.

    Args:
        game (Game): The game.

    Returns:
        GameGridResponse: The grid, draw pile and state.
    """
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug("Grid Layout:\n%s", game.grid.grid_as_str())
    return GameGridResponse(
        status=StatusFunction.SUCCESS.name,
        grid=game.grid.arrange_cards_to_grid(),
        draw_pile=game.grid.get_number_cards_left_in_deck(),
        game_state=game.get_game_state(),
    )


def remove_player(request: "RemovePlayerRequest", session: "GameSession") -> ApiResponse:
    """Removes a player from a game that isn't running.

    Args:
        request (RemovePlayerRequest): The request.
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The roster, or the error envelope.
    """
    game = session.game
    if game.get_game_state() == GameState.RUNNING.name:
        return error_response(ApiError.NOT_ALLOWED)
    return _players_infos(game, game.remove_player(player_name=request.name).error)


def add_player(request: "AddPlayerRequest", session: "GameSession") -> ApiResponse:
    """Adds a player to a game that isn't running.

    Args:
        request (AddPlayerRequest): The request.
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The roster, or the error envelope.
    """
    game = session.game
    if game.get_game_state() == GameState.RUNNING.name:
        return error_response(ApiError.NOT_ALLOWED)
    if len(request.name) < PLAYER_NAME_MIN_CHARS:
        return error_response(ApiError.INVALID_PLAYER_NAME)
    result = game.add_player(player_name=request.name, player_color=request.color)
    return _players_infos(game, result.error)


def players_infos(_request: "BaseGameRequest", session: "GameSession") -> ApiResponse:
    """Returns the roster.

    Args:
        _request (BaseGameRequest): The request (nothing to read beyond the session).
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The roster.
    """
    return _players_infos(session.game)


def submit_set(request: "SubmitSetRequest", session: "GameSession") -> ApiResponse:
    """Submits a candidate set on behalf of a player, in a running game.

    A wrong set is a SUCCESS with ``is_valid=False`` (the game penalises the player); a refused
    submission (game not running, unknown player, player under penalty) is an ERROR.

    Args:
        request (SubmitSetRequest): The request.
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The verdict, or the error envelope.
    """
    game = session.game
    # Before the cards check: a paused board isn't the player's to look at.
    if game.get_game_state() != GameState.RUNNING.name:
        return error_response(ApiError.NOT_ALLOWED)

    cards_displayed = game.grid.get_displayed_cards()
    if not all(card in cards_displayed for card in request.cards_set):
        return error_response(ApiError.CARDS_NOT_FOUND)

    # A valid set refills the grid by itself: nothing to update here.
    result = game.submit_set_from_player_name(request.player_name, request.cards_set)
    refusal = None if result.status else _submit_refusal(result.error)
    if refusal is not None:
        return error_response(refusal)

    return SubmitSetResponse(
        status=StatusFunction.SUCCESS.name,
        is_valid=result.status,
        set=result.cards_set,
        player_name=request.player_name,
        game_state=game.get_game_state(),
        error=result.error,
    )


def apply_penalty(request: "ApplyPenaltyRequest", session: "GameSession") -> ApiResponse:
    """Applies a penalty to a player.

    Args:
        request (ApplyPenaltyRequest): The request.
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The game state; status ERROR with ``PLAYER_NOT_FOUND`` if the player is
        unknown (the only way the game refuses a penalty).
    """
    game = session.game
    result = game.apply_penalty_from_player_name(request.player_name)
    if result.status:
        return GameStateResponse(
            status=StatusFunction.SUCCESS.name, game_state=game.get_game_state()
        )
    return GameStateResponse(
        status=StatusFunction.ERROR.name,
        error=ApiError.PLAYER_NOT_FOUND,
        game_state=game.get_game_state(),
    )


def change_game_state(request: "ChangeGameStateRequest", session: "GameSession") -> ApiResponse:
    """Starts, resumes or pauses a game that has players and hasn't ended.

    Args:
        request (ChangeGameStateRequest): The request.
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The grid, or the error envelope.
    """
    game = session.game
    if not game.get_players():
        return error_response(ApiError.PLAYER_NOT_FOUND)
    if game.is_game_ended():
        return error_response(ApiError.NOT_ALLOWED)

    game.update_game(request.enable_pause)
    logger.info("Game is now: %s", game.get_game_state())
    return _grid_response(game)


def reset_game(
    request: "ResetGameRequest", session: "GameSession", config: "AppConfig"
) -> ApiResponse:
    """Replaces the session's game by a new one, keeping the roster on a soft reset.

    Args:
        request (ResetGameRequest): The request.
        session (GameSession): The locked session.
        config (AppConfig): Application configuration, for the new game.

    Returns:
        ApiResponse: The new game state.
    """
    old_game = session.game
    session.game = new_game(config)

    if not request.hard:
        for player in old_game.get_players():
            stats = player.get_stats()
            _ = session.game.add_player(
                player_name=stats.name,
                player_color=stats.color,
                is_ai=stats.is_ai,
                difficulty=stats.difficulty,
            )

    return GameStateResponse(
        status=StatusFunction.SUCCESS.name, game_state=session.game.get_game_state()
    )


def grid(_request: "BaseGameRequest", session: "GameSession") -> ApiResponse:
    """Returns the grid and draw pile.

    Args:
        _request (BaseGameRequest): The request (nothing to read beyond the session).
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The grid.
    """
    return _grid_response(session.game)


def game_state(_request: "BaseGameRequest", session: "GameSession") -> ApiResponse:
    """Returns the game state.

    Args:
        _request (BaseGameRequest): The request (nothing to read beyond the session).
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The game state.
    """
    return GameStateResponse(
        status=StatusFunction.SUCCESS.name, game_state=session.game.get_game_state()
    )


def hints(_request: "BaseGameRequest", session: "GameSession") -> ApiResponse:
    """Returns every valid set on the grid.

    Args:
        _request (BaseGameRequest): The request (nothing to read beyond the session).
        session (GameSession): The locked session.

    Returns:
        ApiResponse: The sets.
    """
    game = session.game
    return HintsResponse(
        status=StatusFunction.SUCCESS.name,
        sets=game.grid.get_unique_sets_on_grid(),
        game_state=game.get_game_state(),
    )
