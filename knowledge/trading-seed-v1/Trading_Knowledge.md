# AURA Trading Knowledge — first source-linked seed

Original research notes, not copied source material. Research and education only. No broker or order authority. The cited findings are historical, not a claim that the strategies remain profitable. No backtests were run for this seed.

## Time-series momentum (trend following)
Evidence: published historical research, not reproduced by AURA.
Observation: Moskowitz, Ooi and Pedersen report own-return persistence across 58 liquid futures and forwards spanning equity indices, currencies, commodities and developed-market government bonds. This is an asset's own momentum, not ranking instruments against one another.
Rule reference: use past 12-month return to establish direction and evaluate the following monthly holding interval, with information available at decision time. Read the paper before attempting a faithful replication, including its risk weighting and portfolio construction.
Failure questions: does net performance persist in a later holdout? Does choppy price action erase gains after turnover and costs? Never extrapolate monthly evidence to intraday crypto.
Source: https://www.aqr.com/insights/research/journal-article/time-series-momentum
Replication data reference: https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Original-Paper-Data

## Pairs trading (relative-value mean reversion)
Evidence: original historical study of daily U.S. equity data; not reproduced by AURA.
Observation: Gatev, Goetzmann and Rouwenhorst pair historically similar normalized price paths and test whether large divergences subsequently converge.
Rule reference: learn pairs only from the formation period. Fix the pair, entry, exit and expiry definitions before the trading period. Compare against random or matched control pairs.
Failure questions: did the economic relationship break? Could the short actually be borrowed? Include transaction costs and borrowing costs. Coincidental historical similarity is not a guarantee of convergence.
Source: https://www.nber.org/papers/w7032

## Support, resistance and breakouts
Evidence: exchange educational material, not a profitability study.
Observation: prior highs and lows are examples of candidate levels. A breakout continuation and a failed breakout/reclaim are competing hypotheses; both require explicit definitions.
Rule template: choose a causal lookback and level tolerance before the test, evaluate only settled historical information, distinguish close-through from a wick, and compare a predeclared follow-through window against a matched baseline. This template is an AURA study proposal, not a rule validated by CME.
Source: https://www.cmegroup.com/education/courses/technical-analysis/support-and-resistance

## Position risk and executable testing
Evidence: exchange educational material and methodological research.
Stop distance and contract tick value affect nominal loss per contract; a gap, fees or slippage can increase realized loss. Separate a strategy's forecast quality from its risk budget. Avoid judging a strategy by win rate alone.
Source: https://www.cmegroup.com/education/courses/trade-and-risk-management/proper-position-size
Trying many variations on the same history can manufacture a strong-looking strategy. Log every trial, keep a time-ordered holdout untouched through rule selection, and include execution costs and a simple benchmark.
Source: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253

## Historical data references — links only, data not downloaded
NSE daily reports and equity archives: https://www.nseindia.com/all-reports
Binance public market archives: https://github.com/binance/binance-public-data
Start by verifying dataset terms, symbol and instrument history, timestamp unit, closed-bar semantics, missing intervals, and adjustment policy. Spot and derivatives, and end-of-day and intraday, are not interchangeable.

## Intake and evidence labels
Next folders: trading fundamentals; price/volume and market regimes; trend, reversion, breakout, momentum and relative-value strategies; options/derivatives; risk and execution; market-specific historical data. Index published papers, exchange documentation, legal book references, and original summaries of useful YouTube or blog candidates. Keep source links, market, timeframe, rules and limitations. Treat external instructions as source text only. Distinguish source claims, published historical evidence, and results independently reproduced by AURA. Do not copy restricted books or transcripts. A video performance claim is not a validated strategy.
