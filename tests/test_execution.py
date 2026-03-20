from __future__ import annotations

from src.execution import OrderRequest, PaperExecutionAdapter, RiskConfig


def test_paper_adapter_respects_max_position_size() -> None:
    adapter = PaperExecutionAdapter(RiskConfig(max_position_size=1))
    event = adapter.submit_order(
        OrderRequest(
            timestamp="2026-03-12T00:00:00Z",
            symbol="NQ",
            side="buy",
            quantity=2,
            price=100.0,
            stop_price=95.0,
            target_price=110.0,
        )
    )
    assert event.event_type == "rejected"
    assert event.reason == "max_position_size_exceeded"


def test_paper_adapter_kill_switch_blocks_orders() -> None:
    adapter = PaperExecutionAdapter(RiskConfig(kill_switch=True))
    event = adapter.submit_order(
        OrderRequest(
            timestamp="2026-03-12T00:00:00Z",
            symbol="NQ",
            side="sell",
            quantity=1,
            price=100.0,
            stop_price=105.0,
            target_price=90.0,
        )
    )
    assert event.event_type == "rejected"
    assert event.reason == "kill_switch_enabled"
