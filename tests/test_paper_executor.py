from __future__ import annotations

import tempfile
import time
from decimal import Decimal
from pathlib import Path

import pytest

from arbbot.execution.paper import PaperTradingExecutor
from arbbot.models import ArbitrageOpportunity, TradeLeg


@pytest.fixture
def paper_executor(tmp_path):
    return PaperTradingExecutor(log_path=tmp_path / "trades.jsonl")


@pytest.mark.asyncio
async def test_paper_execute(paper_executor):
    now = time.time()
    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(
            TradeLeg("binance", "ETH/USDT", "buy", Decimal("2000"), Decimal("0.5")),
            TradeLeg("kraken", "ETH/USDT", "sell", Decimal("2005"), Decimal("0.5")),
        ),
        gross_profit_bps=Decimal("25"),
        estimated_fees_bps=Decimal("20"),
        estimated_slippage_bps=Decimal("2"),
        net_profit_bps=Decimal("3"),
        net_profit_usd=Decimal("0.03"),
        confidence=0.8,
        detected_at=now,
        expires_at=now + 5,
    )

    results = await paper_executor.execute(opp)
    assert len(results) == 2
    assert all(r.is_paper for r in results)
    assert all(r.status == "simulated" for r in results)
    assert paper_executor.trade_count == 1


@pytest.mark.asyncio
async def test_paper_pnl_tracking(paper_executor):
    now = time.time()
    for i in range(3):
        opp = ArbitrageOpportunity(
            strategy="cex_to_cex",
            legs=(
                TradeLeg("binance", "ETH/USDT", "buy", Decimal("2000"), Decimal("0.1")),
                TradeLeg("kraken", "ETH/USDT", "sell", Decimal("2001"), Decimal("0.1")),
            ),
            gross_profit_bps=Decimal("5"),
            estimated_fees_bps=Decimal("2"),
            estimated_slippage_bps=Decimal("1"),
            net_profit_bps=Decimal("2"),
            net_profit_usd=Decimal("0.04"),
            confidence=0.5,
            detected_at=now,
            expires_at=now + 5,
        )
        await paper_executor.execute(opp)

    assert paper_executor.trade_count == 3
    assert paper_executor.total_pnl == Decimal("0.12")


@pytest.mark.asyncio
async def test_paper_log_file(tmp_path):
    log_path = tmp_path / "trades.jsonl"
    executor = PaperTradingExecutor(log_path=log_path)

    now = time.time()
    opp = ArbitrageOpportunity(
        strategy="test",
        legs=(
            TradeLeg("binance", "ETH/USDT", "buy", Decimal("2000"), Decimal("0.1")),
        ),
        gross_profit_bps=Decimal("5"),
        estimated_fees_bps=Decimal("2"),
        estimated_slippage_bps=Decimal("1"),
        net_profit_bps=Decimal("2"),
        net_profit_usd=Decimal("0.02"),
        confidence=0.5,
        detected_at=now,
        expires_at=now + 5,
    )
    await executor.execute(opp)

    assert log_path.exists()
    content = log_path.read_text()
    assert "test" in content
    assert "binance" in content
