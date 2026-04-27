from __future__ import annotations

import asyncio
import logging

from arbbot.exchanges.base import ExchangeAdapter
from arbbot.feeds.aggregator import PriceFeedAggregator

logger = logging.getLogger(__name__)


class CexPriceFeed:

    def __init__(
        self,
        exchanges: dict[str, ExchangeAdapter],
        symbols: list[str],
        poll_interval: float = 2.0,
    ) -> None:
        self._exchanges = exchanges
        self._symbols = symbols
        self._poll_interval = poll_interval
        self._running = False

    async def run(self, aggregator: PriceFeedAggregator) -> None:
        self._running = True
        logger.info(
            "Starting CEX price feed: %d exchanges, %d symbols",
            len(self._exchanges),
            len(self._symbols),
        )
        while self._running:
            await self._poll_all(aggregator)
            await asyncio.sleep(self._poll_interval)

    async def poll_once(self, aggregator: PriceFeedAggregator) -> int:
        return await self._poll_all(aggregator)

    async def _poll_all(self, aggregator: PriceFeedAggregator) -> int:
        tasks = []
        for ex_id, exchange in self._exchanges.items():
            if exchange.exchange_type != "cex":
                continue
            for symbol in self._symbols:
                tasks.append(self._fetch_book(exchange, symbol, aggregator))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        success = sum(1 for r in results if r is True)
        errors = sum(1 for r in results if isinstance(r, Exception))
        if errors:
            logger.debug("Feed poll: %d success, %d errors", success, errors)
        return success

    async def _fetch_book(
        self, exchange: ExchangeAdapter, symbol: str, aggregator: PriceFeedAggregator
    ) -> bool:
        try:
            book = await exchange.fetch_order_book(symbol)
            aggregator.update_order_book(book)
            return True
        except Exception as exc:
            logger.debug("Failed to fetch %s from %s: %s", symbol, exchange.exchange_id, exc)
            return False

    def stop(self) -> None:
        self._running = False
