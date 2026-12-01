"""HTTP caching headers: hashed assets kept for good, pages revalidated, the API never cached."""

# pylint: disable=redefined-outer-name  # pytest injects fixtures by parameter name

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from pyset.modules.web.app_factory import (
    API_PATH_PREFIX,
    BUILD_MANIFEST_PATH_PREFIX,
    HASHED_ASSETS_PATH_PREFIX,
    NOT_FOUND_TEMPLATE,
)
from pyset.view_model_app import ViewModelApp
from tests.api_support import TEXT_PLAIN, api_url

if TYPE_CHECKING:
    from pathlib import Path

    from flask.testing import FlaskClient

#: A build asset as Nuxt names it: its content hash, so a deploy never changes it in place.
HASHED_ASSET = "B5cRIT6N.js"
#: A static file the build copies under its own, unhashed, name (like the favicon).
UNHASHED_FILE = "Set-game-cards.png"
#: A hashed-looking asset name the build doesn't hold.
MISSING_ASSET = "missing.js"
#: A path, relative to the site root or the API, that nothing serves.
UNKNOWN_PATH = "no/such/page"
#: Nuxt's build manifest: a fixed name under the assets directory, rewritten by every deploy.
BUILD_MANIFEST = "latest.json"
#: Expected header of the hashed assets: one year, never revalidated.
IMMUTABLE = "public, max-age=31536000, immutable"
#: Expected header of everything a deploy may change under the same name.
REVALIDATE = "no-cache"
#: Expected header of the API answers.
NO_STORE = "no-store"


def _write(path: "Path") -> None:
    """Creates a placeholder file, with its parent directories.

    Args:
        path: The file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_bytes(path.name.encode())


@pytest.fixture
def built_client(client: "FlaskClient", dist_path: "Path") -> "FlaskClient":
    """The test client, with a hashed asset, an unhashed file and the manifest in the build.

    Flask reads the static folder per request, so files added after the app was built are served.

    Args:
        client: The test client of the real app.
        dist_path: Its placeholder frontend build.

    Returns:
        FlaskClient: The same client.
    """
    _write(dist_path / HASHED_ASSETS_PATH_PREFIX.strip("/") / HASHED_ASSET)
    _write(dist_path / UNHASHED_FILE)
    _write(dist_path / BUILD_MANIFEST_PATH_PREFIX.strip("/") / BUILD_MANIFEST)
    return client


def test_a_hashed_asset_is_cached_for_good(built_client: "FlaskClient") -> None:
    """A content-hashed ``/_nuxt/`` file is immutable: returning players don't revalidate it."""
    resp = built_client.get(f"{HASHED_ASSETS_PATH_PREFIX}{HASHED_ASSET}")

    assert resp.status_code == HTTPStatus.OK
    assert resp.headers["Cache-Control"] == IMMUTABLE


def test_a_revalidated_hashed_asset_stays_immutable(built_client: "FlaskClient") -> None:
    """A 304 carries the same header as the 200 it confirms, or caches would downgrade it."""
    asset_path = f"{HASHED_ASSETS_PATH_PREFIX}{HASHED_ASSET}"
    etag = built_client.get(asset_path).headers["ETag"]

    resp = built_client.get(asset_path, headers={"If-None-Match": etag})

    assert resp.status_code == HTTPStatus.NOT_MODIFIED
    assert resp.headers["Cache-Control"] == IMMUTABLE


def test_a_missing_hashed_asset_is_not_cached(built_client: "FlaskClient") -> None:
    """A 404 under ``/_nuxt/`` must not pin the error page in caches for a year."""
    resp = built_client.get(f"{HASHED_ASSETS_PATH_PREFIX}{MISSING_ASSET}")

    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert resp.headers["Cache-Control"] == REVALIDATE


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/index.html",
        f"/{NOT_FOUND_TEMPLATE}",
        f"/{UNHASHED_FILE}",
        # Under the hashed assets' directory, yet rewritten in place by every deploy.
        f"{BUILD_MANIFEST_PATH_PREFIX}{BUILD_MANIFEST}",
    ],
)
def test_an_unhashed_file_is_revalidated(built_client: "FlaskClient", path: str) -> None:
    """Pages and unhashed files change under the same name on a deploy: always revalidated."""
    resp = built_client.get(path)

    assert resp.status_code == HTTPStatus.OK
    assert resp.headers["Cache-Control"] == REVALIDATE


def test_an_unknown_page_is_revalidated(built_client: "FlaskClient") -> None:
    """The 404 page answering an unknown path is not cached either: the path may exist later."""
    resp = built_client.get(f"/{UNKNOWN_PATH}")

    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert resp.headers["Cache-Control"] == REVALIDATE


@pytest.mark.parametrize(
    "path",
    [api_url(ViewModelApp.get_config), f"{API_PATH_PREFIX}{UNKNOWN_PATH}"],
    ids=["get", "404"],
)
def test_the_api_is_never_stored(built_client: "FlaskClient", path: str) -> None:
    """API answers are live game state: no cache, browser or proxy, may keep them."""
    resp = built_client.get(path)

    assert resp.headers["Cache-Control"] == NO_STORE


def test_a_posted_api_call_is_never_stored(built_client: "FlaskClient") -> None:
    """The frontend's POSTs (text/plain bodies) get the same no-store."""
    resp = built_client.post(api_url(ViewModelApp.get_version), data="{}", content_type=TEXT_PLAIN)

    assert resp.status_code == HTTPStatus.OK
    assert resp.headers["Cache-Control"] == NO_STORE
