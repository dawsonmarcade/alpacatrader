import os
from datetime import datetime, timedelta, timezone

import pandas as pd
from dotenv import load_dotenv, find_dotenv


from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce


from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

load_dotenv()

dot_env_path = find_dotenv()
print("Found .env at:", dot_env_path if dot_env_path else "Not Found")

loaded = load_dotenv(dot_env_path)
print("load_dotenv result:", loaded)


# Check if keys exist
print("Key present:", bool(os.getenv("ALPACA_API_KEY")))
print("Secret present:", bool(os.getenv("ALPACA_API_SECRET")))



API_KEY = os.getenv("ALPACA_API_KEY")
SECRET_KEY = os.getenv("ALPACA_API_SECRET") 



SYMBOL = "SPY"
USD_TO_USE = 200
FAST = 10
SLOW = 30

#Paper trading client

trading = TradingClient(API_KEY, SECRET_KEY, paper=True)

#Market data client
data_client = StockHistoricalDataClient(API_KEY, SECRET_KEY)

def get_daily_bars(symbol: str, days: int = 120)-> pd.DataFrame:
    end = datetime.now(timezone.utc) - timedelta(minutes=15) #to ensure we get the latest completed bar
    start = end - timedelta(days = days)
    req = StockBarsRequest(
        symbol_or_symbols = [symbol],
        timeframe = TimeFrame.Day,
        start = start,
        end = end
    )
    bars = data_client.get_stock_bars(req).df
    #multi - index (symbol, timestamp) -> keep just one symbol
    bars = bars.reset_index()
    bars = bars[bars['symbol'] == symbol].set_index("timestamp").sort_index()
    return bars

def sma(series: pd.Series, n:int) -> pd.Series:
    return series.rolling(n).mean()

def get_position_qty(symbol:str) -> float:
    try:
        pos = trading.get_open_position(symbol)
        return float(pos.qty)
    except Exception as e:
        return 0.0
    
def submit_market_order(symbol:str, qty:float, side:OrderSide):
    order = MarketOrderRequest(
        symbol = symbol,
        qty = qty,
        side = side,
        time_in_force = TimeInForce.Day
    )
    return trading.submit_order(order)

def main():
    acct = trading.get_account()
    cash = float(acct.cash)
    print(f"Cash:{cash:.2f}, Equity:{acct.equity}, Buying Power:{acct.buying_power}")

    bars = get_daily_bars(SYMBOL, 200)
    close = bars["close"]

    fast_ma = sma(close, FAST)
    slow_ma = sma(close, SLOW)

    #latest values
    last_close = float(close.iloc[-1])
    f = float(fast_ma.iloc[-1])
    s = float(slow_ma.iloc[-1])

    pos_qty = get_position_qty(SYMBOL)
    print(f"{SYMBOL} close = {last_close:.2f}," 
          f"fastMA = {f:.2f},"
         f"slowMA = {s:.2f}," 
         f"position = {pos_qty}")

          #simple logic:
          # - buy if fastMA > slowMA and you hold none
          # - sell if FastMA < slow MA and you hold some
    if pd.isna(f) or pd.isna(s):
        print("Not enough data to compute MAs")
        return
    if f > s and pos_qty == 0: 
        # position sizing: use min(USD_TO_USE, available cash) and convert to shares
        dollars = min (USD_TO_USE, cash)
        qty = int(dollars // last_close)
        if qty <= 0:
            print("Not enough cash to buy any shares")
            return
        print(f"BUY {qty} {SYMBOL}")
        submit_market_order(SYMBOL, qty, OrderSide.BUY)

    elif f < s and pos_qty > 0:
        qty = int(pos_qty)
        print(f"SELL {qty} {SYMBOL}")
        submit_market_order(SYMBOL, qty, OrderSide.SELL)

    else:
        print("No trading signal.")

if __name__ == "__main__":    
    main()

