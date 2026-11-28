#!/usr/bin/env python3
"""Marks the methods of the API object that :mod:`pyset.modules.web.app_factory` serves.

Kept free of Flask so the API object (:mod:`pyset.view_model_app`) doesn't import the web layer
that serves it.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import BaseModel

#: Attribute set on an exported function.
EXPORT_MARKER = "__pyset_api_export__"


def export[F: "Callable[..., BaseModel]"](func: F) -> F:
    """Marks a method as an API endpoint, served as ``<method name>/``.

    The method gets the raw request body if it takes a parameter besides ``self``, nothing
    otherwise. It must return a pydantic model, sent as JSON.

    Example:
        @export
        def send_greetings(self, params: bytes | str | None = None) -> ApiResponse:
            return ApiResponse(status="SUCCESS")

    Args:
        func (F): The method.

    Returns:
        F: `func` itself, marked.
    """
    setattr(func, EXPORT_MARKER, True)
    return func


def is_exported(member: object) -> bool:
    """Tells whether a member (function or bound method) was marked by :func:`export`.

    Args:
        member (object): The member.

    Returns:
        bool: True if marked.
    """
    return getattr(member, EXPORT_MARKER, False) is True
