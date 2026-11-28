# Changelog

All notable changes to this project are documented here. Versioning loosely
follows [Semantic Versioning](https://semver.org/); the project is still
`-alpha`, so breaking changes can happen between minor versions.

The current version lives in [pyproject.toml](pyproject.toml) and is read
from package metadata at runtime.

## Unreleased

- Light/dark theme toggle next to HELP: follows the OS/browser preference
  until toggled, then remembers the choice. README screenshots refreshed.
- The game rules are enforced strictly: a set is exactly 3 distinct cards on
  the board (1 or 2 cards, 4-card groups and repeated cards no longer
  score), penalties last exactly `PENALTY_TIMEOUT_SECONDS`, pausing and
  resuming no longer skew answer times, and a set can only be submitted
  while the game runs.
- API validation: player colours must be `#rrggbb`; game ids, game
  passwords and player names are stripped and bounded by the config limits,
  over-long values are rejected instead of truncated, blank names are
  rejected, and a submitted set must be exactly 3 integers.
- API hardening: request bodies are limited to 4 KiB, cross-origin calls are
  limited to local origins (see below), unknown `/api/` paths
  return a JSON 404 (`NOT_FOUND`) and unknown pages an HTTP 404, and secrets
  are no longer logged.
- `submit_set` refusals (game not running, unknown player, player under
  penalty) now come back as status `ERROR` instead of `SUCCESS`, so the
  frontend no longer penalises them. New error codes: `PLAYER_UNDER_PENALTY`
  (`submit_set`) and `NOT_FOUND` (unknown `/api/` paths); the old
  `GAME_ID_ALREADY_EXISTS` and `SET_NOT_FOUND` are gone.
- `apply_penalty` for an unknown player answers `PLAYER_NOT_FOUND` instead of an
  empty error code.
- A penalty applied while the game is paused, or before it starts, now lasts
  exactly `PENALTY_TIMEOUT_SECONDS` of play from the resume or start; the
  part of the pause before it no longer lengthens it.
- `PYSET_ADMIN_SECRET` now wins over `SECRET` when both are set (either still
  beats `config.json`'s `secret`).
- `logging_level` is case-insensitive again (`info` is accepted); unknown names
  are still refused at startup.
- The server resolves a relative frontend path against the working directory
  (it used to start, then answer 500 on every page), and refuses to start
  when the build lacks its `404.html`.
- Cross-origin calls are also allowed from `0.0.0.0` and `[::1]` origins, which
  the frontend treats as local too.
- The Docker image builds the frontend with Node 24 (`node:24-alpine`), the
  major the live instance uses, instead of `node:lts-alpine`. Render is not
  affected.
- Frontend: Node.js 24 (24.15 or later) or 26 is required (was 22 or 24).
  `flask/package-lock.json` is now committed, and the build guide, the Docker
  image and the release scripts install with `npm ci`. bootstrap-vue-next 1.x,
  Pinia 4 and their Nuxt modules replace bootstrap-vue-next 0.45 and Pinia 3;
  the unused `sass`, `sass-loader`, `@popperjs/core` and direct `vite`
  dependencies are gone (Nuxt brings its own Vite 8), and a build-time
  `minimatch` advisory is fixed.
- Creating sessions concurrently can no longer exceed `MAX_SESSIONS`.
- Faster search for the sets on the board (run whenever the board changes):
  about 5x faster on 12 cards, 30x on the full deck.
- The leftover hard-coded `0.1.0` backend version is gone: the version only
  comes from `pyproject.toml`.
- Tooling: basedpyright replaces mypy, pylint, radon and vulture join Ruff,
  the code is reformatted to double quotes and 100-character lines, and the
  CI lints the gunicorn configs correctly. The test suite grows from 60 to
  466 tests, including convention tests (docstrings, dead and duplicated
  code, complexity, module size).

## 0.3.0-alpha

- Room visibility & password protection.
- Full frontend/backend modernization: Nuxt 4, Pinia state management,
  Pydantic-based backend config, `pyproject.toml` packaging, pytest suite.
- Playwright e2e test suite.

## 0.2.0-alpha

- Multiple Game Sessions.

## 0.1.0-alpha

- First release.
