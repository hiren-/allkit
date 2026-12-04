"""Entry point for the CalcEngine Flask app.

Run locally:
    .venv/bin/python wsgi.py
or:
    .venv/bin/flask --app wsgi run --debug
"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5200, debug=True)
