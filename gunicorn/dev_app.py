#!/usr/bin/env python3
"""Gunicorn configuration for local development (auto-reload, debug logging).

https://github.com/benoitc/gunicorn/blob/master/examples/example_config.py
"""

# pylint: disable=invalid-name  # gunicorn reads its settings from these lowercase names

loglevel = "debug"
accesslog = errorlog = "-"
capture_output = False

wsgi_app = "pyset.server_app:create_app('../config.json', scheme='http://', subdomain='0.0.0.0')"
bind = "0.0.0.0:10000"

chdir = "./flask/"

# One worker on purpose: game sessions live in the worker's memory, so a second worker
# would hold another, separate set of games and requests would land on either at random.
workers = 1
threads = 1

# TLS configuration
# certfile = './gunicorn/cert.pem'
# keyfile = './gunicorn/key.pem'

# Restart workers when code changes (development only!)
reload = True

daemon = False
