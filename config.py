from __future__ import annotations

import os
from dataclasses import dataclass

try:
    # Optional: load a local .env file if python-dotenv is installed.
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


DATA_BASE_URL = "https://data.alpaca.markets"
PAPER_BASE_URL = "https://paper-api.alpaca.markets"


@dataclass(frozen=True)
class Credentials:
    api_key: str
    secret_key: str


def load_credentials() -> Credentials:
    """Read Alpaca credentials from environment variables.

    Accepts the standard Alpaca variable names (APCA_API_KEY_ID /
    APCA_API_SECRET_KEY) as well as the simpler ALPACA_API_KEY /
    ALPACA_SECRET_KEY aliases.
    """
    api_key = os.getenv("APCA_API_KEY_ID") or os.getenv("ALPACA_API_KEY")
    secret_key = os.getenv("APCA_API_SECRET_KEY") or os.getenv("ALPACA_SECRET_KEY")

    if not api_key or not secret_key:
        raise RuntimeError(
            "Missing Alpaca credentials. Set APCA_API_KEY_ID and "
            "APCA_API_SECRET_KEY (or ALPACA_API_KEY / ALPACA_SECRET_KEY) "
            "in your environment or a .env file."
        )

    return Credentials(api_key=api_key, secret_key=secret_key)
