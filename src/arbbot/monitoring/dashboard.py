from __future__ import annotations

import asyncio
import logging
from decimal import Decimal

from rich.console import Console
from rich.live import Live
from rich.table import Table

from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import ArbitrageOpportunity
from arbbot.risk.manager import RiskManager

logger = logging.getLogger(__name__)


class Dashboard:

    def __init__(
        self,
        aggregator: PriceFeedAggregator,
        risk_manager: RiskManager,
    ) -> None:
        self._aggregator = aggregator
        self._risk_manager = risk_manager
        self._console = Console()
        self._recent_opportunities: list[ArbitrageOpportunity] = []
        self._running = False

    def record_opportunity(self, opp: ArbitrageOpportunity) -> None:
        self._recent_opportunities.append(opp)
        if len(self._recent_opportunities) > 50:
            self._recent_opportunities = self._recent_opportunities[-50:]

    async def run(self, refresh_interval: float = 2.0) -> None:
        self._running = True
        with Live(self._build_display(), console=self._console, refresh_per_second=1) as live:
            while self._running:
                live.update(self._build_display())
                await asyncio.sleep(refresh_interval)

    def _build_display(self) -> Table:
        outer = Table(title="Arbitrage Bot Dashboard", show_header=False, border_style="blue")

        price_table = self._build_price_table()
        outer.add_row(price_table)

        opp_table = self._build_opportunity_table()
        outer.add_row(opp_table)

        return outer

    def _build_price_table(self) -> Table:
        t = Table(title="Live Prices")
        t.add_column("Symbol")
        t.add_column("Exchange")
        t.add_column("Bid")
        t.add_column("Ask")
        t.add_column("Spread (bps)")

        for (ex_id, symbol), book in sorted(self._aggregator.get_all_books().items()):
            bid = book.best_bid
            ask = book.best_ask
            spread = book.spread_bps

            t.add_row(
                symbol,
                ex_id,
                f"{bid.price:.2f}" if bid else "-",
                f"{ask.price:.2f}" if ask else "-",
                f"{spread:.1f}" if spread is not None else "-",
            )

        if not self._aggregator.get_all_books():
            t.add_row("Waiting for data...", "", "", "", "")

        return t

    def _build_opportunity_table(self) -> Table:
        t = Table(title="Recent Opportunities (last 10)")
        t.add_column("Strategy")
        t.add_column("Path")
        t.add_column("Gross (bps)")
        t.add_column("Fees (bps)")
        t.add_column("Net (bps)")
        t.add_column("Net ($)")

        for opp in self._recent_opportunities[-10:]:
            path = " -> ".join(
                f"{l.side.upper()} {l.symbol}@{l.exchange_id}" for l in opp.legs
            )
            style = "green" if opp.net_profit_bps > 0 else "red"
            t.add_row(
                opp.strategy,
                path,
                f"{opp.gross_profit_bps:.1f}",
                f"{opp.estimated_fees_bps:.1f}",
                f"[{style}]{opp.net_profit_bps:.1f}[/{style}]",
                f"[{style}]${opp.net_profit_usd:.4f}[/{style}]",
            )

        if not self._recent_opportunities:
            t.add_row("Scanning...", "", "", "", "", "")

        return t

    def stop(self) -> None:
        self._running = False
