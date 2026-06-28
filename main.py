from __future__ import annotations

import sys

from data_connector import AlpacaConnector


def main() -> int:
    print("This app's UI runs under Streamlit:\n")
    print("    streamlit run app.py\n")
    print("Running a quick credentials / connectivity check…")

    try:
        conn = AlpacaConnector()
        df = conn.get_historical_bars("AAPL", days=30, timeframe="5Min")
        print(f"OK — downloaded {len(df)} AAPL bars. Credentials work.")
        return 0
    except Exception as exc:
        print(f"FAILED: {exc}")
        print("Set APCA_API_KEY_ID and APCA_API_SECRET_KEY (see .env.example).")
        return 1


if __name__ == "__main__":
    sys.exit(main())
