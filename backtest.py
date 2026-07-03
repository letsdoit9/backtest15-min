"""
BACKTEST
========
Purane dino ka data lekar dekhta hai ki agar screener us din chal raha hota,
to kya signal aata, aur us signal ka ACTUAL result kya hua (poore din ke data
se pata karke).

Ye evaluate_stock() (screener.py wala) hi use karta hai - koi logic duplicate
nahi kiya. Isliye agar tum future me screener.py ke scoring rules badloge,
backtest.py automatically wahi naye rules use karega.

------------------------------------------------------------------------
UPSTOX DATA LIMIT - IMPORTANT
------------------------------------------------------------------------
Upstox ki V3 historical candle API (jo upstox_client.py already use kar raha
hai) me minute/hour level data January 2022 se available hai (Upstox ki
official docs ke hisaab se, July 2026 tak). Matlab:
  - FROM_DATE ko 2022-01-01 se pehle mat rakhna, warna un dino ka data khali
    aayega aur wo din automatically skip ho jaayenge.
  - NSE holidays / weekends pe bhi data khali aata hai - ye bhi automatically
    skip ho jaate hai, error nahi aata.
Agar Upstox future me ye limit badle, to bas neeche FROM_DATE update kar dena -
baaki code ko kuch change karne ki zarurat nahi.

------------------------------------------------------------------------
KAISE CHALAYE
------------------------------------------------------------------------
1. Neeche "SETTINGS" section me FROM_DATE aur TO_DATE apni marzi se set karo
   (format: "YYYY-MM-DD").
2. .env file me UPSTOX_ACCESS_TOKEN set hona chahiye (jaisa main.py ke liye
   bhi hai).
3. Terminal me chalao:
       python backtest.py
4. Ye har trading din, har watchlist stock ke liye data fetch karega, screener
   logic chalayega, aur result "output/backtest_results.csv" me save karega.
5. Ye kaafi API calls lagayega (dates x stocks), isliye time lagega - terminal
   me progress dikhta rahega. Beech me rok bhi sakte ho (Ctrl+C) - jo tak ho
   chuka wo CSV me already save hai (kyunki ye row-by-row likhta hai, sab
   khatam hone ka wait nahi karta).
"""

import os
import time
from datetime import datetime

import pandas as pd

import config
from upstox_client import get_historical_candles
from screener import evaluate_stock

# ---------------------------------------------------------
# SETTINGS - yaha apni marzi se badlo
# ---------------------------------------------------------
FROM_DATE = "2026-01-01"     # backtest kaha se shuru ho (YYYY-MM-DD). 2022-01-01 se pehle mat rakhna.
TO_DATE = "2026-07-01"       # backtest kaha tak (YYYY-MM-DD). Aaj se aage mat rakhna.

OUTPUT_CSV = "output/backtest_results.csv"

API_CALL_DELAY_SECONDS = 0.4   # har API call ke baad chota gap (rate limit se bachne ke liye)

# Breakout ke baad "successful" maana jaaye ke liye price ko breakout level se
# kam se kam kitna % aur aage jaana chahiye
SUCCESS_MOVE_PCT = 1.0


def get_trading_days(from_date: str, to_date: str):
    """Weekdays (Mon-Fri) ki list deta hai. NSE holidays automatically data-empty
    ki wajah se skip ho jaayenge, unhe yaha filter karne ki zarurat nahi."""
    days = pd.bdate_range(start=from_date, end=to_date)
    return [d.strftime("%Y-%m-%d") for d in days]


