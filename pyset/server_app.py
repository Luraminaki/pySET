#!/usr/bin/env python3
"""Created on Wed Jan 25 11:17:51 2023.

@author: Luraminaki
@rules: https://en.wikipedia.org/wiki/Set_(card_game)#Games
"""

import argparse
import logging
from pathlib import Path

from flask import Flask
from werkzeug.exceptions import HTTPException

from pyset.modules.misc.logging_utils import configure_launcher_logging
from pyset.modules.misc.models import AppConfig
from pyset.modules.web.app_factory import (
    NOT_FOUND_TEMPLATE,
    TemplateView,
    handle_http_error,
    register_api,
    set_cache_headers,
)
from pyset.view_model_app import ViewModelApp

logger = logging.getLogger()

#: Largest request body accepted, in bytes. The biggest real request (add_player with ids,
#: secret and name at their limits) is a few hundred bytes.
MAX_CONTENT_LENGTH = 4 * 1024


def create_app(
    config: str = "config.json",
    scheme: str = "https://",
    subdomain: str = "localhost",
    dist_path: str | None = None,
) -> Flask:
    """Builds and configures the Flask application.

    See :class:`pyset.modules.misc.models.AppConfig` for how the environment / a ``.env`` file
    override ``config.json`` (the admin secret included). The log file is created in the working
    directory (see :func:`pyset.modules.misc.logging_utils.configure_launcher_logging`).

    Args:
        config (str, optional): Path to the JSON configuration file. Defaults to 'config.json'.
        scheme (str, optional): Unused; accepted because the gunicorn configs' ``wsgi_app`` passes
            it. Defaults to 'https://'.
        subdomain (str, optional): Unused, like `scheme`. Defaults to 'localhost'.
        dist_path (str, optional): Path to the built frontend, absolute or relative to the
            working directory. Defaults to ``flask/dist`` next to the directory the ``pyset``
            package was imported from (the repo root when started from there) -- override in
            tests that don't need the actual frontend build.

    Returns:
        Flask: The configured Flask application.

    Raises:
        FileNotFoundError: If `config`, the built frontend directory or its ``404.html`` doesn't
            exist.
        pydantic.ValidationError: If `config` holds an invalid value.
    """
    del scheme, subdomain  # see Args: kept so the deployed wsgi_app call stays valid

    conf = AppConfig.model_validate_json(Path(config).expanduser().read_text(encoding="utf-8"))

    configure_launcher_logging(logger, log_file_stem=conf.service_id)
    logger.setLevel(conf.logging_level)

    # Resolved: Flask reads a relative folder against the package, not the working directory.
    resolved_dist_path = (
        Path(dist_path).expanduser().resolve()
        if dist_path
        else Path(__file__).absolute().parent.parent / "flask" / "dist"
    )
    if not resolved_dist_path.is_dir():
        missing = resolved_dist_path.as_posix()
        raise FileNotFoundError(f"WebApp generation failed or was not initiated: {missing} missing")
    not_found_page = resolved_dist_path / NOT_FOUND_TEMPLATE
    if not not_found_page.is_file():
        missing = not_found_page.as_posix()
        raise FileNotFoundError(f"WebApp build incomplete: {missing} missing")

    app = Flask(
        __name__,
        static_folder=resolved_dist_path.as_posix(),
        template_folder=resolved_dist_path.as_posix(),
        static_url_path="/",
    )
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    app.register_error_handler(HTTPException, handle_http_error)
    _ = app.after_request(set_cache_headers)

    # No CORS: the frontend is always same-origin (built site served here; in development
    # Nuxt's devProxy forwards /api), so no other site may read the API from a browser.

    TemplateView.register(app)
    register_api(app, ViewModelApp(conf))

    return app


if __name__ == "__main__":
    # Parse arguments
    parser = argparse.ArgumentParser()
    _ = parser.add_argument(
        "-c", "--configuration", help="Configuration file location", required=True
    )
    args = parser.parse_args()

    APP = create_app(args.configuration)
    APP.run(host="0.0.0.0", port=10000, threaded=True)
