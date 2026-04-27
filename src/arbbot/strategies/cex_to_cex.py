from __future__ import annotations

import time
from decimal import Decimal
from itertools import combinations

from arbbot.config import StrategyConfig
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import ArbitrageOpportunity, TradeLeg
from arbbot.risk.manager import RiskManager
from arbbot.strategies.base import ArbitrageStrategy

_BPS = Decimal("10000")
_OPPORTUNITY_TTL = 5.0


class CexToCexStrategy(ArbitrageStrategy):

    def __init__(self, config: StrategyConfig, risk_manager: RiskManager, symbols: list[str]) -> None:
        super().__init__(config, risk_manager)
        self._symbols = symbols

    @property
    def name(self) -> str:
        return "cex_to_cex"

    async def detect(self, aggregator: PriceFeedAggregator) -> list[ArbitrageOpportunity]:
        opportunities: list[ArbitrageOpportunity] = []

        for symbol in self._symbols:
            books = aggregator.get_books_for_symbol(symbol)
            if len(books) < 2:
                continue

            for ex_a, ex_b in combinations(books.keys(), 2):
                book_a = books[ex_a]
                book_b = books[ex_b]

                opp = self._check_pair(symbol, ex_a, book_a, ex_b, book_b)
                if opp:
                    opportunities.append(opp)

                opp = self._check_pair(symbol, ex_b, book_b, ex_a, book_a)
                if opp:
                    opportunities.append(opp)

        return self.filter_profitable(opportunities)

    def _check_pair(self, symbol, sell_ex, sell_book, buy_ex, buy_book):
        bid = sell_book.best_bid
        ask = buy_book.best_ask
        if not bid or not ask or ask.price <= 0:
            return None

        spread_bps = (bid.price - ask.price) / ask.price * _BPS
        if spread_bps <= 0:
            return None

        max_qty = min(bid.quantity, ask.quantity)
        max_trade_usd = Decimal(str(self.config.max_trade_size_usd))
        max_qty_by_usd = max_trade_usd / ask.price if ask.price > 0 else max_qty
        quantity = min(max_qty, max_qty_by_usd)

        if quantity <= 0:
            return None

        buy_fee_bps = self.risk_manager.estimate_fee_bps(buy_ex, symbol)
        sell_fee_bps = self.risk_manager.estimate_fee_bps(sell_ex, symbol)
        total_fees_bps = buy_fee_bps + sell_fee_bps

        slippage_bps = self.risk_manager.estimate_slippage_bps(buy_book, "buy", quantity)
        slippage_bps += self.risk_manager.estimate_slippage_bps(sell_book, "sell", quantity)

        net_bps = spread_bps - total_fees_bps - slippage_bps
        net_usd = quantity * ask.price * net_bps / _BPS

        now = time.time()
        return ArbitrageOpportunity(
            strategy=self.name,
            legs=(
                TradeLeg(
                    exchange_id=buy_ex,
                    symbol=symbol,
                    side="buy",
                    price=ask.price,
                    quantity=quantity,
                ),
                TradeLeg(
                    exchange_id=sell_ex,
                    symbol=symbol,
                    side="sell",
                    price=bid.price,
                    quantity=quantity,
                ),
            ),
            gross_profit_bps=spread_bps,
            estimated_fees_bps=total_fees_bps,
            estimated_slippage_bps=slippage_bps,
            net_profit_bps=net_bps,
            net_profit_usd=net_usd,
            confidence=min(1.0, float(quantity * ask.price) / 100),
            detected_at=now,
            expires_at=now + _OPPORTUNITY_TTL,
        )
