from __future__ import annotations

import threading

import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from data_connector import AlpacaConnector

st.set_page_config(page_title="Mini Trading Terminal", layout="wide")


class QuoteStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.bid = None
        self.ask = None
        self.last = None
        self.ts = None

    def update_quote(self, q: dict) -> None:
        with self._lock:
            self.bid = q.get("bid")
            self.ask = q.get("ask")
            self.ts = q.get("timestamp")

    def update_trade(self, t: dict) -> None:
        with self._lock:
            self.last = t.get("price")
            self.ts = t.get("timestamp")

    def snapshot(self) -> dict:
        with self._lock:
            return {"bid": self.bid, "ask": self.ask, "last": self.last, "ts": self.ts}


# Persist the connector and quote store 
@st.cache_resource
def get_connector() -> AlpacaConnector:
    return AlpacaConnector()


def get_store(symbol: str) -> QuoteStore:
    """One QuoteStore + one running stream per symbol, kept in session state."""
    key = f"store_{symbol}"
    if key not in st.session_state:
        store = QuoteStore()
        conn = get_connector()
        stream = conn.stream_quotes(
            symbol,
            on_quote=store.update_quote,
            on_trade=store.update_trade,
        )
        stream.start()
        st.session_state[key] = store
        st.session_state[f"stream_{symbol}"] = stream
    return st.session_state[key]


# Sidebar controls
st.sidebar.title("Mini Trading Terminal")
symbol = st.sidebar.text_input("Ticker", value="AAPL").strip().upper()
timeframe = st.sidebar.selectbox("Bar timeframe", ["1Min", "5Min", "15Min", "1Hour"], index=1)
days = st.sidebar.slider("History (days)", min_value=30, max_value=90, value=30, step=5)
live = st.sidebar.checkbox("Stream live quotes", value=True)

st.title(f"{symbol} — Market Data")

# Real-Time Quote panel
st.subheader("Real-Time Quote")

if live and symbol:
    #Re Run script
    st_autorefresh(interval=2000, key=f"refresh_{symbol}")
    try:
        store = get_store(symbol)
        snap = store.snapshot()
        c1, c2, c3 = st.columns(3)
        c1.metric("Bid", f"{snap['bid']:.2f}" if snap["bid"] else "—")
        c2.metric("Ask", f"{snap['ask']:.2f}" if snap["ask"] else "—")
        c3.metric("Last trade", f"{snap['last']:.2f}" if snap["last"] else "—")
        if snap["ts"]:
            st.caption(f"Updated: {snap['ts']}")
        else:
            st.caption("Waiting for first quote… (market may be closed; quotes flow during market hours)")
    except Exception as exc:  # surface auth/connection problems in the UI
        st.error(f"Live quote stream error: {exc}")
else:
    st.info("Live streaming is off. Enable it in the sidebar.")

st.divider()

st.subheader(f"Historical OHLCV — last {days} days ({timeframe} bars)")

if symbol:
    try:
        conn = get_connector()
        df = conn.get_historical_bars(symbol, days=days, timeframe=timeframe)

        if df.empty:
            st.warning("No historical data returned for this symbol/timeframe.")
        else:
            fig = go.Figure(
                data=[
                    go.Candlestick(
                        x=df.index,
                        open=df["open"],
                        high=df["high"],
                        low=df["low"],
                        close=df["close"],
                        name="OHLC",
                    )
                ]
            )
            fig.update_layout(
                xaxis_rangeslider_visible=False,
                height=500,
                margin=dict(l=10, r=10, t=30, b=10),
            )
            st.plotly_chart(fig, use_container_width=True)

            vol = go.Figure(data=[go.Bar(x=df.index, y=df["volume"], name="Volume")])
            vol.update_layout(height=200, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(vol, use_container_width=True)

            with st.expander("Show raw OHLCV table"):
                st.dataframe(df.tail(200), use_container_width=True)
    except Exception as exc:
        st.error(f"Failed to load historical data: {exc}")
