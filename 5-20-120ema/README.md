# 5-20-120 EMA Trading Strategy

## Overview

The 5-20-120 EMA strategy is a sophisticated trading system that uses three Exponential Moving Averages (5, 20, and 120 periods) to generate signals for trading QQQ through leveraged ETFs (TQQQ for long positions and SQQQ for short positions). The strategy implements multiple entry paths with different scaling rules and complex position management.

## Strategy Logic

### Core Components

- **Signal Source**: QQQ daily bars (adjusted for splits/dividends)
- **Trading Instruments**: 
  - TQQQ (3× long QQQ) for long exposure
  - SQQQ (3× short QQQ) for short exposure
- **Indicators**: Three EMAs calculated on QQQ close prices
  - EMA 5 (fast)
  - EMA 20 (medium) 
  - EMA 120 (slow)

### Entry Paths

#### 1. LONG_11 Path
- **Entry Condition**: EMA5 > EMA20 > EMA120
- **Position Size**: 25% per scale (max 4 scales = 100%)
- **Scaling**: Add 25% when EMA5 > EMA20 > EMA120 continues
- **Exit**: EMA5 crosses down below EMA20

#### 2. LONG_21 Path  
- **Entry Condition**: EMA20 > EMA120 AND price < avg(EMA20, EMA120) AND price > EMA120
- **Position Size**: 25% per scale (max 4 scales = 100%)
- **Scaling**: Add 25% when EMA120 < price < EMA20
- **Exit**: EMA5 crosses down below EMA20 (after seeing at least one cross up)
- **Stop Loss**: Price < EMA120 × 0.98 OR EMA20 < EMA120

#### 3. SHORT Path
- **Entry Condition**: EMA5 < EMA120 (has priority over long entries)
- **Position Size**: 50% per scale (max 2 scales = 100%)
- **Scaling**: Add 50% when EMA5 < EMA120 continues
- **Exit**: EMA20 > EMA120 OR EMA5 crosses up above EMA20 OR price > EMA120
- **Stop Loss**: QQQ trades above entry bar high × 1.02

### Key Features

#### Tolerance-Based Comparisons
- **Absolute Tolerance**: 1 cent minimum
- **Relative Tolerance**: 5 basis points (0.05%)
- Prevents noise-based false signals

#### Position Management
- Maximum combined exposure: 100% of equity
- Scaling approach with different rules per path
- Complex exit conditions with stops and take-profits

#### State Management
- Tracks current position (FLAT, LONG, SHORT)
- Monitors active path (NONE, LONG_11, LONG_21, SHORT)
- Maintains scale steps and various flags for logic

## Files Structure

```
5-20-120ema/
├── strategy.py          # Main strategy implementation
├── config.yaml          # Strategy configuration
├── main.py             # Execution script
├── README.md           # This documentation
├── description.txt     # Original strategy description
└── Pseudocode.txt      # Original pseudocode
```

## Configuration

The strategy is configured through `config.yaml`:

### Key Parameters

```yaml
strategy:
  ema_fast: 5                    # Fast EMA period
  ema_mid: 20                    # Medium EMA period  
  ema_slow: 120                  # Slow EMA period
  tol_abs: 0.01                  # Absolute tolerance (1 cent)
  tol_rel: 0.0005                # Relative tolerance (5 bps)
  warmup_bars: 120               # Minimum bars before strategy starts
  long_position_size: 0.25       # 25% per long scale
  short_position_size: 0.50      # 50% per short scale
  max_long_scales: 4             # Maximum long scales
  max_short_scales: 2            # Maximum short scales
  long_21_stop_multiplier: 0.98  # LONG_21 stop level
```

## Usage

### Basic Execution

```bash
cd 5-20-120ema
python main.py
```

### Requirements

- Python 3.7+
- pandas
- numpy
- matplotlib
- seaborn
- PyYAML
- Access to the parent `src/` directory for data loading and analysis modules

### Expected Output

1. **Console Output**: Strategy summary with trade counts, position statistics, and performance metrics
2. **Visualizations**: 4-panel chart showing:
   - Price action with EMA lines and signals
   - Position size over time
   - Strategy path distribution
   - Cumulative signal counts
3. **CSV Files** (optional): Signals and performance data

## Strategy Behavior

### Decision Flow

1. **Warmup Period**: Skip first 120 bars for EMA stabilization
2. **Equality Guard**: No new entries if any EMAs are equal within tolerance
3. **Exit Processing**: Handle stops and take-profits first
4. **Scaling**: Add to existing positions if conditions met
5. **New Entries**: Enter new positions when flat

### Priority Order

1. Short entries (when EMA5 < EMA120)
2. LONG_11 entries (when EMA5 > EMA20 > EMA120)
3. LONG_21 entries (when EMA20 > EMA120 and price between EMAs)

### Risk Management

- **Position Limits**: Maximum 100% exposure per side
- **Stop Losses**: Different rules for each path
- **Tolerance Filters**: Reduce noise-based signals
- **Scaling Limits**: Prevent over-leveraging

## Performance Characteristics

### Strengths
- Multiple entry opportunities through different paths
- Sophisticated position scaling
- Noise reduction through tolerance-based comparisons
- Both long and short exposure capabilities
- Leveraged ETF exposure for enhanced returns

### Considerations
- Complex logic requires careful testing
- Leveraged ETFs have decay characteristics
- Multiple parameters need optimization
- Requires sufficient capital for scaling approach

## Backtesting Notes

- **Slippage**: Recommend 5-10 bps per trade
- **Commission**: Include realistic transaction costs
- **Data Quality**: Ensure clean, adjusted price data
- **Execution**: Assumes market-on-open execution
- **Stop Modeling**: Short stops use QQQ-keyed levels

## Customization

### Parameter Tuning
- Adjust EMA periods for different market conditions
- Modify tolerance levels for sensitivity
- Change position sizing for risk preference
- Alter stop loss levels for risk management

### Extensions
- Add additional filters (volume, volatility)
- Implement dynamic position sizing
- Add market regime detection
- Include additional exit conditions

## Implementation Details

### Class Structure
- Inherits from `BaseStrategy` 
- Implements tolerance-based comparison methods
- Maintains complex state variables
- Provides detailed signal generation

### Signal Output
- **signal**: 1 (buy), -1 (sell), 0 (hold)
- **position_change**: Actual position size change
- **instrument**: TQQQ or SQQQ
- **action_reason**: Detailed reason for action
- **position_size**: Current total position
- **path**: Active strategy path
- **scale_steps**: Current scaling level

## Testing

To test the strategy implementation:

```python
from strategy import EMA5_20_120Strategy
import pandas as pd

# Load your QQQ data
data = pd.read_csv('qqq_data.csv', index_col=0, parse_dates=True)

# Initialize strategy
strategy = EMA5_20_120Strategy()

# Run strategy
results = strategy.run(data)

# Analyze results
summary = strategy.get_strategy_summary(strategy.signals)
print(summary)
```

## Support

For questions or issues:
1. Check the original `description.txt` and `Pseudocode.txt` files
2. Review the configuration in `config.yaml`
3. Examine the detailed logging output
4. Verify data quality and format requirements

## License

This strategy implementation is for educational and research purposes. Please ensure compliance with your local regulations and broker requirements when implementing for live trading.
