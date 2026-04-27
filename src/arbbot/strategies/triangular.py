from __future__ import annotations

import logging
import time
from decimal import Decimal
from itertools import permutations

from arbbot.config import StrategyConfig
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import ArbitrageOpportunity, OrderBookSnapshot, TradeLeg
from arbbot.risk.manager import RiskManager
from arbbot.strategies.base import ArbitrageStrategy

logger = logging.getLogger(__name__)

_BPS = Decimal("10000")
_OPPORTUNITY_TTL = 5.0


class TriangularStrategy(ArbitrageStrategy):

    def __init__(self, config: StrategyConfig, risk_manager: RiskManager, symbols: list[str]) -> None:
        super().__init__(config, risk_manager)
        self._symbols = symbols

    @property
    def name(self) -> str:
        return "triangular"

    async def detect(self, aggregator: PriceFeedAggregator) -> list[ArbitrageOpportunity]:
        opportunities: list[ArbitrageOpportunity] = []

        for exchange_id in aggregator.exchange_ids:
            books = aggregator.get_books_for_exchange(exchange_id)
            if len(books) < 3:
                continue

            cycles = self._find_cycles(books)
            for cycle in cycles:
                opp = self._evaluate_cycle(exchange_id, cycle, books)
                if opp:
                    opportunities.append(opp)

        return self.filter_profitable(opportunities)

    def _find_cycles(
        self, books: dict[str, OrderBookSnapshot]
    ) -> list[list[tuple[str, str, str]]]:
        currencies: set[str] = set()
        pair_map: dict[tuple[str, str], str] = {}

        for symbol in books:
            parts = symbol.split("/")
            if len(parts) != 2:
                continue
            base, quote = parts
            currencies.add(base)
            currencies.add(quote)
            pair_map[(base, quote)] = symbol

        cycles: list[list[tuple[str, str, str]]] = []
        for c1, c2, c3 in permutations(currencies, 3):
            if not (c1 < c2 < c3):
                continue

            path = self._find_path(c1, c2, c3, c1, pair_map)
            if path:
                cycles.append(path)

        return cycles

    def _find_path(
        self, a: str, b: str, c: str, d: str, pair_map: dict[tuple[str, str], str]
    ) -> list[tuple[str, str, str]] | None:
        steps: list[tuple[str, str, str]] = []

        for src, dst in [(a, b), (b, c), (c, d)]:
            if (src, dst) in pair_map:
                steps.append((pair_map[(src, dst)], "sell", src))
            elif (dst, src) in pair_map:
                steps.append((pair_map[(dst, src)], "buy", dst))
            else:
                return None

        return steps

    def _evaluate_cycle(
        self,
        exchange_id: str,
        cycle: list[tuple[str, str, str]],
        books: dict[str, OrderBookSnapshot],
    ) -> ArbitrageOpportunity | None:
        rate_product = Decimal("1")
        legs: list[TradeLeg] = []
        total_fee_bps = Decimal("0")

        for symbol, side, _currency in cycle:
            book = books.get(symbol)
            if not book:
                return None

            if side == "buy":
                level = book.best_ask
                if not level or level.price <= 0:
                    return None
                rate = Decimal("1") / level.price
                legs.append(TradeLeg(
                    exchange_id=exchange_id,
                    symbol=symbol,
                    side="buy",
                    price=level.price,
                    quantity=Decimal("0"),
                ))
            else:
                level = book.best_bid
                if not level or level.price <= 0:
                    return None
                rate = level.price
                legs.append(TradeLeg(
                    exchange_id=exchange_id,
                    symbol=symbol,
                    side="sell",
                    price=level.price,
                    quantity=Decimal("0"),
                ))

            rate_product *= rate
            total_fee_bps += self.risk_manager.estimate_fee_bps(exchange_id, symbol)

        gross_bps = (rate_product - Decimal("1")) * _BPS
        slippage_bps = Decimal(str(self.risk_manager.config.slippage_buffer_bps))
        net_bps = gross_bps - total_fee_bps - slippage_bps

        max_trade_usd = Decimal(str(self.config.max_trade_size_usd))
        net_usd = max_trade_usd * net_bps / _BPS

        now = time.time()
        return ArbitrageOpportunity(
            strategy=self.name,
            legs=tuple(legs),
            gross_profit_bps=gross_bps,
            estimated_fees_bps=total_fee_bps,
            estimated_slippage_bps=slippage_bps,
            net_profit_bps=net_bps,
            net_profit_usd=net_usd,
            confidence=0.5,
            detected_at=now,
            expires_at=now + _OPPORTUNITY_TTL,
        )
