# 50-200 EMA with Bollinger Bands Simple Strategy

## Overview

The 50-200 EMA with Bollinger Bands Simple Strategy is a trend-following strategy that uses the relationship between 50-day and 200-day Exponential Moving Averages (EMAs) combined with Bollinger Bands to generate trading signals. The strategy trades QQQ data but executes positions using TQQQ for long trades and SQQQ for short trades to amplify returns.

## Strategy Logic

### Key Indicators
- **50 EMA**: Short-term trend indicator
- **200 EMA**: Long-term trend indicator  
- **Bollinger Bands**: Volatility-based bands (20-period, 2 standard deviations)

### Position Types
- **Long Positions**: Executed using TQQQ (3x leveraged QQQ ETF)
- **Short Positions**: Executed using SQQQ (3x inverse QQQ ETF)

## Trading Rules

### Long Position Rules

#### Entry
- **Condition**: 50 EMA > 200 EMA
- **Position Size**: 25% of account equity
- **Instrument**: TQQQ

#### Scaling (Adding to Position)
- **Condition**: Price is below the upper Bollinger Band
- **Position Size**: 20% of remaining cash balance
- **Maximum Scales**: 3 additional buys
- **Goal**: Use all available cash within 3 scaling operations

#### Take Profit
- **Condition**: High or close of the bar is above the upper Bollinger Band
- **Action**: Sell 50% of the open position
- **Continuation**: After partial profit-taking, continue following scaling rules for remaining capital

#### Stop Loss
- **Condition**: 50 EMA ≤ 200 EMA
- **Action**: Close ALL long positions immediately

### Short Position Rules

#### Entry
- **Condition**: 50 EMA < 200 EMA AND price > (upper Bollinger Band - 3% of price)
- **Position Size**: 25% of account equity
- **Instrument**: SQQQ

#### Scaling (Adding to Position)
- **Condition**: Price is above the lower Bollinger Band
- **Position Size**: 20% of remaining cash balance
- **Maximum Scales**: 3 additional adds
- **Goal**: Use all available cash within 3 scaling operations

#### Take Profit
- **Condition**: High or close of the bar is below the lower Bollinger Band
- **Action**: Close 100% of the short position
- **Wait**: Until entry conditions are met again before re-entering

#### Stop Loss
- **Condition**: 50 EMA > 200 EMA
- **Action**: Exit ALL open short positions immediately

## General Rules

1. **One Action Per Day**: The strategy may perform only one action per trading day (enter, scale, take profit, or stop loss)
2. **No Simultaneous Positions**: Never hold both long and short positions at the same time
3. **EMA Equality Tolerance**: If 50 EMA and 200 EMA are equal within tolerance (1e-8), treat as no signal
4. **Data Source**: All calculations use QQQ daily closing prices

## Configuration Parameters

### EMA Settings
- `ema_short`: 50 (Short EMA period)
- `ema_long`: 200 (Long EMA period)
- `tolerance`: 1e-8 (EMA equality tolerance)

### Bollinger Bands Settings
- `bb_period`: 20 (Bollinger Bands period)
- `bb_std`: 2.0 (Standard deviations for bands)

### Position Management
- `initial_position_pct`: 0.25 (Initial position size as % of account)
- `scaling_position_pct`: 0.20 (Scaling position size as % of remaining cash)
- `max_scales`: 3 (Maximum number of scaling additions)

### Short Entry Settings
- `short_entry_buffer_pct`: 0.03 (3% buffer below upper BB for short entry)

### Account Settings
- `initial_cash`: 10000.0 (Starting account balance)

## Risk Management

- **Maximum Position Size**: 100% of account (through scaling)
- **Maximum Drawdown Limit**: 20%
- **Commission**: 0.0 (assumed zero for backtesting)
- **Slippage**: 0.1% per trade

## Expected Behavior

### Bull Markets (50 EMA > 200 EMA)
- Enter long positions with TQQQ
- Scale into positions on pullbacks (price below upper BB)
- Take partial profits when price exceeds upper BB
- Exit all positions if trend reverses (50 EMA ≤ 200 EMA)

