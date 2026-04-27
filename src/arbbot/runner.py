from __future__ import annotations

import asyncio
import logging
import signal

from arbbot.config import AppConfig
from arbbot.execution.engine import ExecutionEngine
from arbbot.exchanges.registry import ExchangeRegistry
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.feeds.cex_feed import CexPriceFeed
from arbbot.feeds.dex_feed import DexPriceFeed
from arbbot.monitoring.dashboard import Dashboard
from arbbot.monitoring.logger import setup_logging
from arbbot.risk.manager import RiskManager
from arbbot.strategies import (
    CexToCexStrategy,
    DexToCexStrategy,
    DexToDexStrategy,
    TriangularStrategy,
)
from arbbot.strategies.base import ArbitrageStrategy

logger = logging.getLogger(__name__)


async def run(config: AppConfig, mode: str = "paper") -> None:
    setup_logging(config.log_level)

    logger.info("Starting arbbot in %s mode", mode)

    registry = ExchangeRegistry()
    exchanges = await registry.initialize_all(config)

    symbols = [p.symbol for p in config.pairs]

    aggregator = PriceFeedAggregator()

    cex_feed = CexPriceFeed(exchanges, symbols, config.poll_interval_seconds)
    dex_feed = DexPriceFeed(exchanges, symbols, config.poll_interval_seconds * 2)

    risk_manager = RiskManager(config.risk)

    strategies = _build_strategies(config, risk_manager, symbols)
    logger.info("Active strategies: %s", [s.name for s in strategies])

    engine = None
    if mode != "monitor":
        engine = ExecutionEngine(config.execution, risk_manager, exchanges)

    dashboard = Dashboard(aggregator, risk_manager)

    shutdown = asyncio.Event()

    def _signal_handler():
        logger.info("Shutting down...")
        shutdown.set()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass

    try:
        if mode == "scan":
            await _scan_once(cex_feed, aggregator, strategies, engine, dashboard)
        else:
            await _run_loop(
                cex_feed, dex_feed, aggregator, strategies, engine, dashboard, config, shutdown
            )
    finally:
        cex_feed.stop()
        dex_feed.stop()
        dashboard.stop()
        for adapter in exchanges.values():
            try:
                await adapter.disconnect()
            except Exception:
                pass
        logger.info("Shutdown complete")


async def _scan_once(cex_feed, aggregator, strategies, engine, dashboard):
    logger.info("Running one-shot scan...")
    count = await cex_feed.poll_once(aggregator)
    logger.info("Fetched %d order books", count)

    all_opps = []
    for strategy in strategies:
        opps = await strategy.detect(aggregator)
        all_opps.extend(opps)

    if not all_opps:
        logger.info("No arbitrage opportunities found")
        return

    all_opps.sort(key=lambda o: o.net_profit_bps, reverse=True)
    logger.info("Found %d opportunities:", len(all_opps))

    for opp in all_opps:
        path = " -> ".join(f"{l.side} {l.symbol}@{l.exchange_id}" for l in opp.legs)
        logger.info(
            "  [%s] %s | Gross: %.1f bps | Net: %.1f bps ($%.4f)",
            opp.strategy,
            path,
            opp.gross_profit_bps,
            opp.net_profit_bps,
            opp.net_profit_usd,
        )
        dashboard.record_opportunity(opp)

        if engine and opp.is_profitable:
            await engine.execute(opp)


async def _run_loop(cex_feed, dex_feed, aggregator, strategies, engine, dashboard, config, shutdown):
    async def _feed_task():
        await cex_feed.run(aggregator)

    async def _dex_feed_task():
        has_dex = any(
            e.type == "dex" and e.enabled for e in config.exchanges
        )
        if has_dex:
            await dex_feed.run(aggregator)

    async def _detection_task():
        await asyncio.sleep(config.poll_interval_seconds * 2)
        while not shutdown.is_set():
            for strategy in strategies:
                try:
                    opps = await strategy.detect(aggregator)
                    for opp in opps:
                        dashboard.record_opportunity(opp)
                        if engine and opp.is_profitable:
                            await engine.execute(opp)
                except Exception as exc:
                    logger.error("Strategy %s error: %s", strategy.name, exc)
            await asyncio.sleep(config.poll_interval_seconds)

    async def _dashboard_task():
        await dashboard.run()

    tasks = [
        asyncio.create_task(_feed_task()),
        asyncio.create_task(_dex_feed_task()),
        asyncio.create_task(_detection_task()),
        asyncio.create_task(_dashboard_task()),
    ]

    await shutdown.wait()

    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


def _build_strategies(
    config: AppConfig, risk_manager: RiskManager, symbols: list[str]
) -> list[ArbitrageStrategy]:
    strategies: list[ArbitrageStrategy] = []

    strat_configs = config.strategies

    if "cex_to_cex" in strat_configs and strat_configs["cex_to_cex"].enabled:
        strategies.append(CexToCexStrategy(strat_configs["cex_to_cex"], risk_manager, symbols))

    if "triangular" in strat_configs and strat_configs["triangular"].enabled:
        strategies.append(TriangularStrategy(strat_configs["triangular"], risk_manager, symbols))

    if "dex_to_dex" in strat_configs and strat_configs["dex_to_dex"].enabled:
        strategies.append(DexToDexStrategy(strat_configs["dex_to_dex"], risk_manager, symbols))

    if "dex_to_cex" in strat_configs and strat_configs["dex_to_cex"].enabled:
        strategies.append(DexToCexStrategy(strat_configs["dex_to_cex"], risk_manager, symbols))

    return strategies
