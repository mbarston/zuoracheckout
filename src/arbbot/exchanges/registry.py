from __future__ import annotations

import asyncio
import logging

from arbbot.config import AppConfig, DexConfig, ExchangeConfig
from arbbot.exchanges.base import ExchangeAdapter
from arbbot.exchanges.cex_adapter import CexAdapter
from arbbot.exchanges.dex_adapter import DexAdapter

logger = logging.getLogger(__name__)


class ExchangeRegistry:

    @staticmethod
    def create(config: ExchangeConfig, dex_config: DexConfig | None = None) -> ExchangeAdapter:
        if config.type == "cex":
            return CexAdapter(config)
        if config.type == "dex":
            if dex_config is None:
                raise ValueError("DexConfig required for DEX exchanges")
            return DexAdapter(config, dex_config)
        raise ValueError(f"Unknown exchange type: {config.type}")

    async def initialize_all(self, app_config: AppConfig) -> dict[str, ExchangeAdapter]:
        adapters: dict[str, ExchangeAdapter] = {}
        enabled = [e for e in app_config.exchanges if e.enabled]

        async def _init(cfg: ExchangeConfig) -> tuple[str, ExchangeAdapter] | None:
            try:
                adapter = self.create(cfg, app_config.dex if cfg.type == "dex" else None)
                await adapter.connect()
                logger.info("Connected to %s (%s)", cfg.id, cfg.type)
                return cfg.id, adapter
            except Exception as exc:
                logger.warning("Failed to connect to %s: %s", cfg.id, exc)
                return None

        results = await asyncio.gather(*[_init(cfg) for cfg in enabled])
        for result in results:
            if result:
                adapters[result[0]] = result[1]

        if not adapters:
            raise RuntimeError("No exchanges connected successfully")

        logger.info("Connected to %d exchange(s): %s", len(adapters), list(adapters.keys()))
        return adapters
