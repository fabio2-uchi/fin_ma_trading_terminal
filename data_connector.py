from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.live import StockDataStream
from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from config import load_credentials

_TIMEFRAMES = {
    "1Min": TimeFrame.Minute,
    "5Min": TimeFrame(amount=5, unit=TimeFrameUnit.Minute),
    "15Min": TimeFrame(amount=15, unit=TimeFrameUnit.Minute),
    "1Hour": TimeFrame.Hour,
    "1Day": TimeFrame.Day,
}


class AlpacaConnector:
    """Authenticated client for historical bars and live quotes."""

    def __init__(self) -> None:
        creds = load_credentials()
        self._creds = creds
        # REST client for historical data.
        self._hist_client = StockHistoricalDataClient(
            api_key=creds.api_key, secret_key=creds.secret_key
        )

    # Historical OHLCV
    def get_historical_bars(
        self,
        symbol: str,
        days: int = 30,
        timeframe: str = "5Min",
    ) -> pd.DataFrame:
        """Download OHLCV bars for `symbol` over the last `days` days.

        Returns a DataFrame indexed by timestamp with columns
        open, high, low, close, volume.
        """
        if timeframe not in _TIMEFRAMES:
            raise ValueError(
                f"Unknown timeframe {timeframe!r}; choose from {list(_TIMEFRAMES)}"
            )

        end = datetime.now(timezone.utc) - timedelta(minutes=16)
        start = end - timedelta(days=days)

        request = StockBarsRequest(
            symbol_or_symbols=symbol.upper(),
            timeframe=_TIMEFRAMES[timeframe],
            start=start,
            end=end,
            feed=DataFeed.IEX,
        )
        bars = self._hist_client.get_stock_bars(request)

        df = bars.df
        if df.empty:
            return df

        # alpaca-py returns a MultiIndex (symbol, timestamp); flatten it.
        if isinstance(df.index, pd.MultiIndex):
            df = df.xs(symbol.upper(), level="symbol")

        df.index = df.index.tz_convert("America/Chicago")

        # Keep just the OHLCV columns in a predictable order.
        cols = [c for c in ["open", "high", "low", "close", "volume"] if c in df.columns]
        return df[cols]

    # Real-time quotes (bid / ask) + trades (last price)
    def stream_quotes(
        self,
        symbol: str,
        on_quote: Callable[[dict], None],
        on_trade: Callable[[dict], None] | None = None,
    ) -> "QuoteStream":
        """Start a background websocket stream of quotes (and trades).

        `on_quote` is called with {"bid": float, "ask": float, "timestamp": ...}
        `on_trade` (optional) is called with {"price": float, "timestamp": ...}

        Returns a QuoteStream you can .stop().
        """
        return QuoteStream(self._creds, symbol.upper(), on_quote, on_trade)


class QuoteStream:
    """Runs an Alpaca StockDataStream in a background thread."""

    def __init__(self, creds, symbol, on_quote, on_trade=None) -> None:
        self._symbol = symbol
        self._on_quote = on_quote
        self._on_trade = on_trade
        self._stream = StockDataStream(
            api_key=creds.api_key, secret_key=creds.secret_key, feed=DataFeed.IEX
        )
        self._thread: threading.Thread | None = None

    async def _quote_handler(self, quote) -> None:
        self._on_quote(
            {
                "bid": getattr(quote, "bid_price", None),
                "ask": getattr(quote, "ask_price", None),
                "timestamp": getattr(quote, "timestamp", None),
            }
        )

    async def _trade_handler(self, trade) -> None:
        if self._on_trade:
            self._on_trade(
                {
                    "price": getattr(trade, "price", None),
                    "timestamp": getattr(trade, "timestamp", None),
                }
            )

    def start(self) -> "QuoteStream":
        self._stream.subscribe_quotes(self._quote_handler, self._symbol)
        if self._on_trade:
            self._stream.subscribe_trades(self._trade_handler, self._symbol)

        self._thread = threading.Thread(target=self._stream.run, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        try:
            self._stream.stop()
        except Exception:
            pass


if __name__ == "__main__":
    conn = AlpacaConnector()
    data = conn.get_historical_bars("AAPL", days=30, timeframe="5Min")
    print(f"Downloaded {len(data)} bars for AAPL")
    print(data.tail())
