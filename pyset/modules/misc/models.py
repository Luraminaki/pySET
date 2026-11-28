#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import importlib.metadata
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, Self, override

from pydantic import BaseModel, BeforeValidator, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

if TYPE_CHECKING:
    from pydantic_settings import PydanticBaseSettingsSource


def _upper_case(value: object) -> object:
    """Upper-cases a string, so a level name is accepted in any case (``info`` is ``INFO``).

    Args:
        value (object): The raw value.

    Returns:
        object: The upper-cased string, anything else unchanged (for the Literal to refuse).
    """
    return value.upper() if isinstance(value, str) else value


#: Level names ``logging.Logger.setLevel`` accepts, in any case (stored upper-case).
LoggingLevel = Annotated[
    Literal["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"], BeforeValidator(_upper_case)
]


class AIDifficultyConfig(BaseModel):
    """Min/max thinking time (milliseconds) an AI player waits before answering, per difficulty."""

    easy: tuple[int, int] = (10000, 15000)
    normal: tuple[int, int] = (7000, 10000)
    hard: tuple[int, int] = (3000, 5000)


class AppConfig(BaseSettings):
    """Application configuration, loaded primarily from ``config.json``.

    Every field can be overridden by an environment variable named after its ``config.json`` key
    (case-insensitive, e.g. ``MAX_SESSIONS``; ``ai`` as JSON), or by the same line in a ``.env``
    file in the working directory (``flask/`` under gunicorn, whose configs chdir there). Both take
    precedence over ``config.json`` (see :meth:`settings_customise_sources`). ``secret`` is read
    from ``PYSET_ADMIN_SECRET`` (or ``SECRET``, which it beats when both are set), so the real
    value never has to sit in plaintext in a file that gets committed. ``logging_level`` is
    case-insensitive.

    Field aliases mirror the exact SCREAMING_SNAKE_CASE keys used in ``config.json`` (and consumed
    verbatim by the Vue frontend via the ``get_config`` endpoint), while the Python-facing attribute
    names stay ``snake_case``.
    """

    # pylint: disable-next=fixme  # deliberate, tracked: the work isn't done yet
    # TODO: every field, not only `secret`, can be overridden by an environment variable of the
    # same name (e.g. a stray MAX_SESSIONS); restrict the overrides to PYSET_ADMIN_SECRET.
    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        populate_by_name=True, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    service_id: str = "pySET"
    # Single source of truth is pyproject.toml's [project] version -- config.json should not
    # (and no longer does) carry its own copy that can drift out of sync on a version bump.
    version: str = Field(default_factory=lambda: importlib.metadata.version("pyset"))
    logging_level: LoggingLevel = "INFO"
    max_sessions: int = Field(default=10, alias="MAX_SESSIONS")
    session_name_max_chars: int = Field(default=36, alias="SESSION_NAME_MAX_CHARS")
    session_ttl_seconds: int = Field(default=1800, alias="SESSION_TTL_SECONDS")
    max_players: int = Field(default=4, alias="MAX_PLAYERS")
    player_name_max_chars: int = Field(default=12, alias="PLAYER_NAME_MAX_CHARS")
    submit_timeout_seconds: int = Field(default=10, alias="SUBMIT_TIMEOUT_SECONDS")
    penalty_timeout_seconds: int = Field(default=20, alias="PENALTY_TIMEOUT_SECONDS")
    ai: AIDifficultyConfig = Field(default_factory=AIDifficultyConfig)
    secret: str = Field(default="", repr=False)
    # Not an AliasChoices of `secret`: pydantic-settings then keys config.json's value by the
    # first choice and the environment's by the one found, and the merge picks the first choice,
    # so `SECRET` would lose to config.json. A field of its own keeps every source's precedence.
    admin_secret: str | None = Field(
        default=None, alias="PYSET_ADMIN_SECRET", exclude=True, repr=False
    )

    @model_validator(mode="after")
    def _documented_secret_wins(self) -> Self:
        """Makes ``PYSET_ADMIN_SECRET``, when set, the admin secret, over ``secret``/``SECRET``.

        Returns:
            Self: This configuration.
        """
        if self.admin_secret is not None:
            self.secret = self.admin_secret
        return self

    @classmethod
    @override
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: "PydanticBaseSettingsSource",
        env_settings: "PydanticBaseSettingsSource",
        dotenv_settings: "PydanticBaseSettingsSource",
        file_secret_settings: "PydanticBaseSettingsSource",
    ) -> tuple["PydanticBaseSettingsSource", ...]:
        """Lets the environment / ``.env`` file override values loaded from ``config.json``.

        Pydantic-settings' default precedence favors constructor arguments (i.e. ``config.json``)
        over the environment, which is the opposite of what we want here.

        Args:
            settings_cls (type[BaseSettings]): The settings class (unused).
            init_settings (PydanticBaseSettingsSource): Constructor arguments (``config.json``).
            env_settings (PydanticBaseSettingsSource): Environment variables.
            dotenv_settings (PydanticBaseSettingsSource): The ``.env`` file.
            file_secret_settings (PydanticBaseSettingsSource): Secret files.

        Returns:
            tuple[PydanticBaseSettingsSource, ...]: Sources in priority order, highest first.
        """
        del settings_cls  # part of the overridden signature, not needed to reorder the sources
        return env_settings, dotenv_settings, init_settings, file_secret_settings