def determine_actual_result(df: pd.DataFrame, check_idx: int, direction: str,
                             range_high: float, range_low: float) -> dict:
    """
    Breakout candle ke baad wale candles dekh ke pata lagata hai actual me
    kya hua:
      - "Successful Bull/Bear Breakout": price breakout ke direction me
        range high/low se SUCCESS_MOVE_PCT% aur aage chala gaya
      - "Fake Breakout": price wapas opening range ke andar aa gaya
      - "Range": din khatam ho gaya, na target hit hua na wapas range me aaya

    Jo bhi PEHLE (time me) hota hai wahi final result maana jaata hai.
    """
    remaining = df.iloc[check_idx:]  # breakout candle se lekar din ke end tak

    if direction == "BULLISH":
        target = range_high * (1 + SUCCESS_MOVE_PCT / 100)
    else:
        target = range_low * (1 - SUCCESS_MOVE_PCT / 100)

    for _, candle in remaining.iterrows():
        if direction == "BULLISH":
            if candle["high"] >= target:
                return {"actual_result": "Successful Bull Breakout",
                        "outcome_time": str(candle["timestamp"])}
            if candle["low"] <= range_low:
                return {"actual_result": "Fake Breakout",
                        "outcome_time": str(candle["timestamp"])}
        else:
            if candle["low"] <= target:
                return {"actual_result": "Successful Bear Breakout",
                        "outcome_time": str(candle["timestamp"])}
            if candle["high"] >= range_high:
                return {"actual_result": "Fake Breakout",
                        "outcome_time": str(candle["timestamp"])}

    return {"actual_result": "Range", "outcome_time": None}


def run_backtest():
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    trading_days = get_trading_days(FROM_DATE, TO_DATE)
    symbols = list(config.WATCHLIST.items())

    total_calls = len(trading_days) * len(symbols)
    done_calls = 0
    rows_written = 0
    skipped = 0

    file_exists = os.path.isfile(OUTPUT_CSV)
    header_written = file_exists and os.path.getsize(OUTPUT_CSV) > 0

    print(f"Backtest shuru: {FROM_DATE} se {TO_DATE} tak, {len(symbols)} stocks, "
          f"{len(trading_days)} trading days (~{total_calls} API calls hongi).\n")

    for day_i, date_str in enumerate(trading_days, start=1):
        for sym_i, (symbol, instrument_key) in enumerate(symbols, start=1):
            done_calls += 1
            print(f"[{done_calls}/{total_calls}] Day {day_i}/{len(trading_days)} "
                  f"({date_str})  Stock {sym_i}/{len(symbols)} ({symbol})", end="  ")

            try:
                df = get_historical_candles(
                    instrument_key,
                    unit=config.CANDLE_INTERVAL_UNIT,
                    interval=config.CANDLE_INTERVAL_VALUE,
                    to_date=date_str,
                    from_date=date_str,
                )
            except Exception as e:
                print(f"⚠️ data fetch fail, skip ({e})")
                skipped += 1
                time.sleep(API_CALL_DELAY_SECONDS)
                continue

            if df is None or df.empty:
                print("— data nahi mila (holiday/weekend ho sakta hai), skip")
                skipped += 1
                time.sleep(API_CALL_DELAY_SECONDS)
                continue

            try:
                result = evaluate_stock(symbol, df)
            except Exception as e:
                print(f"⚠️ evaluate_stock error, skip ({e})")
                skipped += 1
                time.sleep(API_CALL_DELAY_SECONDS)
                continue

            if result["status"] == "NOT_READY":
                # Din ka data itna incomplete hai ki opening range/breakout candle
                # nikal hi nahi payi - is din ka koi matlab nahi, skip.
                print("— NOT_READY (incomplete data), skip")
                skipped += 1
                time.sleep(API_CALL_DELAY_SECONDS)
                continue

            result["symbol"] = symbol
            result["date"] = date_str
            result["actual_result"] = None
            result["outcome_time"] = None

            if result["status"] == "BREAKOUT":
                check_idx = config.BREAKOUT_CHECK_CANDLE_INDEX
                outcome = determine_actual_result(
                    df, check_idx, result["signal"],
                    result["range_high"], result["range_low"],
                )
                result["actual_result"] = outcome["actual_result"]
                result["outcome_time"] = outcome["outcome_time"]
                print(f"✅ BREAKOUT {result['signal']} -> {outcome['actual_result']}")
            else:
                print(f"— {result['status']}")

            row_df = pd.DataFrame([result])
            row_df.to_csv(OUTPUT_CSV, mode="a", header=not header_written, index=False)
            header_written = True
            rows_written += 1

            time.sleep(API_CALL_DELAY_SECONDS)

    print("\n" + "=" * 60)
    print(f"✅ Backtest khatam. {rows_written} rows likhi gayi, {skipped} din/stock skip hue.")
    print(f"Result yaha save hai: {OUTPUT_CSV}")
    print("=" * 60)


if __name__ == "__main__":
    run_backtest()
