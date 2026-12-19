# Inventory: crash-house-regime-analysis

Cloned to `D:\Crash Bot\crash-house-regime-analysis` (fresh clone, 255 objects, 26.18 MiB).

## What it is
Python pipeline (uv/pip, pytest) that pulls crash-game events from a ClickHouse DB (`xbet`), infers table roles by schema introspection, builds a canonical round-level dataset, and runs a statistical audit of house/system PnL regimes, 2x boundary bias, time-of-day effects, hidden switching (HMM), changepoints, KL drift, recovery cycles — all compared against shuffled null baselines. Explicitly NOT a prediction model (though a Phase-3 walk-forward ML validation was later added).

## Top-level tree
- `.env.example`, `.gitignore`, `config.example.toml`, `pyproject.toml`, `README.md`
- `app/` — 30 Python modules (db, introspection, extract, canonical_rounds, cleaning, feature_engineering, house_pnl, boundary_2x, time_of_day, regimes, hmm_analysis, changepoints, drift, conditional_tests, null_model, backtest, advanced_analytics, phase3_validation, plots, report, main, ...)
- `tests/` — test_advanced_analytics.py, test_phase3_validation.py, test_pipeline.py, test_round_pipeline.py
- `outputs/` — committed analysis results (CSV/JSON/MD/PNG)

## Data window & run snapshot
- DB: `xbet`; window 2026-03-27 → 2026-03-31 (latest round ts 2026-03-30 16:33 UTC)
- Canonical rounds: 13,406 (report.md) / 13,394 (README snapshot); Phase-3 evaluated rows: 23,316 (includes both `xbet` and `unknown` platform rows)

## Key findings (outputs/report.md)
- P(multiplier < 2) = 0.5137; 2x near-boundary density (1.8–2.2) = 0.1007
- Final cumulative system PnL = -1,255,332,445,964.44; max drawdown = -1,256,302,566,975.88
- Loss periods = 2, recovery periods = 1; mean reversion best uplift vs shuffle = 0.1204
- HMM: 4-state model selected (house-friendly / player-friendly / neutral-noisy)
- Phase-3 walk-forward (10 folds, targets next_ge_2 / next_lt_1_5 / next_lt_2 / next_system_profit): all judged `no_usable_predictive_edge` (best ROC AUC ~0.503–0.512, i.e. ≈ coin flip)

## Raw round data usable by other tools
1. `outputs/canonical/canonical_rounds.csv` — 37.6 MB, 23,318 lines (~23,316 data rows + header). Richest per-round dataset. Key columns: `round_id, round_ts_utc, multiplier, platform, total_bet_amount, total_cashout_amount, system_pnl_round, system_pnl_source, total_player_profit, invalid_multiplier_flag, outlier_multiplier_flag, missing_amounts_flag, join_quality_flag` plus ~100 audit/provenance columns.
2. `outputs/features/canonical_rounds.csv` — 1.3 MB, slim per-round table: `platform, round_id, ts_utc, multiplier, raw_source_file, timestamp_column_used, multiplier_column_used, round_id_column_used, ts_local`. Platform values include `xbet` and `unknown` (rows sourced from CSV dumps like `evt_onregistration_fs_202603300032.csv`).
3. `outputs/features/house_pnl_rounds.csv` — 4.2 MB per-round house PnL series.
4. `outputs/phase3/predictions_oos.csv` — out-of-sample ML predictions per round.
5. `outputs/manifest.json` / `outputs/manifest.csv` — inventory of source CSV files (names, row counts, columns) used to build the `unknown`-platform rounds.

## Results/summary outputs (selected)
- `outputs/report.md`, `outputs/report/*.md` (canonical build, advanced analytics, clickhouse data, phase3 walk-forward, schema mapping)
- `outputs/analytics/*.csv` (hidden_states, transition_matrix, significance_results, streak_vs_null, drift, recovery, time_of_day, etc.)
- `outputs/features/*.csv` (regime_segments, markov_transitions, changepoints, house_* files)
- `outputs/backtest/` (backtest_summary.csv, equity_curve.csv, real_bet_risk_summary.csv)
- `outputs/phase3/` (model_scores.csv, baseline_scores.csv, calibration_summary.csv, feature_importance.csv, leakage_audit.md)
- `outputs/plots/*.png` (~30 charts)
- `outputs/periods/` (risk_periods.csv, house_loss_periods.csv, house_recovery_periods.csv, current_risk_summary.json)
- `outputs/validation/` (join_audit.csv, profits_validation.csv)

## Notes
- Raw ClickHouse DB is not in the repo; only derived outputs are committed. Parquet files are gitignored.
- No seed/provably-fair seed data found (no client-seed/server-seed columns observed).