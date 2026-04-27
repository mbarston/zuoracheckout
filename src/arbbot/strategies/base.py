from __future__ import annotations

from abc import ABC, abstractmethod

from arbbot.config import StrategyConfig
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import ArbitrageOpportunity
from arbbot.risk.manager import RiskManager


class ArbitrageStrategy(ABC):

    def __init__(self, config: StrategyConfig, risk_manager: RiskManager) -> None:
        self.config = config
        self.risk_manager = risk_manager

    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def detect(self, aggregator: PriceFeedAggregator) -> list[ArbitrageOpportunity]: ...

    def filter_profitable(
        self, opportunities: list[ArbitrageOpportunity]
    ) -> list[ArbitrageOpportunity]:
        min_bps = self.config.min_profit_bps
        return [o for o in opportunities if float(o.net_profit_bps) >= min_bps]
