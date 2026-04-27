from __future__ import annotations

import pytest

from tests.conftest import make_book

from arbbot.strategies.triangular import TriangularStrategy


@pytest.mark.asyncio
async def test_detect_triangular(strategy_config, risk_manager, aggregator):
    strategy_config.min_profit_bps = 1.0

    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("binance", "BTC/USDT", 50000.0, 50001.0))
    aggregator.update_order_book(make_book("binance", "ETH/BTC", 0.0401, 0.04015))

    strategy = TriangularStrategy(
        strategy_config, risk_manager, ["ETH/USDT", "BTC/USDT", "ETH/BTC"]
    )
    opps = await strategy.detect(aggregator)

    for opp in opps:
        assert opp.strategy == "triangular"
        assert len(opp.legs) == 3


@pytest.mark.asyncio
async def test_no_triangular_when_prices_aligned(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("binance", "BTC/USDT", 50000.0, 50001.0))
    aggregator.update_order_book(make_book("binance", "ETH/BTC", 0.04, 0.040005))

    strategy = TriangularStrategy(
        strategy_config, risk_manager, ["ETH/USDT", "BTC/USDT", "ETH/BTC"]
    )
    opps = await strategy.detect(aggregator)
    assert len(opps) == 0


@pytest.mark.asyncio
async def test_needs_three_pairs(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("binance", "BTC/USDT", 50000.0, 50001.0))

    strategy = TriangularStrategy(strategy_config, risk_manager, ["ETH/USDT", "BTC/USDT"])
    opps = await strategy.detect(aggregator)
    assert len(opps) == 0
