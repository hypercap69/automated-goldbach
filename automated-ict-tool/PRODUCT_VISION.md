# Product Vision & Business Model

## One-Line Pitch

The first algorithmic strategy platform built on Smart Money Concepts — where the building blocks are Order Blocks, Fair Value Gaps, and liquidity sweeps, not RSI and MACD.

## The Gap in the Market

ICT/SMC is the largest retail trading methodology community. Hundreds of thousands of traders study these concepts. Yet:

- **Zero** automated strategy builders use SMC primitives
- **Zero** tools provide statistical validation of individual ICT concepts
- **Zero** platforms offer concept attribution ("which SMC element drives edge?")
- The closest tools (LuxAlgo, etc.) are **visualization overlays** — they draw boxes on charts but don't backtest, don't validate, don't optimize

ICT says he's codified his principles. He's a self-described trained systems engineer. But he sells **education**, not **tooling**. That's the gap.

## Target Users

### Primary: Practicing ICT/SMC Traders
- Have studied ICT content (YouTube, mentorships, private groups)
- Trade manually, spending hours per day on chart analysis
- Want to automate but can't code (or don't have the systems engineering skill)
- Constantly debate which concepts "work" — hungry for data

### Secondary: Quantitative Traders Curious About SMC
- Come from indicator-based or statistical background
- Have heard of ICT/SMC but find it too narrative/subjective
- Would engage if given empirical evidence and mechanical definitions

### Tertiary: Trading Educators / Signal Providers
- Teach SMC concepts to their communities
- Would use concept attribution to validate their teachings
- Would embed the tool in their offerings

## Pricing Model

| Tier | Price | Features |
|---|---|---|
| **Explorer** | $49/mo | Pre-built model library (2022 Model, Unicorn, Silver Bullet, etc.) + backtest on provided data + concept attribution reports |
| **Builder** | $99/mo | Custom strategy templates + own data upload + full robustness suite + TradingView Pine Script export |
| **Pro** | $199/mo | Everything + live execution bridge (Tradovate/IBKR) + API access + priority model requests + multi-instrument |

### Why Subscription (Not One-Time)
- Continuous data updates (new market data each month)
- Ongoing model library expansion (new ICT models as community evolves)
- Concept attribution reports refresh with new data
- Execution bridge requires ongoing maintenance
- StrategyQuant charges $1,290 one-time but that's for a desktop app — SaaS is the right model for a data-driven platform

### Revenue Projections (Conservative)
- 500 Explorer users @ $49 = $24,500/mo
- 200 Builder users @ $99 = $19,800/mo
- 50 Pro users @ $199 = $9,950/mo
- **Total: ~$54,000/mo at modest scale**
- ICT's Discord alone has 100k+ members. 750 paying users is <1% penetration.

## Positioning

### What We Are
- An empirical validation layer for Smart Money Concepts
- A strategy builder that speaks the language of market structure
- A tool that answers: "does this actually work, or am I seeing what I want to see?"

### What We Are NOT
- Not an ICT education platform (we don't teach the concepts)
- Not a signal service (we help you build and validate YOUR strategies)
- Not a black box (full transparency on every metric)

### The Intellectual Honesty Angle
The ICT community is split between true believers and skeptics. This tool serves **both**:

- **Believers** get confirmation, optimization, and automation
- **Skeptics** get honest statistical data
- **Both** pay for the subscription

A report that says "OBs with displacement > 15 points hold 67% of the time, but the IPDA 40-day lookback is statistically indistinguishable from random S/R levels" builds trust with everyone.

## Competitive Landscape (Summary)

| Tool | Why It's Not This |
|---|---|
| StrategyQuant X ($1,290) | Indicator-based genetic programming, no SMC primitives |
| TradingView + Pine Script | Charting + scripting, no automated SMC detection or attribution |
| NinjaTrader | Execution + charting, no SMC-native strategy builder |
| LuxAlgo / SMC indicators | Visual overlays only — no backtesting, no attribution, no composition |
| OrderFlowLabs | Order flow visualization, not strategy building |
| ICT's mentorship | Education, not tooling |

See `COMPETITIVE_LANDSCAPE.md` for full analysis.

## Defensibility / Moat

1. **The ontology is the moat.** Correctly encoding 25+ SMC primitives with proper multi-timeframe relationships, structural constraints, and lifecycle tracking is years of domain expertise as software. Anyone can build a backtester — nobody has built the SMC primitive library.

2. **Data flywheel.** As users run backtests, we accumulate aggregate statistics on which SMC concepts work across which instruments and timeframes. This data gets better over time and is exclusive to the platform.

3. **Community lock-in.** Once traders build and validate strategies on the platform, switching costs are high (their strategy templates, historical results, and execution configs live here).

4. **First mover in an empty space.** There is literally no competitor doing this. First credible entrant captures the narrative.

## Risks

| Risk | Mitigation |
|---|---|
| ICT community backlash ("you can't codify this") | Lead with data and intellectual honesty, not claims of superiority |
| ICT himself objects | We don't use his name or trademark. We codify *market structure mechanics*, not "ICT's method" |
| Concepts don't backtest well | That's actually valuable information — radical transparency builds trust |
| Low conversion rate | Start with free concept attribution reports to build audience before paywall |
| Technical complexity | Build incrementally — MVP is just the attribution engine, not full platform |
