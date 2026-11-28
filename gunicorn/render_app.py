#!/usr/bin/env python3
"""Gunicorn configuration used for the render.com-hosted deployment.

https://github.com/benoitc/gunicorn/blob/master/examples/example_config.py
"""

# pylint: disable=invalid-name  # gunicorn reads its settings from these lowercase names

loglevel = "info"
accesslog = errorlog = "-"
capture_output = False

wsgi_app = "pyset.server_app:create_app('../config.json', scheme='http://', subdomain='0.0.0.0')"
bind = "0.0.0.0:10000"

chdir = "./flask/"

# One worker on purpose: game sessions live in the worker's memory, so a second worker
# would hold another, separate set of games and requests would land on either at random.
workers = 1
threads = 1

daemon = False
