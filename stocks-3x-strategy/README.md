# 5-20-120 EMA Strategy with 2x Leveraged Products

A long-only trading strategy that monitors EMA crossovers on tech stocks and trades their 2x leveraged counterparts.

## Strategy Overview

**Type:** Long-only momentum strategy  
**Timeframe:** Daily (1D)  
**Position Sizing:** 100% of account per trade  
**Max Concurrent Positions:** 1

## Trading Rules

### Entry Signal
- **Condition:** 5 EMA crosses above 120 EMA on the original stock
- **Action:** Buy 100% position in the corresponding 2x leveraged product
- **Priority:** First signal found (check stocks in order, stop after first entry)

### Exit Signal
- **Condition:** 5 EMA crosses below 20 EMA on the original stock
- **Action:** Sell 100% of the position in the leveraged product

### Stock Pairs

Monitor signals on original stocks, trade leveraged products:

| Original Stock | 2x Leveraged ETF | Sector |
|---------------|------------------|---------|
| TSLA | TSLL | Electric Vehicles |
| NVDA | NVDL | Semiconductors |
| MSFT | MSFX | Technology |
| AMZN | AMZU | E-commerce |
| GOOG | GGLL | Technology |
| META | METU | Social Media |
| PLTR | PLTU | Software |

## Backtest Configuration

- **Start Date:** January 1, 2024
- **End Date:** September 30, 2025
- **Initial Capital:** $25,000
- **Position Size:** 100% of account
- **Runway Period:** 120 days before start date for EMA calculation

## Performance Metrics

The strategy calculates and reports:
- Total Return (%)
- CAGR (%)
- Total number of trades
- Win rate
- Average profit per trade
- Comparison with SPY buy-and-hold benchmark

## Installation

```bash
# Install required packages
pip install pandas numpy yfinance pyyaml matplotlib
```

## Usage

Run the backtest:

```bash
python stocks-3x-strategy/main.py
```

Or from the project root:

```bash
python -m stocks-3x-strategy.main
```

## Output Files

The strategy generates:
1. **trades.csv** - Detailed trade history
2. **portfolio_values.csv** - Daily portfolio values
3. **performance_metrics.csv** - Summary performance metrics

## Technical Details

### EMA Calculations
- **Fast EMA:** 5-period exponential moving average
- **Medium EMA:** 20-period exponential moving average
- **Slow EMA:** 120-period exponential moving average

### Crossover Detection
- **Bullish Crossover:** Previous bar: EMA5 <= EMA120, Current bar: EMA5 > EMA120
- **Bearish Crossunder:** Previous bar: EMA5 >= EMA20, Current bar: EMA5 < EMA20

## Risk Considerations

⚠️ **Important Notes:**
- This strategy uses 2x leveraged products which amplify both gains and losses
- 100% position sizing creates high risk and volatility
- Leveraged ETFs experience decay over time due to daily rebalancing
- Past performance does not guarantee future results
- This is for educational purposes only, not investment advice

## Strategy Logic Flow

1. Load historical data with 120-day runway period
2. Calculate 5, 20, and 120 EMAs for each original stock
3. For each trading day:
   - If not in position: Scan stocks in order for entry signals
   - If in position: Monitor for exit signal on current holding
4. Calculate performance metrics and compare with SPY benchmark

## File Structure

```
stocks-3x-strategy/
├── config.yaml          # Strategy configuration
├── strategy.py          # Core strategy implementation
├── main.py             # Main execution script
├── README.md           # This file
├── trades.csv          # Generated: Trade history
├── portfolio_values.csv # Generated: Daily portfolio values
└── performance_metrics.csv # Generated: Performance summary
```

## Configuration

Edit `config.yaml` to modify:
- Stock pairs
- EMA periods
- Backtest date range
- Initial capital
- Position sizing

## License

This project is for educational purposes only.
