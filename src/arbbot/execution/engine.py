from __future__ import annotations

import logging
import os
from decimal import Decimal

from arbbot.config import ExecutionConfig
from arbbot.exchanges.base import ExchangeAdapter
from arbbot.execution.live import LiveTradingExecutor
from arbbot.execution.paper import PaperTradingExecutor
from arbbot.models import ArbitrageOpportunity, TradeResult
from arbbot.risk.manager import RiskManager

logger = logging.getLogger(__name__)


class ExecutionEngine:

    def __init__(
        self,
        config: ExecutionConfig,
        risk_manager: RiskManager,
        exchanges: dict[str, ExchangeAdapter],
    ) -> None:
        self._config = config
        self._risk_manager = risk_manager

        if config.mode == "live":
            expected = os.environ.get("ARBBOT_LIVE_PASSWORD", "")
            if not expected or config.live_trading_password != expected:
                raise ValueError("Live trading password mismatch - refusing to start in live mode")
            logger.warning("LIVE TRADING ENABLED")
            self._executor = LiveTradingExecutor(exchanges)
        else:
            logger.info("Paper trading mode")
            self._executor = PaperTradingExecutor()

    @property
    def is_paper(self) -> bool:
        return isinstance(self._executor, PaperTradingExecutor)

    async def execute(self, opportunity: ArbitrageOpportunity) -> list[TradeResult]:
        allowed, reason = self._risk_manager.check_limits(opportunity)
        if not allowed:
            logger.info("Blocked by risk manager: %s", reason)
            return []

        self._risk_manager.on_trade_started()
        try:
            results = await self._executor.execute(opportunity)
        finally:
            self._risk_manager.on_trade_completed()

        pnl = opportunity.net_profit_usd
        for r in results:
            if r.status == "failed":
                pnl = Decimal("0")
                break
        self._risk_manager.record_trade(results[0] if results else None, pnl)

        return results
