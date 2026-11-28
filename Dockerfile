# Alternative to the native install, for those who want a container: this is NOT how the live
# instance runs. The live instance is on Render, without Docker, and starts gunicorn with
# gunicorn/render_app.py (the production config, see INSTALL.md's DEPLOYMENT section). This image
# instead runs Flask's built-in development server (see CMD below).
#
#   docker build -t pyset .
#   docker run -d -p 10000:10000 -e PYSET_ADMIN_SECRET="some-long-random-value" pyset

# Stage 1: build the frontend. flask/package.json asks for Node >=24.15 <27; the image is pinned
# to Node 24, the major the live instance builds with, rather than `lts`, which moves to each new
# LTS line whether or not that range covers it yet. (Render builds with its own Node, not with this
# file.) `npm ci` installs exactly what flask/package-lock.json records.
FROM node:24-alpine AS buildfront

COPY ./flask /flask

WORKDIR /flask

RUN npm ci
RUN npm run generate


# Stage 2: the Python server, with the built frontend only (no Node.js, no dev tools).
FROM python:3.12-bullseye
ENV PYTHONUNBUFFERED 1

# `npm run generate` writes the built site straight to flask/dist (see nuxt.config.ts's
# nitro.output.publicDir and pyset/server_app.py, which serves the app from flask/dist).
COPY --from=buildfront ./flask/dist /flask/dist/
COPY ./gunicorn /gunicorn/
COPY ./pyset /pyset/
COPY config.json ./
COPY README.md ./
COPY pyproject.toml ./

# Non-editable install: the app is started from / below, so `pyset` is imported from /pyset,
# next to /flask/dist, which is where it looks for the built frontend.
RUN python3 -m venv .venv
RUN .venv/bin/pip install --upgrade pip
RUN .venv/bin/pip install -U .

# Flask's development server, not gunicorn. The admin secret comes from the environment
# (`-e PYSET_ADMIN_SECRET=...`): no .env file is copied into the image. Logs go to the console and to
# /pySET-<pid>.log.
CMD [ ".venv/bin/python3", "-m", "pyset.server_app", "-c", "config.json" ]

EXPOSE 10000