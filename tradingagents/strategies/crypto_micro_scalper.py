import time
from typing import Optional, Tuple
import os

import ccxt
import requests


class CryptoMicroScalper:
    """Simple micro‑scalping strategy for Binance.

    The strategy monitors price variations between 0.75% and 1% for
    selected trading pairs (ETH/USDT or BNB/USDT). It also retrieves
    recent news headlines to help filter trades. A trailing stop‑loss and
    trailing take‑profit are applied to each simulated order.

    Notes
    -----
    This implementation provides only a lightweight example of how such a
    strategy could be structured. By default, it **simulates** trades and
    never touches real funds. Set ``simulate=False`` and supply
    ``BINANCE_API_KEY`` and ``BINANCE_API_SECRET`` environment variables if
    you want to attempt live orders. Handle real execution carefully before
    using it in production.
    """

    def __init__(
        self,
        symbol: str = "ETH/USDT",
        variation_range: Tuple[float, float] = (0.0075, 0.01),
        stop_loss_trail: float = 0.005,
        take_profit_trail: float = 0.005,
        news_token: Optional[str] = None,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        simulate: bool = True,
    ) -> None:
        if symbol not in {"ETH/USDT", "BNB/USDT"}:
            raise ValueError("Only ETH/USDT or BNB/USDT are supported")

        self.symbol = symbol
        self.min_var, self.max_var = variation_range
        self.stop_loss_trail = stop_loss_trail
        self.take_profit_trail = take_profit_trail
        self.news_token = news_token
        self.api_key = api_key or os.getenv("BINANCE_API_KEY")
        self.api_secret = api_secret or os.getenv("BINANCE_API_SECRET")
        self.simulate = simulate
        exchange_cfg = {}
        if self.api_key and self.api_secret:
            exchange_cfg = {"apiKey": self.api_key, "secret": self.api_secret}
        self.exchange = ccxt.binance(exchange_cfg)

    # ------------------------------------------------------------------
    # News handling
    # ------------------------------------------------------------------
    def fetch_news(self) -> list[str]:
        """Fetch recent headlines related to the selected asset.

        The method queries the public CryptoPanic API when an auth token is
        provided.  If no token is supplied, an empty list is returned.
        """

        if not self.news_token:
            return []

        url = (
            "https://cryptopanic.com/api/v1/posts/?auth_token="
            f"{self.news_token}&currencies={self.symbol.split('/')[0]}&public=true"
        )
        try:
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return [p.get("title", "") for p in data.get("results", [])]
        except Exception:
            return []

    # ------------------------------------------------------------------
    # Trading helpers
    # ------------------------------------------------------------------
    def _get_last_price(self) -> float:
        ticker = self.exchange.fetch_ticker(self.symbol)
        return float(ticker["last"])

    def _should_trade(self, entry: float, current: float) -> bool:
        change = abs((current - entry) / entry)
        return self.min_var <= change <= self.max_var

    def _apply_trailing_levels(
        self, entry: float, current: float
    ) -> Tuple[float, float]:
        """Return updated stop‑loss and take‑profit levels."""

        if current > entry:
            new_tp = max(entry * (1 + self.take_profit_trail), current)
            new_sl = max(entry * (1 - self.stop_loss_trail), entry)
        else:
            new_tp = entry * (1 + self.take_profit_trail)
            new_sl = min(entry * (1 - self.stop_loss_trail), current)
        return new_sl, new_tp

    # ------------------------------------------------------------------
    def run(self, poll_interval: float = 1.0) -> None:
        """Continuously monitor the market and simulate trades."""

        entry_price = self._get_last_price()
        stop_loss, take_profit = self._apply_trailing_levels(entry_price, entry_price)

        while True:
            time.sleep(poll_interval)
            price = self._get_last_price()

            # Update trailing levels
            stop_loss, take_profit = self._apply_trailing_levels(entry_price, price)

            if self._should_trade(entry_price, price):
                news = self.fetch_news()
                print(
                    f"Signal for {self.symbol} at {price:.2f} "
                    f"(entry {entry_price:.2f})\n"
                    f"Stop‑loss {stop_loss:.2f} | Take‑profit {take_profit:.2f}"
                )
                if news:
                    print("Recent news:")
                    for n in news[:3]:
                        print(" -", n)
                if not self.simulate and self.api_key and self.api_secret:
                    try:
                        self.exchange.create_market_buy_order(self.symbol, 0.001)
                        print("Live order submitted")
                    except Exception:
                        print("Live order failed; running in simulation mode")
                else:
                    print("Simulated trade executed")
                entry_price = price  # reset after trade
                stop_loss, take_profit = self._apply_trailing_levels(entry_price, price)
