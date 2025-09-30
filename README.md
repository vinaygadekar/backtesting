# Trading Strategy Backtesting with VectorBT

A Python project for backtesting and analyzing multiple trading strategies using VectorBT, designed for extensibility and research.

## Project Structure

```
├── src/                    # Main source code package
│   ├── data/              # Data fetching and preprocessing utilities
│   ├── strategies/        # Trading strategy implementations
│   ├── backtests/         # Backtest execution scripts
│   └── analysis/          # Result analysis and visualization
├── tests/                 # Unit tests
├── notebooks/             # Jupyter notebooks for experiments
├── configs/               # Strategy configuration files
├── main.py               # Main entry point
├── test_simple.py        # Simple test script
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## Setup Instructions

1. **Clone or download this project**

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Test the installation**:
   ```bash
   python test_simple.py
   ```

5. **Run an example backtest**:
   ```bash
   python main.py run --config configs/mean_reversion.yaml
   ```

## Quick Start Commands

```bash
# Test the framework
python test_simple.py

# Run single backtest with config file
python main.py run --config configs/mean_reversion.yaml

# Run single backtest with command line args
python main.py run --strategy mean_reversion --symbol AAPL --start 2020-01-01 --end 2023-01-01

# Compare multiple strategies
python main.py compare --strategies mean_reversion momentum breakout --symbol AAPL --start 2020-01-01 --end 2023-01-01 --plot

# Optimize strategy parameters
python main.py optimize --strategy mean_reversion --symbol AAPL --start 2020-01-01 --end 2023-01-01

# Run unit tests
pytest tests/
```

## Quick Start Example

```python
from src.strategies.mean_reversion import MeanReversionStrategy
from src.data.data_loader import DataLoader
from src.backtests.backtest_runner import BacktestRunner

# Load data
loader = DataLoader()
data = loader.fetch_yahoo_data("AAPL", "2020-01-01", "2023-01-01")

# Initialize strategy
strategy = MeanReversionStrategy(window=20, threshold=2.0)

# Run backtest
runner = BacktestRunner()
results = runner.run_backtest(strategy, data)

# Analyze results
results.print_summary()
print(f"Total Return: {results.total_return:.2%}")
print(f"Sharpe Ratio: {results.sharpe_ratio:.2f}")
```

## Available Strategies

- **Mean Reversion**: Buy when price is below moving average by threshold, sell when above
- **Momentum**: Buy on upward price momentum, sell on downward momentum
- **Breakout**: Buy on price breakouts above resistance levels

## Configuration

Strategy parameters can be configured in YAML files in the `configs/` directory:

```yaml
# configs/mean_reversion.yaml
strategy:
  name: "mean_reversion"
  parameters:
    window: 20
    threshold: 2.0
    volume_filter: false
    rsi_filter: false

backtest:
  initial_cash: 10000
  commission: 0.001
  start_date: "2020-01-01"
  end_date: "2023-01-01"

data:
  symbol: "AAPL"
  interval: "1d"
  source: "yahoo"
```

## Jupyter Notebooks

Explore the `notebooks/` directory for interactive analysis examples:

```bash
# Start Jupyter notebook server
jupyter notebook

# Then navigate to notebooks/strategy_analysis.ipynb in your browser
# Or use Jupyter Lab for a more modern interface:
jupyter lab
```

## Troubleshooting

### Common Issues

1. **'pnl' KeyError**: This has been fixed in the latest version. If you still encounter this, run `python test_simple.py` to verify the fix.

2. **Jupyter Notebook Access**: Use `jupyter notebook` (without filename) to start the server, then navigate to the file in your browser.

3. **Import Errors**: Make sure you've installed all dependencies with `pip install -r requirements.txt`

4. **No Trades Generated**: Some strategies might not generate trades with certain parameters or data. This is normal and the framework handles it gracefully.

## Adding New Strategies

1. Create a new strategy class in `src/strategies/`
2. Inherit from `BaseStrategy`
3. Implement the `generate_signals()` method
4. Add configuration file in `configs/`
5. Add unit tests in `tests/`

## Dependencies

- **vectorbt**: High-performance backtesting library
- **pandas**: Data manipulation and analysis
- **numpy**: Numerical computing
- **yfinance**: Yahoo Finance data fetching
- **plotly**: Interactive visualizations
- **pytest**: Testing framework
- **jupyter**: Interactive notebooks
- **pyyaml**: YAML configuration files
- **matplotlib**: Additional plotting
- **seaborn**: Statistical visualizations

## Recent Fixes

- ✅ Fixed 'pnl' KeyError when no trades are generated
- ✅ Added proper error handling for empty trade records
- ✅ Updated Jupyter notebook usage instructions
- ✅ Added simple test script for verification
- ✅ Improved error handling throughout the framework
