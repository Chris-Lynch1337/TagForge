"""Flask application factory and the background thread that serves it.

I bind the API to 127.0.0.1 and nothing else. TagForge is a local application
rather than a service, and I did not want a tag database reachable from the
plant network because someone left a laptop on a bench.
"""
from __future__ import annotations

import threading

from flask import Flask

API_HOST = '127.0.0.1'
API_PORT = 8002
API_BASE = f'http://{API_HOST}:{API_PORT}/api'


def create_app(db_path=None) -> Flask:
    app = Flask(__name__)
    app.config['DB_PATH'] = db_path
    app.config['JSON_SORT_KEYS'] = False

    from .routes import bp
    app.register_blueprint(bp, url_prefix='/api')
    return app


def start_background(db_path=None) -> threading.Thread:
    """Serve the API on a daemon thread so main.py can run the UI in the foreground.

    I am using Werkzeug's development server on purpose: one local user, one
    process, no reason to carry a production server. If this ever ran for more
    than one person it would need a real WSGI host, and that is not this project.
    A daemon thread means closing the UI takes the API down with it.
    """
    app = create_app(db_path)

    def run():
        app.run(host=API_HOST, port=API_PORT, debug=False,
                use_reloader=False, threaded=True)

    thread = threading.Thread(target=run, name='tagforge-api', daemon=True)
    thread.start()
    return thread
