from __future__ import annotations

import time
from decimal import Decimal

from arbbot.models import ArbitrageOpportunity, TradeLeg, TradeResult
from arbbot.risk.manager import RiskManager
from tests.conftest import make_book


def test_check_limits_ok(risk_manager):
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
        detected_at=time.time(),
        expires_at=time.time() + 5,
    )
    allowed, reason = risk_manager.check_limits(opp)
    assert allowed is True


def test_check_limits_too_large(risk_config, risk_manager):
    risk_config.max_position_usd = 100.0
    rm = RiskManager(risk_config)

    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(
            TradeLeg("binance", "ETH/USDT", "buy", Decimal("2000"), Decimal("1")),
            TradeLeg("kraken", "ETH/USDT", "sell", Decimal("2005"), Decimal("1")),
        ),
        gross_profit_bps=Decimal("25"),
        estimated_fees_bps=Decimal("20"),
        estimated_slippage_bps=Decimal("2"),
        net_profit_bps=Decimal("3"),
        net_profit_usd=Decimal("0.06"),
        confidence=0.8,
        detected_at=time.time(),
        expires_at=time.time() + 5,
    )
    allowed, reason = rm.check_limits(opp)
    assert allowed is False
    assert "max position" in reason.lower()


def test_daily_loss_limit(risk_config):
    risk_config.max_daily_loss_usd = 10.0
    rm = RiskManager(risk_config)

    result = TradeResult(
        opportunity_id="abc",
        leg_index=0,
        exchange_id="binance",
        order_id="123",
        status="filled",
        fill_price=Decimal("100"),
        fill_quantity=Decimal("1"),
        fee_paid=Decimal("0.1"),
        timestamp=time.time(),
        is_paper=True,
    )
    rm.record_trade(result, Decimal("-15"))

    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(
            TradeLeg("binance", "ETH/USDT", "buy", Decimal("100"), Decimal("0.1")),
        ),
        gross_profit_bps=Decimal("10"),
        estimated_fees_bps=Decimal("5"),
        estimated_slippage_bps=Decimal("2"),
        net_profit_bps=Decimal("3"),
        net_profit_usd=Decimal("0.03"),
        confidence=0.8,
        detected_at=time.time(),
        expires_at=time.time() + 5,
    )
    allowed, reason = rm.check_limits(opp)
    assert allowed is False
    assert "daily loss" in reason.lower()


def test_slippage_estimation(risk_manager):
    book = make_book("binance", "ETH/USDT", 2000.0, 2001.0, quantity=1.0, depth=5)
    slippage = risk_manager.estimate_slippage_bps(book, "buy", Decimal("3"))
    assert slippage >= Decimal("0")


def test_concurrent_trade_limit(risk_config):
    risk_config.max_concurrent_trades = 1
    rm = RiskManager(risk_config)

    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(TradeLeg("binance", "ETH/USDT", "buy", Decimal("100"), Decimal("0.1")),),
        gross_profit_bps=Decimal("10"),
        estimated_fees_bps=Decimal("5"),
        estimated_slippage_bps=Decimal("2"),
        net_profit_bps=Decimal("3"),
        net_profit_usd=Decimal("0.03"),
        confidence=0.8,
        detected_at=time.time(),
        expires_at=time.time() + 5,
    )

    rm.on_trade_started()
    allowed, reason = rm.check_limits(opp)
    assert allowed is False
    assert "concurrent" in reason.lower()
