"""Start Stockroom with `uvicorn main:app` from the API directory."""

from stockroom import Settings, create_app

# Fail at startup if deployment settings are missing, before accepting requests.
app = create_app(Settings.from_env())
