from __future__ import annotations

import pytest

from tests.conftest import make_book

from arbbot.strategies.cex_to_cex import CexToCexStrategy


@pytest.mark.asyncio
async def test_detect_opportunity(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("kraken", "ETH/USDT", 2030.0, 2031.0))

    strategy = CexToCexStrategy(strategy_config, risk_manager, ["ETH/USDT"])
    opps = await strategy.detect(aggregator)

    profitable = [o for o in opps if o.gross_profit_bps > 0]
    assert len(profitable) >= 1

    best = max(profitable, key=lambda o: o.gross_profit_bps)
    assert best.legs[0].side == "buy"
    assert best.legs[1].side == "sell"


@pytest.mark.asyncio
async def test_no_opportunity_when_prices_equal(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("kraken", "ETH/USDT", 2000.0, 2001.0))

    strategy = CexToCexStrategy(strategy_config, risk_manager, ["ETH/USDT"])
    opps = await strategy.detect(aggregator)

    assert len(opps) == 0


@pytest.mark.asyncio
async def test_single_exchange_no_opportunity(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))

    strategy = CexToCexStrategy(strategy_config, risk_manager, ["ETH/USDT"])
    opps = await strategy.detect(aggregator)
    assert len(opps) == 0


@pytest.mark.asyncio
async def test_multiple_symbols(strategy_config, risk_manager, aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("kraken", "ETH/USDT", 2010.0, 2011.0))
    aggregator.update_order_book(make_book("binance", "BTC/USDT", 50000.0, 50001.0))
    aggregator.update_order_book(make_book("kraken", "BTC/USDT", 50010.0, 50011.0))

    strategy = CexToCexStrategy(strategy_config, risk_manager, ["ETH/USDT", "BTC/USDT"])
    opps = await strategy.detect(aggregator)

    symbols = {opp.legs[0].symbol for opp in opps}
    assert len(symbols) >= 1
