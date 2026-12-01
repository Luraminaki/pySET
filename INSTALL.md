# INSTALL

This guide covers building the frontend, installing the backend, and running the project, either
natively or via Docker/Rancher.

## TABLE OF CONTENT

<!-- TOC -->

- [INSTALL](#install)
  - [TABLE OF CONTENT](#table-of-content)
  - [PREREQUISITES](#prerequisites)
    - [Node.js](#nodejs)
    - [Python 3](#python-3)
  - [BUILD GUIDE (WebUI - Front)](#build-guide-webui---front)
    - [Frontend development](#frontend-development)
  - [INSTALL AND START GUIDE (Server - Back)](#install-and-start-guide-server---back)
    - [Development tools](#development-tools)
    - [Configuration](#configuration)
    - [Running the server](#running-the-server)
    - [Log files](#log-files)
  - [API](#api)
  - [TESTING (WebUI - Front)](#testing-webui---front)
  - [DEPLOYMENT (Render)](#deployment-render)
  - [DOCKER](#docker)

<!-- /TOC -->

## PREREQUISITES

### Node.js

The frontend needs **Node.js 24 or 26** (`flask/package.json` asks for `>=24.15.0 <27.0.0`: 24.15 is
the oldest Node 24 that Nuxt 4.7 supports; it is tested on Node 24.18, which the live instance
builds with, and 26.13). Check what you have with `node --version`: the plain "latest" packages
may already be a newer major version than that.

- **Debian / Ubuntu**

```sh
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt-get install -y nodejs
```

- **Arch Linux** (`nodejs` itself follows the latest release, which can be past Node 26;
  `nodejs-lts-krypton` is Node 24)

```sh
sudo pacman -Syu nodejs-lts-krypton npm
```

- **Windows**

```powershell
winget install OpenJS.NodeJS.LTS
```

If that installs a version outside the range above, download a Node 24 installer from
[nodejs.org](https://nodejs.org/en/download) instead.

### Python 3

This project targets **Python 3.12+** (the live instance runs Python 3.12.10).

- **Debian / Ubuntu**

```sh
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip
python3 --version   # must print 3.12 or later
```

Not every release ships 3.12 or later (Debian 12, for one, ships 3.11): if `python3 --version`
prints an older version, install a newer Python before going further.

- **Arch Linux**

```sh
sudo pacman -Syu python python-pip
```

- **Windows**

```powershell
winget install Python.Python.3.12
```

Alternatively, download the installer from [python.org](https://www.python.org/downloads/).

## BUILD GUIDE (WebUI - Front)

If you have [Docker](https://www.docker.com/) or [Rancher](https://www.rancher.com/) installed, you
can skip to [this section](#docker). If you only want to run the project on your own machine without
rebuilding the frontend, skip to [this section](#install-and-start-guide-server---back).

- Clone, or download + extract [this project](https://github.com/Luraminaki/pySET/archive/refs/heads/main.zip)
- Install Node.js as described [above](#nodejs)

Once done, open a new terminal in the directory `pySET` and type the following commands to build the
WebUI. `npm ci` installs the exact dependency versions recorded in `flask/package-lock.json` (use
`npm install <package>` only to add or upgrade one, which updates that file). `npm run generate`
writes the built site to `flask/dist`, which the server refuses to start without (it checks the
directory and its `404.html`).

```sh
cd flask
npm ci
npm run generate
cd ..
```

npm 11 and later may warn that esbuild's install script is not allowed (npm 12 skips it): the build
doesn't need it, since esbuild runs from its platform package (`@esbuild/<os>-<arch>`).

### Frontend development

The frontend always calls its API on its own origin (`/api/...`). The built site gets it from the
server that serves it; in development, `npm run dev` serves the app on `http://localhost:3000` and
its dev server forwards `/api` to the backend on `http://localhost:10000` (`nitro.devProxy` in
`flask/nuxt.config.ts`). So start the backend first (see [Running the server](#running-the-server)),
then, from `flask/`:

```sh
npm run dev
```

Before committing frontend changes, from `flask/`:

```sh
npm run lint        # ESLint, Nuxt's recommended rules (npm run lint:fix fixes what it can)
npm run test:unit   # node --test unit tests of the plain modules and the card drawing (tests/unit/)
```

The GitHub workflow `.github/workflows/frontend-ci.yml` runs `npm ci`, the lint, the unit tests,
`npm run generate` and `npm run test:dist` (a check of the built pages) on Node 24 and 26 for
every change under `flask/`; it doesn't run the end-to-end tests (see
[Testing](#testing-webui---front)), which need browsers and the backend.

## INSTALL AND START GUIDE (Server - Back)

In this section, it is assumed that you either followed the building instructions above, or
downloaded and extracted [the latest release](https://github.com/Luraminaki/pySET/releases).

- Install Python 3 as described [above](#python-3)

Once done, open a new terminal in the directory `pySET` and type the following command to create the
Python virtual environment.

- **Windows**

```powershell
python -m venv .venv
```

- **Unix** or **MacOS**

```sh
python3 -m venv .venv
```

In the same terminal, activate the `.venv` previously created as follow, or as shown in
[HowTo](https://docs.python.org/3/tutorial/venv.html#creating-virtual-environments), and install the
project (this reads `pyproject.toml`, no `requirements.txt` involved anymore).

- **Windows**

```powershell
.venv\Scripts\activate
pip install -U .
```

- **Unix** or **MacOS**

```sh
source .venv/bin/activate
pip install -U .
```

### Development tools

If you intend to work on the Python code itself, install it in editable mode with the linting/type-checking
tools instead:

```sh
pip install -U -e ".[dev]"
```

This pulls in [Ruff](https://docs.astral.sh/ruff/) (linter + formatter + import sorting),
[basedpyright](https://docs.basedpyright.com/) (static type checking),
[pylint](https://pylint.readthedocs.io/), [radon](https://radon.readthedocs.io/) (complexity),
[vulture](https://github.com/jendrikseipp/vulture) (dead code) and
[pytest](https://docs.pytest.org/) (test suite, in `tests/`), which can then be run from the repo
root:

```sh
ruff check .
ruff format --check .   # drop --check to reformat
basedpyright
pylint pyset tests gunicorn/*.py   # gunicorn/ holds config files, not a package
radon cc -s -n C pyset gunicorn   # prints any function above grade B
vulture --min-confidence 80 --ignore-names cls pyset gunicorn   # below 80%: framework-used names
pytest
```

Besides the game and API tests, `pytest` runs convention tests (`tests/test_conventions.py`,
`test_unused.py`, `test_duplication.py`, `test_complexity.py`): complete Google-style docstrings, no
dead or duplicated code, radon grade B at most, modules of 500 lines at most. Their deliberate
exceptions are listed, each with its reason, in `tests/quality_allowances.py`.

The `Python CI` GitHub Actions workflow (`.github/workflows/python-ci.yml`) runs the same checks
on every push/PR, except radon, which only prints (it never fails a run).

### Configuration

The server reads its settings from the JSON file it is given (`config.json` at the repo root, see
[Running the server](#running-the-server)). Every key is optional: a missing key falls back to the
default built into the code (`pyset/modules/misc/models.py`), which is not always the value
`config.json` ships with.

| Key                       | Code default | `config.json` | What it does                                                         |
|---------------------------|--------------|---------------|----------------------------------------------------------------------|
| `service_id`              | `pySET`      | `pySET`       | Name of the log file (see [Log files](#log-files))                   |
| `logging_level`           | `INFO`       | `INFO`        | `CRITICAL`, `ERROR`, `WARNING`, `INFO`, `DEBUG` or `NOTSET`, case-insensitive (`info` works) |
| `MAX_SESSIONS`            | `10`         | `5`           | Most game sessions at once                                           |
| `SESSION_NAME_MAX_CHARS`  | `36`         | `36`          | Longest game id or game password                                     |
| `SESSION_TTL_SECONDS`     | `1800`       | `1800`        | Idle time after which a session may be evicted, once `MAX_SESSIONS` is reached |
| `MAX_PLAYERS`             | `4`          | `6`           | Most players in one game                                             |
| `PLAYER_NAME_MAX_CHARS`   | `12`         | `12`          | Longest player name                                                  |
| `SUBMIT_TIMEOUT_SECONDS`  | `10`         | `10`          | Time the frontend gives a player to pick a set                       |
| `PENALTY_TIMEOUT_SECONDS` | `20`         | `10`          | How long a wrong set blocks a player, in seconds of play: pauses and the time before the start don't count |
| `ai`                      | same values  | see the file  | Thinking time (ms) of AI players, per difficulty (the API can't add one yet) |
| `secret`                  | empty        | empty         | Admin secret of `delete_running_games`; empty disables that endpoint |

The version the API reports is not a config key: it comes from `pyproject.toml`, through the installed
package's metadata.

**Environment overrides.** Every key above can be overridden by an environment variable of the same
name, in any case (`MAX_SESSIONS=3`, `LOGGING_LEVEL=DEBUG`; `ai` takes a JSON object), and so can
the reported version (`VERSION`). `secret` is read from `PYSET_ADMIN_SECRET` (or `SECRET`;
`PYSET_ADMIN_SECRET` wins when both are set). The
order is: real environment variables, then a `.env` file, then the JSON file, then the code
defaults. So check your environment for stray variables such as `MAX_SESSIONS` if a setting doesn't
take.

**Admin secret.** The admin endpoint that wipes every running game session (`delete_running_games`)
is protected by a secret. `config.json` ships with an empty `secret` (which disables the endpoint
entirely), so if you want to use it, set `PYSET_ADMIN_SECRET` instead of editing `config.json` - it
takes precedence and keeps the real value out of a file that gets committed. Either a real
environment variable or a `.env` file works (see `.env.example`).

The `.env` file is read from the server's **working directory**, which is not always the repo root:
`python -m pyset.server_app` keeps the directory you start it from, while both gunicorn configs
change into `flask/` (`chdir = "./flask/"`) before the app is created, so under gunicorn the file
must be `flask/.env`. `.env` is gitignored wherever it sits.

- **`.env` file** (works the same on every OS)

```sh
cp .env.example .env          # for python -m pyset.server_app
cp .env.example flask/.env    # for gunicorn
# then edit the copy and set PYSET_ADMIN_SECRET=some-long-random-value
```

- **Windows** (environment variable instead)

```powershell
$env:PYSET_ADMIN_SECRET = "some-long-random-value"
```

- **Unix** or **MacOS** (environment variable instead)

```sh
export PYSET_ADMIN_SECRET="some-long-random-value"
```

### Running the server

Start the server **from the repo root** (the `pySET` directory), with the `.venv` activated. All
three commands below rely on it: they find `config.json`, the gunicorn configs and `flask/dist`
through paths relative to it, and, after a plain (non-editable) `pip install -U .`, it is what makes
Python import `pyset` from the source tree next to `flask/dist`.

| Command                                     | Server                                                     | Use                                            |
|---------------------------------------------|------------------------------------------------------------|------------------------------------------------|
| `gunicorn -c gunicorn/render_app.py`        | gunicorn                                                   | Production: what the live instance runs        |
| `gunicorn -c gunicorn/dev_app.py`           | gunicorn, auto-reload on code changes, gunicorn's own logs at `debug` | Local development                   |
| `python -m pyset.server_app -c config.json` | Flask's built-in development server                        | Quick local run, Windows, and the Docker image |

The app's own log level is `logging_level` (see [Configuration](#configuration)) whichever you pick.

```sh
gunicorn -c gunicorn/dev_app.py
```

or

```sh
python -m pyset.server_app -c config.json
```

gunicorn only runs on Unix-like systems: on **Windows**, use the `python -m` command. Both gunicorn
configs run a single worker with a single thread on purpose: game sessions live in the worker's
memory, so a second worker would hold a separate set of games.

You can now open your favorite web browser and [start-the-game](http://localhost:10000)

### Log files

Besides the console, the server writes its log to `<service_id>-<pid>.log` (`pySET-<pid>.log` with
the shipped `config.json`) in its working directory: the repo root under `python -m pyset.server_app`,
`flask/` under gunicorn. Each file rotates at 5 MiB, keeping 5 older copies (`.log.1`, `.log.2`,
...). Secrets (game passwords, the admin secret) are kept out of the logs; request contents are only
logged at `DEBUG` level.

## API

The frontend talks to the server through `/api/app/<endpoint>/`. Every endpoint accepts `GET`,
`POST`, `PUT` and `DELETE`, and reads the request body as JSON whatever its `Content-Type` (an empty
body counts as `{}`). Unless noted, the answer is a JSON object with `status` (`SUCCESS` or `ERROR`)
and `error` (an error code, empty on success), sent with HTTP 200.

Session endpoints (marked *session*) take `gameID` and `gameSecret` (the game's password, empty
for an open game) and can always answer `PARAMS_ERROR`, `INVALID_GAME_ID` (empty id),
`GAME_ID_DOES_NOT_EXIST` and `INVALID_SECRET`, on top of the codes listed for them.

| Endpoint               | Body                             | Answer                                  | Error codes                                                                 |
|------------------------|----------------------------------|-----------------------------------------|-----------------------------------------------------------------------------|
| `get_version`          | -                                | `version`                               | -                                                                           |
| `get_config`           | -                                | The config without `secret`, flat (no `status`) | -                                                                   |
| `get_status_enum`      | -                                | `{name: name}` of every status, flat    | -                                                                           |
| `get_running_games`    | -                                | `games`: `game_id`, `has_secret`        | -                                                                           |
| `init_set_game`        | `gameID`, `gameSecret`           | Creates the game, or joins it           | `PARAMS_ERROR`, `INVALID_GAME_ID`, `MAX_SESSIONS_REACHED`, `INVALID_SECRET` |
| `delete_running_games` | `secret`                         | Wipes every session                     | `PARAMS_ERROR` (no secret), `NOT_ALLOWED` (wrong secret, or none configured) |
| `add_player`           | *session*, `name`, `color`       | `players_stats`, `game_state`           | `NOT_ALLOWED` (game running), `INVALID_PLAYER_NAME` (under 3 characters)    |
| `remove_player`        | *session*, `name`                | `players_stats`, `game_state`           | `NOT_ALLOWED` (game running)                                                |
| `get_players_infos`    | *session*                        | `players_stats`, `game_state`           | -                                                                           |
| `submit_set`           | *session*, `playerName`, `set`   | `is_valid`, `set`, `player_name`, `game_state` | `NOT_ALLOWED` (game not running), `CARDS_NOT_FOUND`, `PLAYER_NOT_FOUND`, `PLAYER_UNDER_PENALTY` |
| `apply_penalty`        | *session*, `playerName`          | `game_state`                            | `PLAYER_NOT_FOUND`                                                           |
| `change_game_state`    | *session*, `enablePause`         | `grid`, `draw_pile`, `game_state`       | `PLAYER_NOT_FOUND` (no players), `NOT_ALLOWED` (game over)                  |
| `reset_game`           | *session*, `hard`                | `game_state`                            | -                                                                           |
| `get_game`             | *session*                        | `grid`, `draw_pile`, `game_state`       | -                                                                           |
| `get_game_state`       | *session*                        | `game_state`                            | -                                                                           |
| `get_hints`            | *session*                        | `sets`, `game_state`                    | -                                                                           |

- `add_player` and `remove_player` answer `ERROR` with the roster and the game's own code when the
  game refuses (`MAX_PLAYER_REACHED`, `PLAYER_NAME_ALREADY_EXISTS`, `NO_PLAYER`,
  `PLAYER_DOES_NOT_EXIST`).
- A wrong set is a `SUCCESS` with `is_valid: false`: the player gets the penalty, and `error` reads
  `INVALID_SET_PENALTY_APPLIED_TO_<NAME>`; the client must not call `apply_penalty` on top of it
  (the frontend only calls it when a player lets the submit time run out). A submission the game
  refuses without playing it is an `ERROR`, with no penalty.
- `enablePause` defaults to `false` (start or resume); `hard` defaults to `true` (`false` keeps the
  players).
- Any endpoint answers `INTERNAL_ERROR` if handling the request fails unexpectedly.

**Validation.** Requests that break these rules get `PARAMS_ERROR`. Over-long values are rejected,
never truncated.

- `gameID` and `gameSecret`: leading/trailing spaces stripped, at most `SESSION_NAME_MAX_CHARS`.
- Player names (`name`, `playerName`): stripped, not blank, at most `PLAYER_NAME_MAX_CHARS`.
- `color`: `#rrggbb` (defaults to `#000000`).
- `set`: exactly 3 integers (no booleans, floats or strings). Cards not all on the board get
  `CARDS_NOT_FOUND`; cards on the board make a set only if they are 3 distinct cards that follow
  the rules.
- The request body is at most **4 KiB**; a bigger one gets HTTP 413 with `PARAMS_ERROR`.

**Other paths.** Any other path under `/api/` gets HTTP 404 with `NOT_FOUND` in the same JSON
shape; any unknown page gets the frontend's 404 page with an HTTP 404. The API sends no CORS
headers, so no other origin can read it from a browser. The frontend needs none: the built site is
served from the server's own origin, and the Nuxt dev server proxies `/api` to the backend (see [Frontend development](#frontend-development)).

**Caching.** Every API answer is sent with `Cache-Control: no-store` (live game state). The
frontend's content-hashed build assets under `/_nuxt/` get `public, max-age=31536000, immutable`,
so returning players load them from their cache without asking; everything else (the pages, the
404 answers, `favicon.ico`, the images, Nuxt's `/_nuxt/builds/` manifests) gets `no-cache`,
because a deploy changes those under the same name. The server doesn't compress its answers:
that is the reverse proxy's job (see [DEPLOYMENT](#deployment-render)).

## TESTING (WebUI - Front)

The frontend has a [Playwright](https://playwright.dev/) end-to-end test suite under
`flask/tests/e2e/`, covering the full gameplay loop (create/join with and without a password,
add/remove players, start, hint, submit a set, penalties and the submit deadline, score history,
soft/hard reset, input limits, a game lost by the backend). It needs the Python backend set up (see
[above](#install-and-start-guide-server---back)): Playwright starts both the Nuxt dev server (whose
`/api` proxy reaches that backend) and the backend itself for the run, against `config.test.json`
at the repo root (same shape as `config.json`, just with a much higher `MAX_SESSIONS` so a full
test run never hits the session cap, and an admin `secret` the tests use to wipe the sessions).

- Stop any backend already running on port 10000 first: Playwright refuses to reuse it, since it
  would run with the wrong config. A running `npm run dev` is reused.
- Don't export `PYSET_ADMIN_SECRET` or `SECRET` in the shell you run the tests from: either would
  override that secret.

One-time browser download, from the repo root:

```sh
cd flask
npx playwright install chromium
```

Then, from `flask/`:

```sh
npm run test:e2e
```

Use `npm run test:e2e:ui` for Playwright's interactive UI mode while writing or debugging tests, and
`npm run test:e2e:report` to reopen the HTML report from the last run.

## DEPLOYMENT (Render)

The [live instance](https://pyset.onrender.com/) runs on [Render](https://render.com/) as a
plain Python web service (not Docker), Python 3.12, with the Node version set by the service's
`NODE_VERSION` environment variable (24 or 26, see [Node.js](#nodejs)):

| Setting       | Value                                                                   |
|---------------|-------------------------------------------------------------------------|
| Build command | `pip install -U . && cd flask && npm ci && npm run generate && cd ..`  |
| Start command | `gunicorn -c gunicorn/render_app.py`                                    |

The steps are chained with `&&` so a failed install or build fails the deploy (Render then keeps
the previous version live); with `;` the command's status would be the last `cd ..`'s, and a
broken build would be deployed. `npm ci` installs exactly `flask/package-lock.json`'s versions.

`gunicorn/render_app.py` is the production config. Set the admin secret, if you want one, as a
`PYSET_ADMIN_SECRET` environment variable of the service (a `.env` file would have to sit in
`flask/`, see [Configuration](#configuration)).

**On another host.** Nothing above is Render-specific: any platform that runs a build command
then a start command from the repo root works the same way. It needs Python 3.12+ and Node.js 24
or 26 at build time (Node isn't needed at runtime: the frontend is built to `flask/dist` and
served by the backend), the same build and start commands, and incoming traffic on port 10000:
`render_app.py` binds `0.0.0.0:10000` (Render's default port), so change `bind` there if the
host imposes another. Keep one worker (games live in that process's memory); the host's own
environment variables play the role of `.env`. Render's Cloudflare edge compresses every answer
(brotli); on a host without a compressing proxy in front, turn compression on at the reverse
proxy (nginx, Caddy...): the backend sends everything uncompressed.

## DOCKER

I wrote a `Dockerfile` as a training exercise and for those that want something that "just works".
(Though, you have to know how [Docker](https://www.docker.com/) or [Rancher](https://www.rancher.com/)
works beforehand...)

It is an alternative to the native install, not what the live instance runs: the image builds the
frontend with Node 24 (`node:24-alpine`), then starts `python -m pyset.server_app -c config.json`,
i.e. Flask's built-in development server, not gunicorn.

```sh
cd pySET
docker build -t pyset .
docker run -d -p 10000:10000 -e PYSET_ADMIN_SECRET="some-long-random-value" pyset
```
