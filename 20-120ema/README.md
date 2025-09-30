# 20-120 EMA Trading Strategy

A comprehensive trading strategy implementation based on 20-day and 120-day Exponential Moving Averages (EMAs) with dynamic position sizing and risk management.

## Strategy Overview

The 20-120 EMA strategy is a trend-following system that manages positions daily based on EMA crossovers, slopes, and price action. It uses incremental position building (25% at a time) and implements dynamic stop-loss management.

### Key Features

- **Long-only strategy** with daily position management
- **Incremental position sizing** (25% of account per entry)
- **Dynamic stop-loss** based on lowest low when price is below 20 EMA
- **EMA slope analysis** for trend strength assessment
- **Partial position exits** based on trend deterioration

## Strategy Logic

### Exit Conditions (Priority Order)

1. **Stop Loss**: Exit all positions if price hits the dynamic stop loss level
2. **EMA Crossover**: Exit all positions if 20 EMA falls below 120 EMA
3. **Partial Exit**: Exit 50% of position when 20 EMA slope turns flat or negative (3-day lookback)

### Entry Conditions

**Primary Entry** (25% position):
- 120 EMA slope is upward (7-day lookback)
- Current price is below the average of 20 EMA and 120 EMA
- 20 EMA is above or equal to 120 EMA

**Secondary Entry** (25% position):
- Both 20 EMA and 120 EMA have upward slopes
- 20 EMA is above 120 EMA
- 20 EMA slope is greater than 120 EMA slope
- Current position is less than 100%

### Risk Management

- **Dynamic Stop Loss**: Tracks the lowest low when price is below 20 EMA
- **Position Limits**: Maximum 100% of account (4 x 25% entries)
- **Trend Protection**: No new positions when 20 EMA < 120 EMA

## Files Structure

```
20-120ema/
├── ema_20_120_strategy.py    # Core strategy implementation
├── backtest_runner.py        # Specialized backtest engine
├── visualization.py          # Comprehensive charting and analysis
├── main.py                   # Main execution script
├── config.yaml              # Strategy configuration
├── README.md                # This documentation
└── results/                 # Generated results and charts
    ├── strategy_data.csv
    ├── portfolio_values.csv
    ├── trades.csv
    ├── performance_report.txt
    └── charts/
        ├── comprehensive_analysis.png
        └── performance_summary.png
```

## Configuration

The strategy is configured via `config.yaml`:

```yaml
parameters:
  ema_short: 20                    # Short EMA period
  ema_long: 120                    # Long EMA period
  slope_short_period: 3            # Period for 20 EMA slope calculation
  slope_long_period: 7             # Period for 120 EMA slope calculation
  position_size: 0.25              # Position size per entry (25%)
  partial_exit_ratio: 0.5          # Partial exit ratio (50%)

backtest:
  start_date: "2020-01-01"         # Backtest start date
  end_date: "2025-06-01"           # Backtest end date
  initial_cash: 100000             # Initial capital
  commission: 0.001                # Commission rate (0.1%)
```

## Usage

### Basic Usage

Run the default backtest:
```bash
cd 20-120ema
python main.py
```

### Custom Backtests

Test different symbols or time periods:
```bash
# Test Apple stock
python main.py custom AAPL

# Test specific date range
python main.py custom SPY 2020-01-01 2023-12-31

# Test Nasdaq ETF with custom dates
python main.py custom QQQ 2021-01-01 2024-12-31
```

### Parameter Sensitivity Analysis

Test different EMA combinations:
```bash
python main.py sensitivity
```

### Help

View all available commands:
```bash
python main.py help
```

## Output

The strategy generates comprehensive output including:

### Performance Report
- Total and annualized returns
- Sharpe ratio and volatility metrics
- Maximum drawdown analysis
- Win rate and trade statistics
- Benchmark comparison (buy & hold)

### Visualizations
- **Comprehensive Analysis Chart**: 5-panel chart showing price action, EMAs, signals, position sizing, portfolio performance, EMA slopes, and drawdown
- **Performance Summary**: Monthly returns heatmap, return distribution, rolling Sharpe ratio, and trade analysis

### Data Files
- `strategy_data.csv`: Complete dataset with prices, EMAs, signals, and positions
- `portfolio_values.csv`: Daily portfolio values and cash positions
- `trades.csv`: Individual trade records with reasons
- `performance_report.txt`: Detailed performance analysis

## Strategy Parameters

### EMA Periods
- **20 EMA**: Short-term trend indicator
- **120 EMA**: Long-term trend filter

### Slope Calculation
- **3-day lookback**: For 20 EMA slope (short-term momentum)
- **7-day lookback**: For 120 EMA slope (medium-term trend)

### Position Sizing
- **25% per entry**: Allows for up to 4 incremental entries
- **50% partial exit**: Reduces risk when trend weakens

## Risk Considerations

1. **Trend-Following Nature**: Strategy performs best in trending markets
2. **Whipsaw Risk**: May generate false signals in sideways markets
3. **Drawdown Periods**: Can experience extended drawdowns during trend reversals
4. **Commission Impact**: Frequent trading may be affected by transaction costs

## Backtesting Period

Default testing period: **January 1, 2020 to June 1, 2025**
- Covers various market conditions including COVID-19 crash and recovery
- Includes both bull and bear market phases
- Sufficient data for statistical significance

## Dependencies

Required Python packages:
- pandas
- numpy
- matplotlib
- seaborn
- yfinance
- PyYAML

## Performance Expectations

The strategy is designed to:
- Capture major trend moves while limiting downside risk
- Provide better risk-adjusted returns than buy-and-hold
- Maintain reasonable drawdown levels through dynamic risk management
- Generate actionable signals for daily portfolio management

## Customization

The strategy can be customized by:
1. Modifying EMA periods in `config.yaml`
2. Adjusting position sizing parameters
3. Changing slope calculation periods
4. Implementing different exit criteria
5. Adding additional filters or conditions

## Disclaimer

This strategy is for educational and research purposes only. Past performance does not guarantee future results. Always conduct thorough testing and risk assessment before deploying any trading strategy with real capital.
