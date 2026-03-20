"""Broker-agnostic paper execution interface and risk controls."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Protocol

import pandas as pd


@dataclass
class OrderRequest:
    timestamp: str
    symbol: str
    side: str
    quantity: int
    price: float
    stop_price: float
    target_price: float


@dataclass
class ExecutionEvent:
    timestamp: str
    event_type: str
    symbol: str
    side: str
    quantity: int
    price: float
    reason: str


@dataclass
class RiskConfig:
    max_position_size: int = 2
    max_daily_loss: float = 500.0
    kill_switch: bool = False


class ExecutionAdapter(Protocol):
    def submit_order(self, order: OrderRequest) -> ExecutionEvent:
        ...


class PaperExecutionAdapter:
    """Simple deterministic paper adapter with hard risk checks."""

    def __init__(self, risk: RiskConfig = RiskConfig()):
        self.risk = risk
        self.position_size = 0
        self.realized_pnl = 0.0
        self.events: list[ExecutionEvent] = []

    def _record(self, event: ExecutionEvent) -> ExecutionEvent:
        self.events.append(event)
        return event

    def submit_order(self, order: OrderRequest) -> ExecutionEvent:
        ts = order.timestamp or datetime.utcnow().isoformat() + "Z"

        if self.risk.kill_switch:
            return self._record(
                ExecutionEvent(
                    timestamp=ts,
                    event_type="rejected",
                    symbol=order.symbol,
                    side=order.side,
                    quantity=order.quantity,
                    price=order.price,
                    reason="kill_switch_enabled",
                )
            )

        if abs(order.quantity) > self.risk.max_position_size:
            return self._record(
                ExecutionEvent(
                    timestamp=ts,
                    event_type="rejected",
                    symbol=order.symbol,
                    side=order.side,
                    quantity=order.quantity,
                    price=order.price,
                    reason="max_position_size_exceeded",
                )
            )

        if self.realized_pnl <= -self.risk.max_daily_loss:
            return self._record(
                ExecutionEvent(
                    timestamp=ts,
                    event_type="rejected",
                    symbol=order.symbol,
                    side=order.side,
                    quantity=order.quantity,
                    price=order.price,
                    reason="max_daily_loss_reached",
                )
            )

        signed_qty = order.quantity if order.side == "buy" else -order.quantity
        self.position_size += signed_qty

        event = ExecutionEvent(
            timestamp=ts,
            event_type="filled",
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            price=order.price,
            reason="paper_fill",
        )
        return self._record(event)

    def apply_realized_pnl(self, pnl: float) -> None:
        self.realized_pnl += pnl

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(e) for e in self.events])


def write_execution_audit(output_dir: str, adapter: PaperExecutionAdapter) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    adapter.to_frame().to_csv(out / "paper_orders.csv", index=False)
