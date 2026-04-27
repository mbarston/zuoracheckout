from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from arbbot.config import load_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arbbot",
        description="Crypto arbitrage detection and execution",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/default.yaml",
        help="Path to YAML config file",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Override log level",
    )

    sub = parser.add_subparsers(dest="command", help="Command to run")

    sub.add_parser("scan", help="One-shot scan for opportunities and exit")
    sub.add_parser("monitor", help="Monitor prices without executing")
    sub.add_parser("paper", help="Run with paper trading (default)")

    live_parser = sub.add_parser("live", help="Run with live trading")
    live_parser.add_argument(
        "--live-password",
        type=str,
        required=True,
        help="Password to enable live trading",
    )

    sub.add_parser("config", help="Validate and print resolved configuration")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    config = load_config(config_path)

    if args.log_level:
        config.log_level = args.log_level

    command = args.command or "paper"

    if command == "config":
        _print_config(config)
        return

    if command == "live":
        config.execution.mode = "live"
        config.execution.live_trading_password = args.live_password

    if command == "monitor":
        config.execution.mode = "paper"

    from arbbot.runner import run

    asyncio.run(run(config, mode=command))


def _print_config(config):
    from rich.console import Console
    from rich.table import Table

    console = Console()

    console.print(f"\n[bold]Execution mode:[/bold] {config.execution.mode}")
    console.print(f"[bold]Poll interval:[/bold] {config.poll_interval_seconds}s")
    console.print(f"[bold]Log level:[/bold] {config.log_level}\n")

    t = Table(title="Exchanges")
    t.add_column("ID")
    t.add_column("Type")
    t.add_column("Enabled")
    t.add_column("Sandbox")
    t.add_column("Has API Key")
    for ex in config.exchanges:
        t.add_row(ex.id, ex.type, str(ex.enabled), str(ex.sandbox), str(bool(ex.api_key)))
    console.print(t)

    t = Table(title="Pairs")
    t.add_column("Symbol")
    for p in config.pairs:
        t.add_row(p.symbol)
    console.print(t)

    t = Table(title="Strategies")
    t.add_column("Name")
    t.add_column("Enabled")
    t.add_column("Min Profit (bps)")
    t.add_column("Max Trade ($)")
    for name, s in config.strategies.items():
        t.add_row(name, str(s.enabled), str(s.min_profit_bps), str(s.max_trade_size_usd))
    console.print(t)

    t = Table(title="Risk Limits")
    t.add_column("Parameter")
    t.add_column("Value")
    t.add_row("Max position", f"${config.risk.max_position_usd:,.0f}")
    t.add_row("Max daily loss", f"${config.risk.max_daily_loss_usd:,.0f}")
    t.add_row("Max concurrent trades", str(config.risk.max_concurrent_trades))
    t.add_row("Slippage buffer", f"{config.risk.slippage_buffer_bps} bps")
    console.print(t)


if __name__ == "__main__":
    main()
