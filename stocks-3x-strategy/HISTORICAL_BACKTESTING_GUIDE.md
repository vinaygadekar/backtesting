# Historical Backtesting Guide

This guide explains how to backtest the strategy with historical data, including handling cases where leveraged ETFs didn't exist or companies weren't public yet.

## The Problem

When backtesting strategies that go back before 2024:
1. **Leveraged ETFs didn't exist** - Many 2x leveraged products (TSLL, NVDL, etc.) were created only recently
2. **Companies weren't public** - Some companies like PLTR went public only in 2020
3. **Insufficient data** - Even if a ticker existed, it may not have enough trading history

## The Solution

The `data_utils.py` module provides three helper functions to handle these scenarios:

### 1. `check_ticker_availability(ticker, start_date, end_date, min_days=100)`

Checks if a ticker has sufficient data for backtesting.

**Example:**
```python
from data_utils import check_ticker_availability

result = check_ticker_availability('PLTR', '2015-01-01', '2020-12-31')
print(f"Available: {result['available']}")
print(f"Reason: {result['reason']}")
# Output: Available: False
# Reason: No data available (PLTR went public in 2020)
```

**Returns:**
- `available` (bool): Whether ticker has sufficient data
- `actual_start`: First available date
- `actual_end`: Last available date
- `days_count`: Number of trading days
- `reason`: Explanation if unavailable

### 2. `synthesize_leveraged_data(original_ticker, leverage_factor=2.0, start_date, end_date)`

Creates synthetic leveraged product data based on the original stock's returns.

**How it works:**
1. Downloads the original stock data (e.g., TSLA)
2. Calculates daily returns
3. Multiplies returns by leverage factor (2x = double the daily return)
4. Constructs synthetic price series from leveraged returns

**Example:**
```python
from data_utils import synthesize_leveraged_data

# Create synthetic 2x TSLA data for 2020
synthetic_tsll = synthesize_leveraged_data('TSLA', leverage_factor=2.0,
                                          start_date='2020-01-01', 
                                          end_date='2020-12-31')
print(f"Synthetic TSLL created: {len(synthetic_tsll)} days")
# Output: Synthetic TSLL created: 252 days
```

**Important Notes:**
- Synthetic data accurately replicates the **leverage effect** (2x daily returns)
- Captures **volatility decay** inherent in leveraged products
- Uses simplified OHLC data (based on Close prices)
- Starts at arbitrary base price ($50) - absolute price doesn't matter, returns do

### 3. `load_data_with_fallback(original_ticker, leveraged_ticker, start_date, end_date, use_synthetic=True, leverage_factor=2.0)`

The main function - attempts to load real leveraged ETF data, falls back to synthetic if unavailable.

**Example:**
```python
from data_utils import load_data_with_fallback

data = load_data_with_fallback('TSLA', 'TSLL', '2020-01-01', '2024-12-31')

if data['available']:
    print(f"Original stock: {len(data['original_data'])} days")
    print(f"Leveraged product: {len(data['leveraged_data'])} days")
    print(f"Using synthetic: {data['leveraged_is_synthetic']}")
```

**Behavior:**
1. Checks if original ticker has sufficient data
   - If NO → skips this stock entirely
   - If YES → proceeds to step 2

2. Tries to load leveraged ticker
   - If has sufficient data → uses real ETF data
   - If insufficient/missing → synthesizes leveraged data (if `use_synthetic=True`)

### 4. `validate_stock_pairs(stock_pairs, start_date, end_date, use_synthetic=True, leverage_factor=2.0)`

Validates all stock pairs and returns only those available for the date range.

**Example:**
```python
from data_utils import validate_stock_pairs

stock_pairs = {
    'TSLA': 'TSLL',
    'NVDA': 'NVDL',
    'PLTR': 'PLTU'
}

available = validate_stock_pairs(stock_pairs, '2015-01-01', '2020-12-31', 
                                use_synthetic=True)

print(f"Available pairs: {len(available)}")
for ticker, data in available.items():
    synthetic = "synthetic" if data['leveraged_is_synthetic'] else "real"
    print(f"  {ticker}: using {synthetic} leveraged data")
```

**Output Example:**
```
Available pairs: 2
  TSLA: using synthetic leveraged data
  NVDA: using synthetic leveraged data
  (PLTR skipped - not public until 2020)
```

## Usage Examples

### Example 1: Backtest with 2020 Data (Leveraged ETFs didn't exist)

```python
from strategy import EMALeveragedStrategy
from data_utils import validate_stock_pairs
import yaml

# Load config
with open('stocks-3x-strategy/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Change dates to 2020
config['backtest']['start_date'] = '2020-01-01'
config['backtest']['end_date'] = '2020-12-31'

# Validate which pairs are available (with synthetic data)
available_pairs = validate_stock_pairs(
    config['stock_pairs'], 
    start_date='2020-01-01',
    end_date='2020-12-31',
    use_synthetic=True  # Enable synthetic leveraged data
)

print(f"Will trade {len(available_pairs)} stocks")
# Output: Will trade 7 stocks (all have synthetic data)
```

