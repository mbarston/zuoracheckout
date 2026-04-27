from __future__ import annotations

import json
import logging
import time
import uuid
from decimal import Decimal
from pathlib import Path

from arbbot.models import ArbitrageOpportunity, TradeResult

logger = logging.getLogger(__name__)

_BPS = Decimal("10000")


class PaperTradingExecutor:

    def __init__(self, log_path: Path | None = None) -> None:
        self._log_path = log_path or Path("paper_trades.jsonl")
        self._total_pnl = Decimal("0")
        self._trade_count = 0

    async def execute(self, opportunity: ArbitrageOpportunity) -> list[TradeResult]:
        results: list[TradeResult] = []
        now = time.time()

        for i, leg in enumerate(opportunity.legs):
            slippage_factor = Decimal("1.0005") if leg.side == "buy" else Decimal("0.9995")
            fill_price = leg.price * slippage_factor

            fee_rate = Decimal("0.001")
            fee = leg.quantity * fill_price * fee_rate

            result = TradeResult(
                opportunity_id=opportunity.id,
                leg_index=i,
                exchange_id=leg.exchange_id,
                order_id=f"paper-{uuid.uuid4().hex[:8]}",
                status="simulated",
                fill_price=fill_price,
                fill_quantity=leg.quantity,
                fee_paid=fee,
                timestamp=now,
                is_paper=True,
            )
            results.append(result)

        sim_pnl = opportunity.net_profit_usd
        self._total_pnl += sim_pnl
        self._trade_count += 1

        self._log_trade(opportunity, results, sim_pnl)

        logger.info(
            "[PAPER] %s: %s | Net: %.2f bps ($%.4f) | Total P&L: $%.4f",
            opportunity.strategy,
            " -> ".join(f"{l.side} {l.symbol}@{l.exchange_id}" for l in opportunity.legs),
            opportunity.net_profit_bps,
            sim_pnl,
            self._total_pnl,
        )

        return results

    def _log_trade(
        self,
        opportunity: ArbitrageOpportunity,
        results: list[TradeResult],
        pnl: Decimal,
    ) -> None:
        record = {
            "timestamp": time.time(),
            "opportunity_id": opportunity.id,
            "strategy": opportunity.strategy,
            "gross_bps": str(opportunity.gross_profit_bps),
            "net_bps": str(opportunity.net_profit_bps),
            "net_usd": str(pnl),
            "legs": [
                {
                    "exchange": r.exchange_id,
                    "side": opportunity.legs[r.leg_index].side,
                    "symbol": opportunity.legs[r.leg_index].symbol,
                    "fill_price": str(r.fill_price),
                    "quantity": str(r.fill_quantity),
                    "fee": str(r.fee_paid),
                }
                for r in results
            ],
        }
        try:
            with open(self._log_path, "a") as f:
                f.write(json.dumps(record) + "\n")
        except Exception as exc:
            logger.warning("Failed to write trade log: %s", exc)

    @property
    def total_pnl(self) -> Decimal:
        return self._total_pnl

    @property
    def trade_count(self) -> int:
        return self._trade_count
