from __future__ import annotations

import time
from decimal import Decimal

from arbbot.config import StrategyConfig
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import ArbitrageOpportunity, TradeLeg
from arbbot.risk.manager import RiskManager
from arbbot.strategies.base import ArbitrageStrategy

_BPS = Decimal("10000")
_OPPORTUNITY_TTL = 10.0


class DexToCexStrategy(ArbitrageStrategy):

    def __init__(self, config: StrategyConfig, risk_manager: RiskManager, symbols: list[str]) -> None:
        super().__init__(config, risk_manager)
        self._symbols = symbols

    @property
    def name(self) -> str:
        return "dex_to_cex"

    async def detect(self, aggregator: PriceFeedAggregator) -> list[ArbitrageOpportunity]:
        opportunities: list[ArbitrageOpportunity] = []

        for symbol in self._symbols:
            books = aggregator.get_books_for_symbol(symbol)

            dex_books = {
                ex_id: book for ex_id, book in books.items()
                if ex_id.startswith("uniswap") or ex_id.startswith("sushiswap")
            }
            cex_books = {
                ex_id: book for ex_id, book in books.items()
                if ex_id not in dex_books
            }

            if not dex_books or not cex_books:
                continue

            for dex_id, dex_book in dex_books.items():
                for cex_id, cex_book in cex_books.items():
                    opp = self._check_buy_dex_sell_cex(symbol, dex_id, dex_book, cex_id, cex_book)
                    if opp:
                        opportunities.append(opp)

                    opp = self._check_buy_cex_sell_dex(symbol, cex_id, cex_book, dex_id, dex_book)
                    if opp:
                        opportunities.append(opp)

        return self.filter_profitable(opportunities)

    def _check_buy_dex_sell_cex(self, symbol, dex_id, dex_book, cex_id, cex_book):
        dex_ask = dex_book.best_ask
        cex_bid = cex_book.best_bid
        if not dex_ask or not cex_bid or dex_ask.price <= 0:
            return None

        spread_bps = (cex_bid.price - dex_ask.price) / dex_ask.price * _BPS
        if spread_bps <= 0:
            return None

        max_trade_usd = Decimal(str(self.config.max_trade_size_usd))
        quantity = max_trade_usd / dex_ask.price

        dex_fee = self.risk_manager.estimate_fee_bps(dex_id, symbol)
        cex_fee = self.risk_manager.estimate_fee_bps(cex_id, symbol)
        gas_bps = Decimal("15")
        total_fees = dex_fee + cex_fee + gas_bps

        slippage = Decimal(str(self.risk_manager.config.slippage_buffer_bps))
        net_bps = spread_bps - total_fees - slippage
        net_usd = quantity * dex_ask.price * net_bps / _BPS

        now = time.time()
        return ArbitrageOpportunity(
            strategy=self.name,
            legs=(
                TradeLeg(exchange_id=dex_id, symbol=symbol, side="buy", price=dex_ask.price, quantity=quantity),
                TradeLeg(exchange_id=cex_id, symbol=symbol, side="sell", price=cex_bid.price, quantity=quantity),
            ),
            gross_profit_bps=spread_bps,
            estimated_fees_bps=total_fees,
            estimated_slippage_bps=slippage,
            net_profit_bps=net_bps,
            net_profit_usd=net_usd,
            confidence=0.3,
            detected_at=now,
            expires_at=now + _OPPORTUNITY_TTL,
        )

    def _check_buy_cex_sell_dex(self, symbol, cex_id, cex_book, dex_id, dex_book):
        cex_ask = cex_book.best_ask
        dex_bid = dex_book.best_bid
        if not cex_ask or not dex_bid or cex_ask.price <= 0:
            return None

        spread_bps = (dex_bid.price - cex_ask.price) / cex_ask.price * _BPS
        if spread_bps <= 0:
            return None

        max_trade_usd = Decimal(str(self.config.max_trade_size_usd))
        quantity = max_trade_usd / cex_ask.price

        cex_fee = self.risk_manager.estimate_fee_bps(cex_id, symbol)
        dex_fee = self.risk_manager.estimate_fee_bps(dex_id, symbol)
        gas_bps = Decimal("15")
        total_fees = cex_fee + dex_fee + gas_bps

        slippage = Decimal(str(self.risk_manager.config.slippage_buffer_bps))
        net_bps = spread_bps - total_fees - slippage
        net_usd = quantity * cex_ask.price * net_bps / _BPS

        now = time.time()
        return ArbitrageOpportunity(
            strategy=self.name,
            legs=(
                TradeLeg(exchange_id=cex_id, symbol=symbol, side="buy", price=cex_ask.price, quantity=quantity),
                TradeLeg(exchange_id=dex_id, symbol=symbol, side="sell", price=dex_bid.price, quantity=quantity),
            ),
            gross_profit_bps=spread_bps,
            estimated_fees_bps=total_fees,
            estimated_slippage_bps=slippage,
            net_profit_bps=net_bps,
            net_profit_usd=net_usd,
            confidence=0.3,
            detected_at=now,
            expires_at=now + _OPPORTUNITY_TTL,
        )