### Example 2: Backtest from 2015 (Some companies didn't exist)

```python
available_pairs = validate_stock_pairs(
    config['stock_pairs'],
    start_date='2015-01-01',
    end_date='2020-12-31',
    use_synthetic=True
)

# PLTR will be automatically excluded (went public 2020)
# META might be excluded depending on date
# Only tickers with sufficient history will be included
```

### Example 3: Disable Synthetic Data (Real ETFs only)

```python
available_pairs = validate_stock_pairs(
    config['stock_pairs'],
    start_date='2020-01-01', 
    end_date='2024-12-31',
    use_synthetic=False  # Only use real leveraged ETFs
)

# Will only include pairs where BOTH tickers have real data
# Most leveraged ETFs won't be available for 2020
```

## Understanding Synthetic Leveraged Data

### What It Is
Synthetic data mathematically replicates how a 2x leveraged ETF would have performed based on the underlying stock's actual returns.

### How It Works
```
Day 1: Stock returns +5% → 2x ETF returns +10%
Day 2: Stock returns -3% → 2x ETF returns -6%
Day 3: Stock returns +2% → 2x ETF returns +4%
```

### Accuracy
- **Daily returns**: Highly accurate (2x the original stock)
- **Volatility decay**: Captured (compound effect of daily rebalancing)
- **Price path**: Realistic representation
- **Absolute prices**: Arbitrary but irrelevant (strategy uses signals, not prices)

### Limitations
- Doesn't include ETF-specific factors:
  - Management fees (typically 0.75-0.95% annually)
  - Tracking errors
  - Liquidity costs
  - Rebalancing costs
- Use real data when available for most accurate results

## Best Practices

### 1. Always Check Availability First
```python
# Check what's available before running backtest
available_pairs = validate_stock_pairs(stock_pairs, start_date, end_date)
```

### 2. Use Synthetic Data for Historical Analysis
```python
# Good for understanding strategy behavior in different market conditions
use_synthetic=True  # Enables backtesting to 2010, 2015, etc.
```

### 3. Use Real Data for Recent Backtests
```python
# Best for production-ready strategies
use_synthetic=False  # Only real ETF data (2024+)
```

### 4. Document Which Pairs Use Synthetic Data
The utilities automatically track and report which pairs use synthetic vs real data.

## Integration with Strategy

To modify the strategy to use these utilities:

1. **Option A: Manual validation** (Run validation first, then backtest)
```python
# Step 1: Validate pairs
available_pairs = validate_stock_pairs(stock_pairs, start_date, end_date)

# Step 2: Update config with available pairs only
config['stock_pairs'] = {k: v for k, v in stock_pairs.items() if k in available_pairs}

# Step 3: Run backtest with modified config
strategy = EMALeveragedStrategy(config)
strategy.run_backtest()
```

2. **Option B: Automatic integration** (Modify strategy.py to use utilities)
```python
# In strategy.py load_data() method:
from data_utils import load_data_with_fallback

for original, leveraged in self.stock_pairs.items():
    data = load_data_with_fallback(original, leveraged, 
                                   self.runway_start, self.end_date)
    if data['available']:
        self.data[original] = data['original_data']
        self.data[leveraged] = data['leveraged_data']
```

## Testing the Utilities

Run the test suite:
```bash
python stocks-3x-strategy/data_utils.py
```

This will:
1. Check TSLA availability for 2020
2. Create synthetic 2x TSLA data
3. Load TSLA/TSLL with automatic fallback

## FAQ

**Q: Is synthetic data accurate enough for backtesting?**  
A: Yes, for strategy development and historical analysis. It accurately replicates the leverage effect and volatility decay. For final validation, use real ETF data when available.

**Q: What if a stock didn't exist in the backtest period?**  
A: The utilities automatically skip that stock. The strategy will only trade available pairs.

**Q: Can I use 3x leveraged products?**  
A: Yes, set `leverage_factor=3.0` in the utility functions.

**Q: Does this affect the strategy's entry/exit signals?**  
A: No, signals are still calculated from the original stock's EMAs. Only the leveraged product data (for trading) may be synthetic.

**Q: How do I know which data is synthetic?**  
A: The validation report clearly indicates which pairs use synthetic data, and it's also available in the returned data structure via the `leveraged_is_synthetic` field.

## Summary

The data utilities solve three critical problems for historical backtesting:
1. ✅ Missing leveraged ETF data → Synthetic data generation
2. ✅ Non-existent tickers → Automatic exclusion
3. ✅ Insufficient history → Validation and reporting

This enables you to backtest the strategy across different market conditions and time periods while maintaining data integrity.
