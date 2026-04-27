from __future__ import annotations

import asyncio
import logging
import time
from decimal import Decimal

from arbbot.exchanges.base import ExchangeAdapter
from arbbot.models import ArbitrageOpportunity, TradeResult

logger = logging.getLogger(__name__)


class LiveTradingExecutor:

    def __init__(self, exchanges: dict[str, ExchangeAdapter]) -> None:
        self._exchanges = exchanges

    async def execute(self, opportunity: ArbitrageOpportunity) -> list[TradeResult]:
        logger.warning(
            "[LIVE] Executing %s: %s",
            opportunity.strategy,
            " -> ".join(f"{l.side} {l.symbol}@{l.exchange_id}" for l in opportunity.legs),
        )

        tasks = []
        for i, leg in enumerate(opportunity.legs):
            exchange = self._exchanges.get(leg.exchange_id)
            if not exchange:
                logger.error("Exchange %s not available", leg.exchange_id)
                return [
                    TradeResult(
                        opportunity_id=opportunity.id,
                        leg_index=i,
                        exchange_id=leg.exchange_id,
                        order_id="",
                        status="failed",
                        fill_price=Decimal("0"),
                        fill_quantity=Decimal("0"),
                        fee_paid=Decimal("0"),
                        timestamp=time.time(),
                        is_paper=False,
                    )
                ]
            tasks.append(self._execute_leg(exchange, opportunity, i, leg))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        trade_results: list[TradeResult] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error("Leg %d failed: %s", i, result)
                trade_results.append(
                    TradeResult(
                        opportunity_id=opportunity.id,
                        leg_index=i,
                        exchange_id=opportunity.legs[i].exchange_id,
                        order_id="",
                        status="failed",
                        fill_price=Decimal("0"),
                        fill_quantity=Decimal("0"),
                        fee_paid=Decimal("0"),
                        timestamp=time.time(),
                        is_paper=False,
                    )
                )
            else:
                trade_results.append(result)

        failed = [r for r in trade_results if r.status == "failed"]
        if failed:
            logger.error(
                "PARTIAL FILL: %d of %d legs failed for opportunity %s. Manual intervention required.",
                len(failed),
                len(opportunity.legs),
                opportunity.id,
            )

        return trade_results

    async def _execute_leg(self, exchange, opportunity, index, leg):
        result = await exchange.create_order(
            symbol=leg.symbol,
            side=leg.side,
            order_type=leg.order_type,
            amount=leg.quantity,
            price=leg.price if leg.order_type == "limit" else None,
        )
        result.opportunity_id = opportunity.id
        result.leg_index = index
        return result
