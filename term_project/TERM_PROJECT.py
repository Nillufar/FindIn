#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FIN4450 Term Project: Dynamic Portfolio Allocation Using Volatility Forecasting

Parts 1-5: Data, Model Selection, Out-of-Sample Forecasting,
Volatility-Targeting Portfolio, and Ex-Post Analysis.

Data source: Yahoo Finance, downloaded with the yfinance Python package.
  SPY  - SPDR S&P 500 ETF Trust (dividend/split adjusted close)
  SHY  - iShares 1-3 Year Treasury Bond ETF (dividend/split adjusted close)
  ^VIX - CBOE Volatility Index (close)
  CL=F - WTI crude oil front-month futures (close)

Run:  python TERM_PROJECT.py
All tables are saved to ./results and all figures to ./results/figures.
"""

import os
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import yfinance as yf

from statsmodels.tsa.stattools import adfuller, acf, pacf
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tools.sm_exceptions import ConvergenceWarning

RESULTS_DIR = "results"
FIG_DIR = os.path.join(RESULTS_DIR, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def download_close(tickers, start, end):
    """Download close prices from Yahoo Finance with retries."""
    out = {}
    for name, ticker in tickers.items():
        for attempt in range(3):
            try:
                df = yf.download(
                    ticker,
                    start=start,
                    end=end,
                    auto_adjust=True,
                    progress=False,
                    threads=False,
                    timeout=30,
                )
                if not df.empty:
                    close = df["Close"]
                    if isinstance(close, pd.DataFrame):
                        close = close.iloc[:, 0]
                    close = close.dropna()
                    if not close.empty:
                        out[name] = close
                        break
            except Exception as e:
                print(f"{name} (attempt {attempt + 1}): {e}")
            time.sleep(5)
        time.sleep(1)

    missing = [name for name in tickers if name not in out]
    if missing:
        raise RuntimeError(f"Failed to download: {missing}")
    return pd.DataFrame(out).sort_index()


# ============================================================
# PART 1: DATA COLLECTION AND PREPARATION
# ============================================================
# Today is assumed to be the last business day of August 2026.
# December 2009 data is needed to calculate January 2010 returns.
# end_date is exclusive in yfinance, so no September 2026 data enters.

start_date = "2009-12-01"
end_date = "2026-09-01"

tickers = {
    "SPY": "SPY",
    "SHY": "SHY",
    "VIX": "^VIX",
    "OIL": "CL=F",
}

prices = download_close(tickers, start_date, end_date)

# Daily returns
daily_returns = (
    prices[["SPY", "SHY"]]
    .dropna()
    .pct_change(fill_method=None)
    .dropna()
)
daily_returns = daily_returns.loc["2010-01-01":"2026-08-31"]

# Monthly realized volatility: sqrt(21) * sqrt(sum r^2 / n_t)
monthly_volatility = np.sqrt(
    21 * daily_returns.pow(2).resample("ME").mean()
)
monthly_volatility.columns = ["SPY_volatility", "SHY_volatility"]

# Monthly realized correlation
cross_product = (daily_returns["SPY"] * daily_returns["SHY"]).resample("ME").sum()
spy_squared = (daily_returns["SPY"] ** 2).resample("ME").sum()
shy_squared = (daily_returns["SHY"] ** 2).resample("ME").sum()

monthly_correlation = cross_product / np.sqrt(spy_squared * shy_squared)
monthly_correlation.name = "correlation"

# Monthly asset returns
monthly_prices = prices.resample("ME").last()
monthly_returns = monthly_prices[["SPY", "SHY"]].pct_change(fill_method=None)
monthly_returns.columns = ["SPY_return", "SHY_return"]

# Transform VIX and oil prices
log_vix = np.log(monthly_prices["VIX"])
log_vix.name = "log_VIX"

oil_returns = monthly_prices["OIL"].pct_change(fill_method=None)
oil_returns.name = "oil_return"

# Combine monthly variables
data = pd.concat(
    [monthly_returns, monthly_volatility, monthly_correlation, log_vix, oil_returns],
    axis=1,
)
data = data.loc["2010-01-01":"2026-08-31"].copy()
data["log_SPY_volatility"] = np.log(data["SPY_volatility"])

# 80/20 training / testing split
split_index = int(len(data) * 0.80)
train = data.iloc[:split_index].copy()
test = data.iloc[split_index:].copy()

print("\nMONTHLY DATASET")
print(data.head())

print("\nMISSING VALUES")
print(data.isna().sum())

print("\nTOTAL MONTHLY OBSERVATIONS")
print(len(data))

print("\nTRAINING SAMPLE")
print("Observations:", len(train))
print("Start:", train.index.min())
print("End:", train.index.max())

print("\nTESTING SAMPLE")
print("Observations:", len(test))
print("Start:", test.index.min())
print("End:", test.index.max())

data.to_csv(os.path.join(RESULTS_DIR, "part1_monthly_dataset.csv"))


# ============================================================
# PART 2: MODEL SELECTION & ESTIMATION (TRAINING SAMPLE ONLY)
# ============================================================

model_train = train.copy().asfreq("ME")
model_train["lag1_ln_VIX"] = model_train["log_VIX"].shift(1)

y_train = model_train["log_SPY_volatility"].dropna()

# Stationarity (ADF) and ACF/PACF diagnostics
adf_stat, adf_pval, _, _, adf_crit, _ = adfuller(y_train, autolag="AIC")

print("\n=== ADF Stationarity Test (Training Sample) ===")
print(f"ADF Statistic: {adf_stat:.4f} | p-value: {adf_pval:.6f}")
print("Critical Values:", {k: round(v, 4) for k, v in adf_crit.items()})

acf_vals = acf(y_train, nlags=12, fft=False)
pacf_vals = pacf(y_train, nlags=12, method="ywm")

acf_table = pd.DataFrame({
    "Lag": range(1, 13),
    "ACF": np.round(acf_vals[1:], 4),
    "PACF": np.round(pacf_vals[1:], 4),
})

print("\n=== ACF & PACF (Lags 1 to 12) ===")
print(acf_table.to_string(index=False))

# Aligned estimation sample
exog_cols_c2 = ["lag1_ln_VIX"]
valid_idx = model_train[["log_SPY_volatility"] + exog_cols_c2].dropna().index
y_fit = model_train.loc[valid_idx, "log_SPY_volatility"]
X_c2 = sm.add_constant(model_train.loc[valid_idx, exog_cols_c2])

# Grid search over ARMA(p,q)
aic_rows = []
for p in range(4):
    for q in range(4):
        if p == 0 and q == 0:
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                res = ARIMA(y_fit, order=(p, 0, q)).fit()
            aic_rows.append({
                "p": p,
                "q": q,
                "AIC": res.aic,
                "BIC": res.bic,
                "LogLik": res.llf,
                "Converged": res.mle_retvals.get("converged", False),
            })
        except Exception as e:
            print(f"ARMA({p},{q}) failed: {e}")

ic_df = pd.DataFrame(aic_rows)
ic_df = ic_df[ic_df["Converged"]].sort_values("BIC")

print("\n=== Top ARMA Candidates by BIC ===")
print(ic_df.head(8).round(4).to_string(index=False))

# Estimate the three candidate models
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    cand1_fit = ARIMA(y_fit, order=(1, 0, 1)).fit()
    cand2_fit = ARIMA(y_fit, order=(1, 0, 1), exog=X_c2, trend="n").fit()
    cand3_fit = ARIMA(y_fit, order=(2, 0, 1)).fit()

candidates = {
    "Candidate 1: ARMA(1,1)": cand1_fit,
    "Candidate 2: ARMAX(1,1) [VIX]": cand2_fit,
    "Candidate 3: ARMA(2,1)": cand3_fit,
}

summary_rows = []
for name, model in candidates.items():
    resid = model.resid.dropna()
    p, d, q = model.model.order

    lb = acorr_ljungbox(resid, lags=[6, 12], model_df=p + q, return_df=True)
    lb6 = lb.loc[6, "lb_pvalue"]
    lb12 = lb.loc[12, "lb_pvalue"]
    lb6_sq = acorr_ljungbox(resid ** 2, lags=[6], return_df=True)["lb_pvalue"].iloc[0]

    summary_rows.append({
        "Model": name,
        "Params": len(model.params),
        "LogLik": round(model.llf, 4),
        "AIC": round(model.aic, 4),
        "BIC": round(model.bic, 4),
        "Residual_Var": round(np.var(resid, ddof=1), 4),
        "LB_p(6)": round(lb6, 4),
        "LB_p(12)": round(lb12, 4),
        "LB_Sq_p(6)": round(lb6_sq, 4),
        "Converged": model.mle_retvals.get("converged", False),
    })

comparison_table = pd.DataFrame(summary_rows)

print("\n=== Candidate Model Comparison & Diagnostics ===")
print(comparison_table.to_string(index=False))

for name, model in candidates.items():
    print(f"\n--- {name} Estimation Summary ---")
    print(model.summary().tables[1])

ic_df.to_csv(os.path.join(RESULTS_DIR, "part2_arma_grid_search.csv"), index=False)
comparison_table.to_csv(os.path.join(RESULTS_DIR, "part2_candidate_comparison.csv"), index=False)


# ============================================================
# PART 3: ROLLING OUT-OF-SAMPLE VOLATILITY FORECASTING
# ============================================================

full_data = pd.concat([train, test]).sort_index().asfreq("ME")
full_data["lag1_ln_VIX"] = full_data["log_VIX"].shift(1)

window = len(train)
test_dates = test.index

model_specs = {
    "Cand1_ARMA_1_1": (1, 0, 1),
    "Cand2_ARMAX_1_1_VIX": (1, 0, 1),
    "Cand3_ARMA_2_1": (2, 0, 1),
}
EXOG_MODELS = {"Cand2_ARMAX_1_1_VIX"}


def fit_and_forecast(name, y_roll, X_roll, X_next):
    """Fit one candidate model and return (volatility forecast, converged).

    The log-volatility forecast is converted back to a volatility level with
    the lognormal bias correction exp(y_hat + 0.5 * sigma_eps^2), where
    sigma_eps^2 is the one-step forecast error variance (= residual variance).
    """
    order = model_specs[name]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if name in EXOG_MODELS:
            fitted = ARIMA(y_roll, order=order, exog=X_roll, trend="n").fit()
            prediction = fitted.get_forecast(steps=1, exog=X_next)
        else:
            fitted = ARIMA(y_roll, order=order).fit()
            prediction = fitted.get_forecast(steps=1)

    log_forecast = float(prediction.predicted_mean.iloc[0])
    forecast_variance = float(prediction.var_pred_mean.iloc[0])
    vol_forecast = np.exp(log_forecast + 0.5 * forecast_variance)
    return vol_forecast, bool(fitted.mle_retvals.get("converged", False))


forecast_rows = []
convergence_counts = {name: 0 for name in model_specs}

for i, forecast_date in enumerate(test_dates):

    # Rolling window: the previous `window` months only
    history = full_data.iloc[i:i + window].copy()
    history = history[["log_SPY_volatility", "lag1_ln_VIX"]].dropna()

    y_roll = history["log_SPY_volatility"]
    X_roll = sm.add_constant(history[["lag1_ln_VIX"]], has_constant="add")

    # Lagged VIX for the forecast month is known at the forecast origin
    X_next = pd.DataFrame(
        {"const": [1.0], "lag1_ln_VIX": [full_data.loc[forecast_date, "lag1_ln_VIX"]]},
        index=[forecast_date],
    )

    row = {
        "Date": forecast_date,
        "Actual_Volatility": full_data.loc[forecast_date, "SPY_volatility"],
    }

    for name in model_specs:
        try:
            vol_fc, converged = fit_and_forecast(name, y_roll, X_roll, X_next)
            convergence_counts[name] += int(converged)
            row[name] = vol_fc
        except Exception as e:
            print(f"{name} failed for {forecast_date}: {e}")
            row[name] = np.nan

    forecast_rows.append(row)

forecast_df = pd.DataFrame(forecast_rows).set_index("Date")

print("\n=== FIRST FIVE OUT-OF-SAMPLE FORECASTS ===")
print(forecast_df.head().round(5).to_string())

print("\n=== LAST FIVE OUT-OF-SAMPLE FORECASTS ===")
print(forecast_df.tail().round(5).to_string())

accuracy_rows = []
for name in model_specs:
    valid = forecast_df[["Actual_Volatility", name]].dropna()
    actual = valid["Actual_Volatility"]
    predicted = valid[name]
    errors = predicted - actual

    accuracy_rows.append({
        "Model": name,
        "RMSE": np.sqrt(np.mean(errors ** 2)),
        "MAE": np.mean(np.abs(errors)),
        "MAPE (%)": np.mean(np.abs(errors / actual)) * 100,
        "Mean_Bias": np.mean(errors),
        "Corr_Actual": actual.corr(predicted),
        "Converged_Fits": convergence_counts[name],
        "Valid_Forecasts": len(valid),
    })

accuracy_table = (
    pd.DataFrame(accuracy_rows).sort_values("RMSE").reset_index(drop=True)
)

print("\n=== OUT-OF-SAMPLE FORECAST ACCURACY ===")
print(accuracy_table.round(5).to_string(index=False))

best_model = accuracy_table.iloc[0]["Model"]

print("\nSELECTED FINAL MODEL FOR PART 4:")
print(best_model)

print("\nCONVERGENCE RESULTS")
for name, count in convergence_counts.items():
    print(f"{name}: {count} converged fits out of {len(test_dates)}")

forecast_df.to_csv(os.path.join(RESULTS_DIR, "part3_oos_forecasts.csv"))
accuracy_table.to_csv(os.path.join(RESULTS_DIR, "part3_forecast_accuracy.csv"), index=False)

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(forecast_df.index, forecast_df["Actual_Volatility"] * 100,
        color="black", lw=2, label="Realized SPY volatility")
for name in model_specs:
    ax.plot(forecast_df.index, forecast_df[name] * 100, lw=1.2, label=name)
ax.set_title("Part 3: One-step-ahead SPY volatility forecasts (test sample)")
ax.set_ylabel("Monthly volatility (%)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part3_forecasts_vs_actual.png"), dpi=150)
plt.close(fig)


# ============================================================
# PART 4: VOLATILITY-TARGETING PORTFOLIO (TEST SAMPLE)
# ============================================================
# SPY volatility forecast: model selected in Part 3 (rolling window).
# SHY volatility and SPY-SHY correlation forecasts: average of the
# previous 12 realized monthly values (rolling historical estimate).
# Target portfolio volatility: 3% per month.

selected_model = best_model
target_vol = 0.03
risk_free_rate = 0.0  # monthly; SHY is the "safe" asset, so excess returns use rf = 0

portfolio_df = test.copy()
portfolio_df["SPY_forecast"] = forecast_df[selected_model].reindex(test.index)
portfolio_df["SHY_forecast"] = (
    full_data["SHY_volatility"].shift(1).rolling(12).mean()
).reindex(test.index)
portfolio_df["correlation_forecast"] = (
    full_data["correlation"].shift(1).rolling(12).mean()
).reindex(test.index)

forecast_cols = ["SPY_forecast", "SHY_forecast", "correlation_forecast"]
if portfolio_df[forecast_cols].isna().any().any():
    raise ValueError("Missing portfolio volatility or correlation forecasts in Part 4.")


def portfolio_volatility(w, sigma_spy, sigma_shy, rho):
    variance = (
        w ** 2 * sigma_spy ** 2
        + (1 - w) ** 2 * sigma_shy ** 2
        + 2 * w * (1 - w) * rho * sigma_spy * sigma_shy
    )
    return np.sqrt(np.maximum(variance, 0.0))


def calculate_weight(sigma_spy, sigma_shy, rho, target):
    """Solve the portfolio-variance quadratic for the SPY weight w in [0, 1].

    a w^2 + b w + c = 0, where
      a = s1^2 + s2^2 - 2 rho s1 s2
      b = 2 rho s1 s2 - 2 s2^2
      c = s2^2 - target^2
    If no root lies in [0, 1] (e.g. the target is unreachable because SPY's
    forecast volatility is below 3%), the feasible weight whose forecast
    portfolio volatility is closest to the target is chosen (long-only,
    no leverage).
    """
    a = sigma_spy ** 2 + sigma_shy ** 2 - 2 * rho * sigma_spy * sigma_shy
    b = 2 * rho * sigma_spy * sigma_shy - 2 * sigma_shy ** 2
    c = sigma_shy ** 2 - target ** 2

    possible_weights = [0.0, 1.0]
    if a > 1e-14:
        possible_weights.append(float(np.clip(-b / (2 * a), 0.0, 1.0)))
        disc = b ** 2 - 4 * a * c
        if disc >= 0:
            sqrt_disc = np.sqrt(disc)
            for w in [(-b + sqrt_disc) / (2 * a), (-b - sqrt_disc) / (2 * a)]:
                if 0.0 <= w <= 1.0:
                    possible_weights.append(float(w))

    # Prefer the larger weight among equally close candidates (more equity
    # for the same risk), which selects the economically relevant root.
    return max(
        possible_weights,
        key=lambda w: (-round(abs(portfolio_volatility(w, sigma_spy, sigma_shy, rho) - target), 12), w),
    )


def max_drawdown(growth):
    running_peak = growth.cummax().clip(lower=1.0)
    return -(growth / running_peak - 1.0).min()


def summarize_portfolio_performance(df, strategy_map, rf=0.0):
    rows = []
    for name, (ret_col, vol_col, growth_col) in strategy_map.items():
        returns = df[ret_col]
        realized_vol = df[vol_col]
        growth = df[growth_col]

        avg_return = returns.mean()
        return_vol = returns.std(ddof=1) if len(returns) > 1 else np.nan
        sharpe = (avg_return - rf) / return_vol if return_vol and return_vol > 0 else np.nan
        n = len(returns)
        ann_return = growth.iloc[-1] ** (12 / n) - 1

        rows.append({
            "Portfolio": name,
            "Avg_Monthly_Return (%)": avg_return * 100,
            "Monthly_Return_Std (%)": return_vol * 100,
            "Avg_Realized_Vol (%)": realized_vol.mean() * 100,
            "Months_Realized_Vol_above_3%": int((realized_vol > target_vol).sum()),
            "Sharpe_Monthly": sharpe,
            "Sharpe_Annualized": sharpe * np.sqrt(12),
            "Annualized_Return (%)": ann_return * 100,
            "Max_Drawdown (%)": max_drawdown(growth) * 100,
            "Cumulative_Return (%)": (growth.iloc[-1] - 1.0) * 100,
            "Final_Value_of_$1": growth.iloc[-1],
        })
    return pd.DataFrame(rows)


def add_strategy_columns(df, weight_col="SPY_weight"):
    """Realized returns, realized volatility and growth of $1 for all strategies."""
    w = df[weight_col]
    df["Dynamic_Return"] = w * df["SPY_return"] + (1 - w) * df["SHY_return"]
    df["60_40_Return"] = 0.60 * df["SPY_return"] + 0.40 * df["SHY_return"]
    df["100_SPY_Return"] = df["SPY_return"]

    df["Dynamic_Volatility"] = portfolio_volatility(
        w, df["SPY_volatility"], df["SHY_volatility"], df["correlation"])
    df["60_40_Volatility"] = portfolio_volatility(
        0.60, df["SPY_volatility"], df["SHY_volatility"], df["correlation"])
    df["100_SPY_Volatility"] = df["SPY_volatility"]

    for s in ["Dynamic", "60_40", "100_SPY"]:
        df[f"{s}_Growth"] = (1.0 + df[f"{s}_Return"]).cumprod()
    return df


strategies = {
    "Dynamic Volatility Targeting": ("Dynamic_Return", "Dynamic_Volatility", "Dynamic_Growth"),
    "Static 60/40": ("60_40_Return", "60_40_Volatility", "60_40_Growth"),
    "100% SPY": ("100_SPY_Return", "100_SPY_Volatility", "100_SPY_Growth"),
}

portfolio_df["SPY_weight"] = portfolio_df.apply(
    lambda r: calculate_weight(r["SPY_forecast"], r["SHY_forecast"],
                               r["correlation_forecast"], target_vol),
    axis=1,
)
portfolio_df["SHY_weight"] = 1.0 - portfolio_df["SPY_weight"]
portfolio_df["Forecasted_Portfolio_Vol"] = portfolio_volatility(
    portfolio_df["SPY_weight"], portfolio_df["SPY_forecast"],
    portfolio_df["SHY_forecast"], portfolio_df["correlation_forecast"],
)
portfolio_df = add_strategy_columns(portfolio_df)

performance_table = summarize_portfolio_performance(portfolio_df, strategies, rf=risk_free_rate)

# Volatility-targeting accuracy: how close did realized vol come to 3%?
targeting_table = pd.DataFrame({
    "Portfolio": list(strategies.keys()),
    "Mean_Abs_Dev_from_Target (%)": [
        (portfolio_df[v] - target_vol).abs().mean() * 100 for _, v, _ in strategies.values()
    ],
    "RMSE_vs_Target (%)": [
        np.sqrt(((portfolio_df[v] - target_vol) ** 2).mean()) * 100 for _, v, _ in strategies.values()
    ],
    "Std_of_Realized_Vol (%)": [
        portfolio_df[v].std() * 100 for _, v, _ in strategies.values()
    ],
})

print("\n=== SELECTED MODEL FOR PART 4 ===")
print(selected_model)

print("\n=== AVERAGE PORTFOLIO ALLOCATION ===")
print(f"Average SPY Weight: {portfolio_df['SPY_weight'].mean():.2%}")
print(f"Average SHY Weight: {portfolio_df['SHY_weight'].mean():.2%}")
print(f"Min / Max SPY Weight: {portfolio_df['SPY_weight'].min():.2%} / "
      f"{portfolio_df['SPY_weight'].max():.2%}")
print(f"Months fully in SPY (target unreachable): {(portfolio_df['SPY_weight'] >= 0.9999).sum()}")

print("\n=== DYNAMIC PORTFOLIO VOLATILITY ===")
print(f"Target Volatility: {target_vol:.2%}")
print(f"Average Forecasted Volatility: {portfolio_df['Forecasted_Portfolio_Vol'].mean():.2%}")
print(f"Average Realized Volatility: {portfolio_df['Dynamic_Volatility'].mean():.2%}")

print("\n=== VOLATILITY TARGETING ACCURACY (Realized vs 3% Target) ===")
print(targeting_table.round(4).to_string(index=False))

print("\n=== PORTFOLIO PERFORMANCE COMPARISON (TEST SAMPLE) ===")
print(performance_table.round(4).to_string(index=False))

print("\n=== TOTAL MONTHLY PORTFOLIO OBSERVATIONS ===")
print(len(portfolio_df))

# Recommendation logic: risk-adjusted performance + risk control
dyn = performance_table.set_index("Portfolio").loc["Dynamic Volatility Targeting"]
b6040 = performance_table.set_index("Portfolio").loc["Static 60/40"]
spy = performance_table.set_index("Portfolio").loc["100% SPY"]

print("\n=== PART 4 RECOMMENDATION SUMMARY ===")
print(f"Sharpe (annualized): Dynamic {dyn['Sharpe_Annualized']:.3f} | "
      f"60/40 {b6040['Sharpe_Annualized']:.3f} | SPY {spy['Sharpe_Annualized']:.3f}")
print(f"Max drawdown: Dynamic {dyn['Max_Drawdown (%)']:.2f}% | "
      f"60/40 {b6040['Max_Drawdown (%)']:.2f}% | SPY {spy['Max_Drawdown (%)']:.2f}%")
print(f"Final value of $1: Dynamic {dyn['Final_Value_of_$1']:.4f} | "
      f"60/40 {b6040['Final_Value_of_$1']:.4f} | SPY {spy['Final_Value_of_$1']:.4f}")
if dyn["Sharpe_Annualized"] >= b6040["Sharpe_Annualized"]:
    print("-> Volatility targeting delivered a Sharpe ratio at least as high as 60/40.")
else:
    print("-> Volatility targeting delivered a LOWER Sharpe ratio than 60/40.")

# Allocation for September 2026 (the live recommendation as of end-Aug 2026)
last_window = full_data.iloc[-window:][["log_SPY_volatility", "lag1_ln_VIX"]].dropna()
sep_date = full_data.index[-1] + pd.offsets.MonthEnd(1)
X_sep = pd.DataFrame({"const": [1.0], "lag1_ln_VIX": [full_data["log_VIX"].iloc[-1]]},
                     index=[sep_date])
sep_spy_fc, _ = fit_and_forecast(
    selected_model,
    last_window["log_SPY_volatility"],
    sm.add_constant(last_window[["lag1_ln_VIX"]], has_constant="add"),
    X_sep,
)
sep_shy_fc = full_data["SHY_volatility"].iloc[-12:].mean()
sep_rho_fc = full_data["correlation"].iloc[-12:].mean()
sep_w = calculate_weight(sep_spy_fc, sep_shy_fc, sep_rho_fc, target_vol)
print("\n=== RECOMMENDED ALLOCATION FOR SEPTEMBER 2026 (as of 31-Aug-2026) ===")
print(f"SPY vol forecast: {sep_spy_fc:.4%} | SHY vol forecast: {sep_shy_fc:.4%} | "
      f"rho forecast: {sep_rho_fc:.4f}")
print(f"SPY weight: {sep_w:.2%} | SHY weight: {1 - sep_w:.2%}")

portfolio_df.to_csv(os.path.join(RESULTS_DIR, "part4_portfolio_monthly.csv"))
performance_table.to_csv(os.path.join(RESULTS_DIR, "part4_performance.csv"), index=False)
targeting_table.to_csv(os.path.join(RESULTS_DIR, "part4_targeting_accuracy.csv"), index=False)

# ---- Part 4 figures ----
colors = {"Dynamic": "#1f77b4", "60_40": "#ff7f0e", "100_SPY": "#2ca02c"}
labels = {"Dynamic": "Dynamic vol targeting", "60_40": "Static 60/40", "100_SPY": "100% SPY"}

fig, ax = plt.subplots(figsize=(10, 5))
for s in ["Dynamic", "60_40", "100_SPY"]:
    ax.plot(portfolio_df.index, portfolio_df[f"{s}_Growth"], color=colors[s], label=labels[s], lw=1.8)
ax.axhline(1.0, color="grey", lw=0.8, ls="--")
ax.set_title("Part 4: Growth of $1 over the test period")
ax.set_ylabel("Portfolio value ($)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part4_growth_of_1.png"), dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 5))
for s in ["Dynamic", "60_40", "100_SPY"]:
    ax.plot(portfolio_df.index, portfolio_df[f"{s}_Volatility"] * 100, color=colors[s], label=labels[s], lw=1.5)
ax.axhline(target_vol * 100, color="red", ls="--", lw=1.2, label="3% target")
ax.set_title("Part 4: Realized monthly portfolio volatility vs. 3% target")
ax.set_ylabel("Monthly volatility (%)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part4_realized_volatility.png"), dpi=150)
plt.close(fig)

fig, ax1 = plt.subplots(figsize=(10, 5))
ax1.stackplot(portfolio_df.index, portfolio_df["SPY_weight"] * 100, portfolio_df["SHY_weight"] * 100,
              labels=["SPY weight", "SHY weight"], colors=["#1f77b4", "#c7c7c7"], alpha=0.8)
ax1.set_ylabel("Weight (%)")
ax1.set_ylim(0, 100)
ax2 = ax1.twinx()
ax2.plot(portfolio_df.index, portfolio_df["SPY_forecast"] * 100, color="black", lw=1.4, label="SPY vol forecast")
ax2.set_ylabel("SPY volatility forecast (%)")
h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="lower left")
ax1.set_title("Part 4: Dynamic allocation and SPY volatility forecast")
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part4_weights.png"), dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 5))
for s in ["Dynamic", "60_40", "100_SPY"]:
    g = portfolio_df[f"{s}_Growth"]
    dd = (g / g.cummax().clip(lower=1.0) - 1) * 100
    ax.plot(portfolio_df.index, dd, color=colors[s], label=labels[s], lw=1.5)
ax.set_title("Part 4: Drawdowns over the test period")
ax.set_ylabel("Drawdown (%)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part4_drawdowns.png"), dpi=150)
plt.close(fig)


# ============================================================
# PART 5: EX-POST ANALYSIS (SEPTEMBER - NOVEMBER 2026)
# ============================================================
# Today is now the end of November 2026. The new data is downloaded and
# kept in SEPARATE variables (expost_*) so nothing from Sep-Nov 2026 was
# used in Parts 1-4. Each month is forecast using only information up to
# the end of the previous month, and the realized month is then appended
# to the history before the next forecast (rolling, same window length).

expost_start = "2026-08-01"   # August prices needed for September returns
expost_end = "2026-12-01"     # exclusive -> data through 30-Nov-2026

expost_tickers = {"SPY": "SPY", "SHY": "SHY", "VIX": "^VIX"}
expost_prices = download_close(expost_tickers, expost_start, expost_end)

print("\n=== EX-POST DATA OBSERVATIONS ===")
print(expost_prices.loc["2026-09-01":].count())
print("Start:", expost_prices.index.min(), "| End:", expost_prices.index.max())

expost_daily_returns = (
    expost_prices[["SPY", "SHY"]].dropna().pct_change(fill_method=None).dropna()
).loc["2026-09-01":"2026-11-30"]

expost_volatility = np.sqrt(21 * expost_daily_returns.pow(2).resample("ME").mean())
expost_volatility.columns = ["SPY_volatility", "SHY_volatility"]

cp = (expost_daily_returns["SPY"] * expost_daily_returns["SHY"]).resample("ME").sum()
s1 = expost_daily_returns["SPY"].pow(2).resample("ME").sum()
s2 = expost_daily_returns["SHY"].pow(2).resample("ME").sum()
expost_correlation = (cp / np.sqrt(s1 * s2)).rename("correlation")

expost_monthly_prices = expost_prices.resample("ME").last()
expost_returns = expost_monthly_prices[["SPY", "SHY"]].pct_change(fill_method=None)
expost_returns.columns = ["SPY_return", "SHY_return"]
expost_log_vix = np.log(expost_monthly_prices["VIX"]).rename("log_VIX")

expost_cols = ["SPY_return", "SHY_return", "SPY_volatility", "SHY_volatility",
               "correlation", "log_VIX", "log_SPY_volatility"]

expost_data = pd.concat(
    [expost_returns, expost_volatility, expost_correlation, expost_log_vix], axis=1
).loc["2026-09-01":"2026-11-30"].copy()
expost_data["log_SPY_volatility"] = np.log(expost_data["SPY_volatility"])
expost_data = expost_data[expost_cols]

if len(expost_data) != 3 or expost_data.isna().any().any():
    raise ValueError(f"Incomplete ex-post dataset ({len(expost_data)} months).")

print("\n=== EX-POST REALIZED MONTHLY DATA ===")
print(expost_data.round(5).to_string())

expost_history = full_data[expost_cols].copy()
expost_rows = []

for forecast_date in expost_data.index:
    history = expost_history.copy()
    history["lag1_ln_VIX"] = history["log_VIX"].shift(1)
    rolling_history = history.tail(window).dropna(subset=["log_SPY_volatility", "lag1_ln_VIX"])

    y_roll = rolling_history["log_SPY_volatility"]
    X_roll = sm.add_constant(rolling_history[["lag1_ln_VIX"]], has_constant="add")
    X_next = pd.DataFrame(
        {"const": [1.0], "lag1_ln_VIX": [history["log_VIX"].iloc[-1]]},
        index=[forecast_date],
    )

    spy_forecast, converged = fit_and_forecast(selected_model, y_roll, X_roll, X_next)
    shy_forecast = history["SHY_volatility"].tail(12).mean()
    rho_forecast = history["correlation"].tail(12).mean()

    spy_weight = calculate_weight(spy_forecast, shy_forecast, rho_forecast, target_vol)

    actual = expost_data.loc[forecast_date]
    expost_rows.append({
        "Date": forecast_date,
        "SPY_Forecast": spy_forecast,
        "SPY_Actual_Volatility": actual["SPY_volatility"],
        "SHY_Forecast": shy_forecast,
        "SHY_Actual_Volatility": actual["SHY_volatility"],
        "Correlation_Forecast": rho_forecast,
        "Correlation_Actual": actual["correlation"],
        "SPY_weight": spy_weight,
        "SHY_weight": 1.0 - spy_weight,
        "Forecasted_Portfolio_Vol": portfolio_volatility(spy_weight, spy_forecast, shy_forecast, rho_forecast),
        "SPY_return": actual["SPY_return"],
        "SHY_return": actual["SHY_return"],
        "SPY_volatility": actual["SPY_volatility"],
        "SHY_volatility": actual["SHY_volatility"],
        "correlation": actual["correlation"],
        "Converged": converged,
    })

    # Month is now realized -> add it to the information set
    expost_history = pd.concat([expost_history, expost_data.loc[[forecast_date]]])

expost_results = pd.DataFrame(expost_rows).set_index("Date")
expost_results = add_strategy_columns(expost_results)

errors = expost_results["SPY_Forecast"] - expost_results["SPY_Actual_Volatility"]
expost_accuracy = pd.DataFrame([{
    "Model": selected_model,
    "RMSE": np.sqrt(np.mean(errors ** 2)),
    "MAE": np.mean(np.abs(errors)),
    "MAPE (%)": np.mean(np.abs(errors / expost_results["SPY_Actual_Volatility"])) * 100,
    "Mean_Bias": errors.mean(),
}])

expost_performance = summarize_portfolio_performance(expost_results, strategies, rf=risk_free_rate)

print("\n=== EX-POST MONTHLY FORECASTS AND ALLOCATIONS ===")
print(expost_results[[
    "SPY_Forecast", "SPY_Actual_Volatility", "SHY_Forecast", "SHY_Actual_Volatility",
    "Correlation_Forecast", "Correlation_Actual", "SPY_weight", "SHY_weight", "Converged",
]].round(5).to_string())

print("\n=== EX-POST REALIZED RETURNS AND VOLATILITY ===")
print(expost_results[[
    "Forecasted_Portfolio_Vol", "Dynamic_Volatility", "60_40_Volatility", "100_SPY_Volatility",
    "Dynamic_Return", "60_40_Return", "100_SPY_Return",
    "Dynamic_Growth", "60_40_Growth", "100_SPY_Growth",
]].round(5).to_string())

print("\n=== EX-POST FORECAST ACCURACY (SPY volatility) ===")
print(expost_accuracy.round(5).to_string(index=False))
print("Test-sample (Part 3) accuracy of the same model for comparison:")
print(accuracy_table[accuracy_table["Model"] == selected_model].round(5).to_string(index=False))

print("\n=== EX-POST VOLATILITY TARGETING ===")
print(f"Target Volatility: {target_vol:.2%}")
print(f"Average Forecasted Volatility: {expost_results['Forecasted_Portfolio_Vol'].mean():.2%}")
print(f"Average Realized Volatility: {expost_results['Dynamic_Volatility'].mean():.2%}")

print("\n=== EX-POST PORTFOLIO PERFORMANCE (Sep-Nov 2026) ===")
print("Note: with only 3 monthly observations, Sharpe ratios and return std are")
print("statistically unreliable; focus on returns, realized vol, and drawdown.")
print(expost_performance.round(4).to_string(index=False))

expost_results.to_csv(os.path.join(RESULTS_DIR, "part5_expost_monthly.csv"))
expost_performance.to_csv(os.path.join(RESULTS_DIR, "part5_expost_performance.csv"), index=False)
expost_accuracy.to_csv(os.path.join(RESULTS_DIR, "part5_expost_forecast_accuracy.csv"), index=False)

# ---- Part 5 figures ----
months = expost_results.index.strftime("%b %Y")
x = np.arange(len(months))

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
axes[0].bar(x - 0.2, expost_results["SPY_Forecast"] * 100, 0.4, label="Forecast")
axes[0].bar(x + 0.2, expost_results["SPY_Actual_Volatility"] * 100, 0.4, label="Realized")
axes[0].set_xticks(x, months)
axes[0].set_ylabel("Monthly volatility (%)")
axes[0].set_title("SPY volatility: forecast vs realized")
axes[0].legend()
axes[0].grid(alpha=0.3, axis="y")

w = 0.27
for k, s in enumerate(["Dynamic", "60_40", "100_SPY"]):
    axes[1].bar(x + (k - 1) * w, expost_results[f"{s}_Volatility"] * 100, w, color=colors[s], label=labels[s])
axes[1].axhline(target_vol * 100, color="red", ls="--", lw=1.2, label="3% target")
axes[1].set_xticks(x, months)
axes[1].set_ylabel("Monthly volatility (%)")
axes[1].set_title("Realized portfolio volatility")
axes[1].legend(fontsize=8)
axes[1].grid(alpha=0.3, axis="y")
fig.suptitle("Part 5: Ex-post analysis (Sep-Nov 2026)")
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part5_volatility.png"), dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 4.5))
plot_idx = [expost_results.index[0] - pd.offsets.MonthEnd(1)] + list(expost_results.index)
for s in ["Dynamic", "60_40", "100_SPY"]:
    ax.plot(plot_idx, [1.0] + list(expost_results[f"{s}_Growth"]), marker="o",
            color=colors[s], label=labels[s], lw=1.8)
ax.axhline(1.0, color="grey", lw=0.8, ls="--")
ax.set_title("Part 5: Growth of $1 (end-Aug to end-Nov 2026)")
ax.set_ylabel("Portfolio value ($)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "part5_growth_of_1.png"), dpi=150)
plt.close(fig)

print(f"\nAll tables saved to ./{RESULTS_DIR} and figures to ./{FIG_DIR}")
