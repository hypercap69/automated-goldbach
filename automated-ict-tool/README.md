# Automated ICT Tool — SMC Strategy Engine

> "StrategyQuant builds strategies from indicators. We build strategies from market structure."

## What This Is

A subscription SaaS product that gives ICT/Smart Money Concepts traders something they've never had: an **automated strategy builder and statistical validation engine** that speaks their language.

Every existing algo trading platform (StrategyQuant, NinjaTrader, etc.) uses traditional technical indicators (RSI, MACD, moving averages) as building blocks. This platform uses **market structure primitives** — Order Blocks, Fair Value Gaps, liquidity sweeps, displacement, kill zones, BOS/CHoCH — as composable, backtestable units.

## The Problem

ICT/SMC traders currently:
- Manually identify structures on charts (hours per day)
- Manually check confluence across timeframes
- Have no way to statistically validate which concepts actually work
- Cannot backtest their models systematically
- Debate endlessly about which concepts have edge — with zero data

## The Solution

A platform that lets SMC traders:
1. **Select** from a library of 25+ SMC primitives (OB, FVG, BOS, CHoCH, sweeps, kill zones, etc.)
2. **Compose** them into strategy templates with multi-timeframe rules
3. **Backtest** against real market data with realistic execution modeling
4. **Validate** via walk-forward, Monte Carlo, and out-of-sample testing
5. **See concept attribution** — which SMC element contributes what % to the edge
6. **Execute** via broker integration (Tradovate, IBKR) or export (TradingView Pine Script)

## Why Now / Why Us

- 18 months deep study of ICT content across all mentorship eras (2016, 2022, 2024)
- Working codebase (`automated-goldbach`) with FVG, OB, RB, time-based filtering already built
- DevOps/platform engineering background to build production-grade SaaS
- ICT himself confirms the concepts are codifiable ("trained systems engineer")
- Nobody else is brave enough to touch this — the intersection of ICT domain knowledge + systems engineering + product thinking is extremely rare

## Directory Structure

```
automated-ict-tool/
├── README.md                          # This file
├── PRODUCT_VISION.md                  # Business model, pricing, positioning
├── ARCHITECTURE.md                    # System design, layers, tech stack
├── SMC_PRIMITIVES.md                  # Full spec of every SMC building block
├── CODIFICATION_ANALYSIS.md           # What's easy/medium/hard to formalize
├── MVP_ROADMAP.md                     # Phased build plan
├── COMPETITIVE_LANDSCAPE.md           # What exists, why it's not this
├── REUSABLE_FROM_GOLDBACH.md          # What carries over from automated-goldbach
└── ML_STRATEGY.md                     # ML/RL approach — what to use, where, and why
```

## Relationship to automated-goldbach

`automated-goldbach` is the personal trading system (Goldbach time theory + SMC confluence on NQ). This tool generalizes that work into a product. The Goldbach system becomes:
- Dogfood / proof of concept for the platform
- A premium proprietary model within the model library
- Demonstration of what the platform can do

## Key Documents

| Start here | When |
|---|---|
| `PRODUCT_VISION.md` | Understanding the business case |
| `SMC_PRIMITIVES.md` | Understanding what gets codified |
| `ARCHITECTURE.md` | Understanding how it's built |
| `CODIFICATION_ANALYSIS.md` | Understanding difficulty and approach |
| `MVP_ROADMAP.md` | Understanding what to build first |
| `ML_STRATEGY.md` | Understanding the ML/RL approach and boundaries |
