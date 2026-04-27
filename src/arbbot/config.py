from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, model_validator


class ExchangeConfig(BaseModel):
    id: str
    type: Literal["cex", "dex"]
    enabled: bool = True
    api_key: str = ""
    api_secret: str = ""
    password: str = ""
    sandbox: bool = True
    rate_limit_override: int | None = None
    extra: dict = {}

    @model_validator(mode="after")
    def load_secrets_from_env(self) -> "ExchangeConfig":
        prefix = f"ARBBOT_{self.id.upper()}"
        if not self.api_key:
            self.api_key = os.environ.get(f"{prefix}_API_KEY", "")
        if not self.api_secret:
            self.api_secret = os.environ.get(f"{prefix}_API_SECRET", "")
        if not self.password:
            self.password = os.environ.get(f"{prefix}_PASSWORD", "")
        return self


class DexConfig(BaseModel):
    rpc_url: str = ""
    chain_id: int = 1
    private_key: str = ""
    max_gas_price_gwei: float = 50.0

    @model_validator(mode="after")
    def load_secrets_from_env(self) -> "DexConfig":
        if not self.rpc_url:
            self.rpc_url = os.environ.get("ARBBOT_RPC_URL", "")
        if not self.private_key:
            self.private_key = os.environ.get("ARBBOT_PRIVATE_KEY", "")
        return self


class PairConfig(BaseModel):
    base: str
    quote: str

    @property
    def symbol(self) -> str:
        return f"{self.base}/{self.quote}"


class StrategyConfig(BaseModel):
    enabled: bool = True
    min_profit_bps: float = 5.0
    max_trade_size_usd: float = 1000.0
    cooldown_seconds: float = 1.0


class RiskConfig(BaseModel):
    max_position_usd: float = 5000.0
    max_daily_loss_usd: float = 100.0
    max_concurrent_trades: int = 3
    slippage_buffer_bps: float = 5.0


class ExecutionConfig(BaseModel):
    mode: Literal["paper", "live"] = "paper"
    require_confirmation: bool = True
    live_trading_password: str = ""


class AppConfig(BaseModel):
    exchanges: list[ExchangeConfig]
    dex: DexConfig = DexConfig()
    pairs: list[PairConfig]
    strategies: dict[str, StrategyConfig]
    risk: RiskConfig = RiskConfig()
    execution: ExecutionConfig = ExecutionConfig()
    poll_interval_seconds: float = 2.0
    log_level: str = "INFO"


def load_config(path: str | Path) -> AppConfig:
    path = Path(path)
    with open(path) as f:
        raw = yaml.safe_load(f)
    return AppConfig(**raw)