### Bear Markets (50 EMA < 200 EMA)
- Enter short positions with SQQQ when price is elevated (near upper BB)
- Scale into positions on bounces (price above lower BB)
- Take full profits when price drops below lower BB
- Exit all positions if trend reverses (50 EMA > 200 EMA)

### Sideways Markets (50 EMA ≈ 200 EMA)
- No new positions entered
- Existing positions managed according to their respective rules

## Files Structure

```
src/strategies/50-200-BB-simple/
├── strategy.py          # Main strategy implementation
├── config.yaml          # Strategy configuration
├── README.md            # This documentation
├── main.py              # Strategy runner script
├── backtest_runner.py   # Backtesting script
└── visualization.py     # Results visualization
```

## How to Run the Strategy

### Option 1: Quick Test with Sample Data (Recommended)

From the project root directory, run:

```bash
python "src/strategies/50-200-BB-simple/main.py"
```

This will:
- Generate 500 days of sample QQQ-like data
- Run the strategy with default parameters
- Display comprehensive performance metrics
- Show a clear comparison with buy & hold returns

### Option 2: From Strategy Directory

Navigate to the strategy folder and run:

```bash
cd "src/strategies/50-200-BB-simple"
python main.py
```

### Option 3: Programmatic Usage

```python
from src.strategies.50_200_BB_simple.strategy import EMA50_200_BBSimpleStrategy
import pandas as pd

# Load your QQQ data
data = pd.read_csv('qqq_data.csv')

# Initialize strategy
strategy = EMA50_200_BBSimpleStrategy(
    initial_cash=10000.0,
    initial_position_pct=0.25,
    scaling_position_pct=0.20,
    max_scales=3
)

# Run strategy
results = strategy.run(data)

# Get performance metrics
metrics = strategy.get_strategy_metrics(results)
print(f"Strategy Return: {metrics['total_return']:.2%}")
print(f"Buy & Hold Return: {metrics['buy_hold_return']:.2%}")
print(f"Max Drawdown: {metrics['max_drawdown']:.2%}")
print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
```

### Expected Output

When you run the script, you'll see:

```
50-200 EMA with Bollinger Bands Simple Strategy

Generating sample QQQ data...
Generated 500 days of data
Date range: 2023-01-01 to 2024-05-14
Price range: $234.68 to $464.71

[... detailed performance metrics ...]

FINAL RESULTS SUMMARY
Strategy Return:     4.97%
Buy & Hold Return:   23.63%
Difference:          -18.66%
📉 Strategy UNDERPERFORMED buy & hold

Strategy test completed successfully!
```

## Performance Metrics

The strategy tracks comprehensive performance metrics including:

- **Return Metrics**: Total return, annualized return, buy & hold comparison
- **Risk Metrics**: Maximum drawdown, volatility, Sharpe ratio, Calmar ratio
- **Trading Metrics**: Win rate, profit factor, number of trades
- **Position Metrics**: Long/short position analysis, scaling statistics
- **Indicator Metrics**: EMA trend analysis, Bollinger Bands statistics

## Backtesting

The strategy includes comprehensive backtesting capabilities with:
- Historical performance analysis
- Risk-adjusted returns calculation
- Trade-by-trade analysis
- Position sizing validation
- Drawdown analysis

## Limitations and Considerations

1. **Leverage Risk**: Using 3x leveraged ETFs (TQQQ/SQQQ) amplifies both gains and losses
2. **Whipsaw Risk**: Frequent EMA crossovers in sideways markets can generate false signals
3. **Gap Risk**: Large overnight gaps may cause significant slippage
4. **Decay Risk**: Leveraged ETFs experience decay over time, especially in volatile markets
5. **Market Regime**: Strategy performance may vary significantly across different market conditions

## Future Enhancements

Potential improvements to consider:
- Dynamic position sizing based on volatility
- Additional filters to reduce whipsaw trades
- Multi-timeframe analysis
- Risk parity position sizing
- Machine learning signal enhancement
