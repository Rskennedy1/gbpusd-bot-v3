import os
import time
import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from flask import Flask
import threading
app = Flask("bot")
@app.route("/")
def home():
    return "Bot GBPUSD en ligne"
def run_web():
    port = int(os.getenv("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg})

def get_data():
    df = yf.download("GBPUSD=X", interval="1h", period="5d", progress=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    return df

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def round_level(price, step=0.0020):
    return round(price / step) * step

def analyse():
    df = get_data()
    close = df['Close']
    high = df['High']
    low = df['Low']
    price = float(close.iloc[-1])
    ema20 = close.ewm(span=20).mean().iloc[-1]
    ema50 = close.ewm(span=50).mean().iloc[-1]
    if price < ema20 and ema20 < ema50:
        tendance = "BAISSIERE"
    elif price > ema20:
        tendance = "HAUSSIERE"
    else:
        tendance = "NEUTRE"
    rsi_val = rsi(close).iloc[-1]
    macd = close.ewm(span=12).mean() - close.ewm(span=26).mean()
    macd_signal = macd.ewm(span=9).mean()
    macd_val = macd.iloc[-1] - macd_signal.iloc[-1]
    votes_sell = 0
    if tendance == "BAISSIERE":
        votes_sell += 13
    if rsi_val < 55:
        votes_sell += 5
    if macd_val < 0:
        votes_sell += 5
    last_high = float(high.tail(30).max())
    last_low = float(low.tail(30).min())
    prev_high = float(high.tail(60).head(30).max())
    prev_low = float(low.tail(60).head(30).min())
    resistance = round_level(max(last_high, prev_high))
    support = round_level(min(last_low, prev_low))
    if resistance <= price:
        resistance = round_level(price + 0.0020)
    if support >= price:
        support = round_level(price - 0.0040)
    entry = resistance
    sl = round(entry + 0.0040, 4)
    tp = round(support, 4)
    if tp >= entry:
        tp = round(entry - 0.0080, 4)
    pullback = abs(price - resistance) < 0.0015
    now = datetime.now().strftime("%H:%M")
    if tendance == "BAISSIERE" and pullback and votes_sell >= 20:
        msg = f"ALERTE H1 GBPUSD - {now}\nPrix: {price:.4f}\nTendance: {tendance} - SELL\nPullback sur resistance {entry:.4f} (auto)\nRSI: {rsi_val:.1f} | Votes SELL: {votes_sell}\nSupport auto: {support:.4f}\nPLAN:\nEntree: {entry:.4f}\nSL: {sl:.4f} (40 pips)\nTP: {tp:.4f} (80 pips)\nRatio 1:2\nFermeture 20h00 Mada"
        send_telegram(msg)
        print("Alerte envoyee")
    else:
        print(f"{now} - Prix {price:.4f} - Tendance {tendance} - Res {resistance:.4f} Sup {support:.4f} - Pas de signal")

def bot_loop():
    send_telegram("Bot GBPUSD demarre")
    while True:
        try:
            analyse()
        except Exception as e:
            print(f"Erreur: {e}")
        time.sleep(3600)
threading.Thread(target=bot_loop, daemon=True).start()
threading.Thread(target=run_web, daemon=True).start()
while True:
    time.sleep(3600)
