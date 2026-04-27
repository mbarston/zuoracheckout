from __future__ import annotations

import logging
import time

from arbbot.models import OrderBookSnapshot, Ticker

logger = logging.getLogger(__name__)

_STALE_THRESHOLD = 30.0


class PriceFeedAggregator:

    def __init__(self, stale_threshold: float = _STALE_THRESHOLD) -> None:
        self._books: dict[tuple[str, str], OrderBookSnapshot] = {}
        self._tickers: dict[tuple[str, str], Ticker] = {}
        self._stale_threshold = stale_threshold

    def update_order_book(self, book: OrderBookSnapshot) -> None:
        self._books[(book.exchange_id, book.symbol)] = book

    def update_ticker(self, ticker: Ticker) -> None:
        self._tickers[(ticker.exchange_id, ticker.symbol)] = ticker

    def get_books_for_symbol(self, symbol: str) -> dict[str, OrderBookSnapshot]:
        now = time.time()
        result: dict[str, OrderBookSnapshot] = {}
        for (ex_id, sym), book in self._books.items():
            if sym != symbol:
                continue
            if now - book.timestamp > self._stale_threshold:
                logger.debug("Stale book for %s on %s (%.1fs old)", sym, ex_id, now - book.timestamp)
                continue
            result[ex_id] = book
        return result

    def get_books_for_exchange(self, exchange_id: str) -> dict[str, OrderBookSnapshot]:
        now = time.time()
        result: dict[str, OrderBookSnapshot] = {}
        for (ex_id, sym), book in self._books.items():
            if ex_id != exchange_id:
                continue
            if now - book.timestamp > self._stale_threshold:
                continue
            result[sym] = book
        return result

    def get_all_books(self) -> dict[tuple[str, str], OrderBookSnapshot]:
        now = time.time()
        return {
            k: v for k, v in self._books.items() if now - v.timestamp <= self._stale_threshold
        }

    def get_ticker(self, exchange_id: str, symbol: str) -> Ticker | None:
        ticker = self._tickers.get((exchange_id, symbol))
        if ticker and time.time() - ticker.timestamp <= self._stale_threshold:
            return ticker
        return None

    @property
    def exchange_ids(self) -> set[str]:
        return {ex_id for ex_id, _ in self._books}

    @property
    def symbols(self) -> set[str]:
        return {sym for _, sym in self._books}
