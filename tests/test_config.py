from __future__ import annotations

import tempfile
from pathlib import Path

import yaml

from arbbot.config import AppConfig, load_config


def test_load_default_config():
    config = load_config("config/default.yaml")
    assert isinstance(config, AppConfig)
    assert len(config.exchanges) == 3
    assert config.execution.mode == "paper"
    assert len(config.pairs) == 3


def test_config_exchange_ids():
    config = load_config("config/default.yaml")
    ids = [e.id for e in config.exchanges]
    assert "binance" in ids
    assert "kraken" in ids
    assert "coinbase" in ids


def test_config_strategies():
    config = load_config("config/default.yaml")
    assert "cex_to_cex" in config.strategies
    assert "triangular" in config.strategies
    assert config.strategies["cex_to_cex"].enabled is True
    assert config.strategies["dex_to_dex"].enabled is False


def test_config_pairs():
    config = load_config("config/default.yaml")
    symbols = [p.symbol for p in config.pairs]
    assert "ETH/USDT" in symbols
    assert "BTC/USDT" in symbols
    assert "ETH/BTC" in symbols


def test_config_risk_defaults():
    config = load_config("config/default.yaml")
    assert config.risk.max_position_usd == 5000.0
    assert config.risk.max_daily_loss_usd == 100.0


def test_load_custom_config():
    data = {
        "exchanges": [
            {"id": "binance", "type": "cex", "enabled": True},
        ],
        "pairs": [{"base": "ETH", "quote": "USDT"}],
        "strategies": {
            "cex_to_cex": {"enabled": True, "min_profit_bps": 10.0},
        },
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(data, f)
        path = f.name

    config = load_config(path)
    assert len(config.exchanges) == 1
    assert config.strategies["cex_to_cex"].min_profit_bps == 10.0
    Path(path).unlink()
