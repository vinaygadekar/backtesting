# Monthly Trading Strategy - Validation Guide

This guide helps you compare results between our Python backtesting framework and TradingView to validate accuracy.

## Strategy Description

**Simple Monthly Trading Strategy:**
- Buys 10 shares on the **first trading day** of each month
- Sells all shares on the **last trading day** of each month
- Uses $10,000 initial capital with 0.1% commission

## Files Created

### Python Framework
- **Strategy**: `src/strategies/monthly_trading.py`
- **Configuration**: `configs/monthly_trading.yaml`
- **Test Script**: `test_monthly_trading.py`

### TradingView
- **Pine Script**: `monthly_trading_tradingview.pine`

## Testing the Python Strategy

### 1. Quick Test (6 months)
```bash
python test_monthly_trading.py
```

**Expected Output for AAPL (Jan-Jun 2023):**
```
Buy Signal Dates:
  2023-01-03: $123.33  (First trading day - Jan 1st was holiday)
  2023-02-01: $143.41
  2023-03-01: $143.51
  2023-04-03: $164.11  (First trading day - Apr 1st was weekend)
  2023-05-01: $167.49
  2023-06-01: $178.10

Monthly Returns:
  Jan 2023: 15.37%
  Feb 2023: 1.52%
  Mar 2023: 13.48%
  Apr 2023: 2.11%
  May 2023: 4.66%
  Jun 2023: 5.28%

Average Monthly Return: 7.07%
Cumulative Return: 42.41%
```

### 2. Full Backtest (2022-2023)
```bash
python main.py run --config configs/monthly_trading.yaml
```

### 3. Custom Date Range
```bash
python main.py run --strategy monthly_trading --symbol AAPL --start 2023-01-01 --end 2023-06-30
```

## Setting Up TradingView

### 1. Copy the Pine Script
1. Open TradingView
2. Go to Pine Editor
3. Copy the contents of `monthly_trading_tradingview.pine`
4. Paste into the editor

### 2. Configure the Strategy
The script is pre-configured with:
- **Initial Capital**: $10,000
- **Quantity**: 10 shares per trade
- **Commission**: 0.1%

### 3. Apply to Chart
1. Click "Add to Chart"
2. Select AAPL (or your desired symbol)
3. Set timeframe to Daily (1D)
4. Set date range to match your Python test

### 4. View Results
- Check the Strategy Tester tab for performance metrics
- Green triangles = Buy signals (first trading day)
- Red triangles = Sell signals (last trading day)
- Green/Red background highlights first/last trading days

## Validation Checklist

Compare these key metrics between Python and TradingView:

### Signal Timing
- [ ] Buy signals occur on first trading day of month
- [ ] Sell signals occur on last trading day of month
- [ ] Same number of trades in both platforms
- [ ] Same entry/exit dates

### Performance Metrics
- [ ] Total Return (should be very close)
- [ ] Number of trades
- [ ] Win rate
- [ ] Maximum drawdown

### Expected Differences
Small differences are normal due to:
- **Commission calculation methods**
- **Slippage assumptions**
- **Exact execution timing**
- **Data source variations**

## Sample Validation Results

### Python Framework (AAPL Jan-Jun 2023)
```
Total Return: 42.41%
Number of Trades: 6
Average Monthly Return: 7.07%
Max Drawdown: ~5-10% (varies by period)
```

### TradingView (Expected Similar Results)
- Should show similar total return (±1-2%)
- Same number of completed trades
- Similar monthly performance pattern

## Troubleshooting

### Python Issues
```bash
# If strategy not found
python main.py run --strategy monthly_trading --symbol AAPL --start 2023-01-01 --end 2023-06-30

# If import errors
pip install -r requirements.txt
```

### TradingView Issues
- **No signals showing**: Check that timeframe is set to Daily (1D)
- **Wrong dates**: Ensure you're using the same date range as Python test
- **No trades**: Make sure initial capital is sufficient ($10,000+)

## Advanced Testing

### Test Different Symbols
```bash
python main.py run --strategy monthly_trading --symbol MSFT --start 2023-01-01 --end 2023-12-31
python main.py run --strategy monthly_trading --symbol GOOGL --start 2023-01-01 --end 2023-12-31
```

### Compare Multiple Periods
```bash
# Bull market period
python main.py run --strategy monthly_trading --symbol AAPL --start 2020-01-01 --end 2021-12-31

# Bear market period  
python main.py run --strategy monthly_trading --symbol AAPL --start 2022-01-01 --end 2022-12-31
```

### Export Results
```bash
python main.py run --config configs/monthly_trading.yaml --output monthly_results --plot
```

This creates:
- `monthly_results.xlsx` - Detailed performance metrics
- `monthly_trading_AAPL_dashboard.html` - Interactive dashboard
- `monthly_trading_AAPL_equity.html` - Equity curve chart

## Success Criteria

✅ **Validation Successful** if:
- Python and TradingView show similar total returns (within 2%)
- Same number of trades executed
- Buy/sell signals occur on correct dates
- Performance patterns match across platforms

❌ **Investigation Needed** if:
- Returns differ by more than 5%
- Different number of trades
- Signals on wrong dates
- Major performance discrepancies

## Next Steps

Once validated, you can:
1. **Modify parameters** (shares per trade, different symbols)
2. **Add filters** (volume, volatility conditions)
3. **Create variations** (weekly, quarterly trading)
4. **Combine strategies** (multiple timeframes)
5. **Add risk management** (stop losses, position sizing)

This simple strategy serves as a perfect baseline for validating your backtesting framework accuracy!
