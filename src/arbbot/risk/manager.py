from __future__ import annotations

import logging
from decimal import Decimal

from arbbot.config import RiskConfig
from arbbot.models import ArbitrageOpportunity, OrderBookSnapshot, TradeResult
from arbbot.risk.fees import FeeCalculator
from arbbot.risk.slippage import SlippageEstimator

logger = logging.getLogger(__name__)

_BPS = Decimal("10000")


class RiskManager:

    def __init__(self, config: RiskConfig) -> None:
        self.config = config
        self.fee_calc = FeeCalculator()
        self.slippage_est = SlippageEstimator()
        self._daily_pnl = Decimal("0")
        self._open_trades = 0

    def estimate_fee_bps(self, exchange_id: str, symbol: str) -> Decimal:
        return self.fee_calc.estimate_fee_bps(exchange_id)

    def estimate_slippage_bps(
        self, book: OrderBookSnapshot, side: str, quantity: Decimal
    ) -> Decimal:
        return self.slippage_est.estimate_from_order_book(book, side, quantity)

    def check_limits(self, opportunity: ArbitrageOpportunity) -> tuple[bool, str]:
        if self._open_trades >= self.config.max_concurrent_trades:
            return False, f"Max concurrent trades reached ({self.config.max_concurrent_trades})"

        trade_usd = Decimal("0")
        for leg in opportunity.legs:
            trade_usd += leg.price * leg.quantity
        if trade_usd > Decimal(str(self.config.max_position_usd)):
            return False, f"Trade size ${trade_usd:.2f} exceeds max position ${self.config.max_position_usd}"

        if self._daily_pnl < -Decimal(str(self.config.max_daily_loss_usd)):
            return False, f"Daily loss limit reached (${self._daily_pnl:.2f})"

        return True, "OK"

    def record_trade(self, result: TradeResult, pnl: Decimal) -> None:
        self._daily_pnl += pnl
        if result.status in ("filled", "simulated"):
            self._open_trades = max(0, self._open_trades - 1)

    def on_trade_started(self) -> None:
        self._open_trades += 1

    def on_trade_completed(self) -> None:
        self._open_trades = max(0, self._open_trades - 1)

    def reset_daily(self) -> None:
        self._daily_pnl = Decimal("0")
