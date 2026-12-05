# Changelog

All notable changes to this project are documented here. Versioning loosely
follows [Semantic Versioning](https://semver.org/); the project is still
`-alpha`, so breaking changes can happen between minor versions.

The current version lives in [pyproject.toml](pyproject.toml) and is read
from package metadata at runtime.

## 0.4.0-alpha

- Link previews: the page also carries its author and Open Graph tags
  (`og:title`, `og:type`, `og:description`) next to its description, so a
  shared link shows a preview on Discord and the like, as goSwitch and
  autoWordle do.
- Game rules, enforced strictly by the server:
  - A set is exactly 3 distinct cards on the board (1 or 2 cards, 4-card
    groups and repeated cards no longer score), and can only be submitted
    while the game runs.
  - A wrong set is penalised once, by the server: the frontend no longer
    adds a second penalty, so the score no longer shows two calls and two
    failed sets, and the penalty no longer restarts. Letting the submit time
    run out is still penalised.
  - A penalty lasts exactly `PENALTY_TIMEOUT_SECONDS` of play: pauses don't
    count, and one applied while the game is paused, or before it starts,
    runs from the resume or start. Pausing and resuming no longer skew
    answer times either.
- API:
  - `submit_set` refusals (game not running, unknown player, player under
    penalty) now come back as status `ERROR` instead of `SUCCESS`, with no
    penalty. New error codes: `PLAYER_UNDER_PENALTY` (`submit_set`) and
    `NOT_FOUND` (unknown `/api/` paths); the old `GAME_ID_ALREADY_EXISTS`
    and `SET_NOT_FOUND` are gone.
  - `apply_penalty` for an unknown player answers `PLAYER_NOT_FOUND` instead
    of an empty error code.
  - Validation: player colours must be `#rrggbb`; game ids, game passwords
    and player names are stripped and bounded by the config limits,
    over-long values are rejected instead of truncated, blank names are
    rejected, and a submitted set must be exactly 3 integers.
  - Hardening: request bodies are limited to 4 KiB, unknown `/api/` paths
    return a JSON 404 (`NOT_FOUND`) and unknown pages an HTTP 404, and
    secrets are no longer logged.
  - No more CORS: the API sends no CORS headers, since the frontend is
    always served from the server's own origin; `flask-cors` is no longer a
    dependency.
- Server:
  - Creating sessions concurrently can no longer exceed `MAX_SESSIONS`.
  - `PYSET_ADMIN_SECRET` now wins over `SECRET` when both are set (either
    still beats `config.json`'s `secret`).
  - `logging_level` is case-insensitive again (`info` is accepted); unknown
    names are still refused at startup.
  - The server resolves a relative frontend path against the working
    directory (it used to start, then answer 500 on every page), and refuses
    to start when the build lacks its `404.html`.
  - Faster search for the sets on the board (run whenever the board
    changes): about 5x faster on 12 cards, 30x on the full deck.
  - Caching: the build's hashed files (`/_nuxt/`) are cached by browsers for a
    year (`immutable`), so a returning player no longer re-checks each one;
    pages, other files and Nuxt's build manifest keep revalidating (`no-cache`,
    a deploy changes them under the same name), and API answers are never
    stored (`no-store`). Compression stays with the proxy (Render's edge
    already serves brotli).
  - The leftover hard-coded `0.1.0` backend version is gone: the version
    only comes from `pyproject.toml`.
- Frontend:
  - Playable on a phone: the board's cards were squeezed to a few pixels
    wide (6 px at 375 px); they are now about 106 px there, the players panel
    sits under the board below 992 px, and the game is centred on desktop.
  - The navbar's theme, HELP and RESET buttons are readable in the light
    theme (they were white on a near-white navbar), and no longer touch.
  - The penalty notice is a toast that fades by itself instead of a dialog
    to dismiss (without a countdown bar of its own: the penalty bar shows the
    penalty).
  - The Create / Join dialog no longer has a close button: closing it left
    a blank page until a reload.
  - `npm run generate` writes `index.html` once: Nuxt 4.7 prerendered it
    twice at the same time, and now and then the page ended with a stray
    copy of its tail, shown as text under the navbar. `npm run test:dist`
    checks the built pages (CI runs it after the build).
  - Error messages are plain words ("Wrong game password", "The server is
    full, try again later", "You are still under penalty"...) instead of
    "Request failed: <CODE>"; an unknown code is still shown as it is. An
    answer that isn't the server's JSON (e.g. the host's 502 page while the
    server restarts) and a call taking over 10 s are reported as such.
  - When the server can't send its config at startup, the app says so
    instead of running on built-in limits that no longer matched the
    server's.
  - A set sent before the submit time runs out is no longer penalised when
    the network is slow; Submit SET can't be pressed twice for one turn.
  - A failed penalty request no longer leaves the SET buttons stuck.
  - A game the server lost (restart, or idle past `SESSION_TTL_SECONDS`)
    sends the player back to Create / Join with a notice, instead of a dead
    end of error messages.
  - Every hint highlights its cards, a second hint in a row included.
  - A set refused because the game was paused elsewhere reloads the board.
  - Game ids, game passwords and player names are checked the way the
    server checks them: surrounding spaces don't count, a name that differs
    from a player's only by spaces is a duplicate, and the fields stop at
    the configured lengths (`SESSION_NAME_MAX_CHARS`,
    `PLAYER_NAME_MAX_CHARS`).
  - The version and game-count badges no longer show placeholder values
    (`0.1.0`, `/ 10`) while the server starts.
  - Accessibility: cards are buttons named by their features ("three solid
    red diamonds", ", hinted" when a hint shows them) that report their
    selection, form inputs have labels, the progress bars have labels and
    say the time left in words, the delete button names its player, and
    the color swatch is no longer an empty button.
  - Light/dark theme toggle next to HELP: follows the OS/browser preference
    until toggled, then remembers the choice. README screenshots refreshed.
  - The frontend calls its API on its own origin only: `npm run dev` now
    proxies `/api` to the backend on `:10000`, instead of the page guessing
    the backend's address from its host name.
  - Cards are drawn as SVG from their id (`components/CardFace.js`) instead
    of 81 PNG pictures: crisp at any size, and a full game no longer loads
    81 images (about 340 KB). Their look follows the old pictures closely;
    the card buttons keep their names, and the history's cards are now
    images named by their features too.
  - Lighter first visit: the 8 icons are inline SVG (`@mdi/js`) instead of
    the whole Material Design Icons font and stylesheet, so a first visit
    transfers about 730 KB instead of 1.45 MB (uncompressed, as the server
    sends it), in 14 requests instead of 15. `npm run test:dist` checks the
    build ships no font. `Set-game-cards.png` (help dialog) is losslessly
    recompressed (43 KB to 40 KB).
- Frontend dependencies and tooling:
  - Node.js 24 (24.15 or later) or 26 is required (was 22 or 24); tested on
    24.18 and 26.13.
  - `flask/package-lock.json` is now committed, and the build guide, the
    Docker image, the release scripts and the documented Render build
    command install with `npm ci`.
  - bootstrap-vue-next 1.x, Pinia 4 and their Nuxt modules replace
    bootstrap-vue-next 0.45 and Pinia 3; the unused `sass`, `sass-loader`,
    `@popperjs/core` and direct `vite` dependencies are gone (Nuxt brings
    its own Vite 8), and a build-time `minimatch` advisory is fixed.
  - ESLint (`npm run lint`, Nuxt's recommended rules), `node --test` unit
    tests (`npm run test:unit`) and a GitHub workflow (`frontend-ci.yml`)
    that lints, tests and builds the frontend on Node 24 and 26.
  - `@mdi/js` (icon paths, only the 8 used ones end up in the build)
    replaces `@mdi/font`.
  - `npm run preview` is gone: it can't reach the API (the dev proxy only
    runs in `npm run dev`); Flask or gunicorn serving `flask/dist` is the
    real preview.
  - `config.test.json` has an admin `secret`, used by the end-to-end tests.
- Deployment:
  - The documented Render build command chains its steps with `&&` (a
    failed step used to be hidden by the final `cd ..`):
    `pip install -U . && cd flask && npm ci && npm run generate && cd ..`.
  - The Docker image builds the frontend with Node 24 (`node:24-alpine`),
    the major the live instance uses, instead of `node:lts-alpine`. Render
    is not affected.
  - `.dockerignore` also leaves out `flask/node_modules`, `flask/.nuxt` and
    `flask/dist`.
- Tooling: basedpyright replaces mypy, pylint, radon and vulture join Ruff,
  the code is reformatted to double quotes and 100-character lines, and the
  CI lints the gunicorn configs correctly. The Python test suite grows from
  60 to 464 tests, including convention tests (docstrings, dead and
  duplicated code, complexity, module size); the Playwright end-to-end suite
  from 6 to 29 tests, and the frontend gains 4 unit tests.

## 0.3.0-alpha

- Room visibility & password protection.
- Full frontend/backend modernization: Nuxt 4, Pinia state management,
  Pydantic-based backend config, `pyproject.toml` packaging, pytest suite.
- Playwright e2e test suite.

## 0.2.0-alpha

- Multiple Game Sessions.

## 0.1.0-alpha

- First release.
