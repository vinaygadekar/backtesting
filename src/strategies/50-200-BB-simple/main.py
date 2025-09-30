"""
Main script to run the 50-200 EMA with Bollinger Bands Simple Strategy.
"""

import sys
import os
import pandas as pd
import numpy as np
import yaml
from datetime import datetime, timedelta

# Add the project root to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from src.strategies.base_strategy import BaseStrategy
from strategy import EMA50_200_BBSimpleStrategy


def generate_sample_data(days=500, start_price=100):
    """
    Generate sample QQQ-like data for testing.
    
    Args:
        days: Number of days to generate
        start_price: Starting price
        
    Returns:
        DataFrame with OHLCV data
    """
    np.random.seed(42)  # For reproducible results
    
    dates = pd.date_range(start='2023-01-01', periods=days, freq='D')
    
    # Generate realistic price movements
    returns = np.random.normal(0.0005, 0.02, days)  # Small positive drift with volatility
    prices = [start_price]
    
    for i in range(1, days):
        new_price = prices[-1] * (1 + returns[i])
        prices.append(max(new_price, 1.0))  # Prevent negative prices
    
    # Generate OHLC from close prices
    data = []
    for i, price in enumerate(prices):
        if i == 0:
            open_price = price
        else:
            open_price = prices[i-1] * (1 + np.random.normal(0, 0.005))
        
        high_price = max(open_price, price) * (1 + abs(np.random.normal(0, 0.01)))
        low_price = min(open_price, price) * (1 - abs(np.random.normal(0, 0.01)))
        volume = np.random.randint(10000000, 50000000)
        
        data.append({
            'date': dates[i],
            'open': round(open_price, 2),
            'high': round(high_price, 2),
            'low': round(low_price, 2),
            'close': round(price, 2),
            'volume': volume
        })
    
    df = pd.DataFrame(data)
    df.set_index('date', inplace=True)
    return df


def load_config(config_path='config.yaml'):
    """Load strategy configuration from YAML file."""
    try:
        with open(config_path, 'r') as file:
            config = yaml.safe_load(file)
        return config
    except FileNotFoundError:
        print(f"Config file {config_path} not found. Using default parameters.")
        return None


def main():
    """Main execution function."""
    print("=" * 60)
    print("50-200 EMA with Bollinger Bands Simple Strategy")
    print("=" * 60)
    
    # Load configuration
    config = load_config()
    
    if config:
        params = config.get('parameters', {})
        print(f"Loaded configuration from config.yaml")
    else:
        params = {}
        print("Using default parameters")
    
    # Generate sample data
    print("\nGenerating sample QQQ data...")
    data = generate_sample_data(days=500, start_price=300)
    print(f"Generated {len(data)} days of data")
    print(f"Date range: {data.index[0].date()} to {data.index[-1].date()}")
    print(f"Price range: ${data['close'].min():.2f} to ${data['close'].max():.2f}")
    
    # Initialize strategy
    print("\nInitializing strategy...")
    strategy = EMA50_200_BBSimpleStrategy(**params)
    print(f"Strategy: {strategy.name}")
    print(f"Parameters: {strategy.parameters}")
    
    # Run strategy
    print("\nRunning strategy...")
    try:
        results = strategy.run(data)
        print("Strategy executed successfully!")
        
        # Display basic results
        print(f"\nResults shape: {results.shape}")
        print(f"Columns: {list(results.columns)}")
        
        # Calculate and display metrics
        print("\nCalculating performance metrics...")
        metrics = strategy.get_strategy_metrics(results)
        
        print("\n" + "=" * 40)
        print("PERFORMANCE SUMMARY")
        print("=" * 40)
        
        # Basic performance
        if 'total_return' in metrics:
            print(f"Total Return: {metrics['total_return']:.2%}")
        if 'final_account_value' in metrics:
            print(f"Final Account Value: ${metrics['final_account_value']:,.2f}")
        if 'initial_account_value' in metrics:
            print(f"Initial Account Value: ${metrics['initial_account_value']:,.2f}")
        
        # Risk metrics
        if 'max_drawdown' in metrics:
            print(f"Maximum Drawdown: {metrics['max_drawdown']:.2%}")
        if 'sharpe_ratio' in metrics:
            print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
        if 'volatility_annualized' in metrics:
            print(f"Annualized Volatility: {metrics['volatility_annualized']:.2%}")
        
        # Trading activity
        if 'total_entries' in metrics:
            print(f"Total Entries: {metrics['total_entries']}")
        if 'total_exits' in metrics:
            print(f"Total Exits: {metrics['total_exits']}")
        
        # Position analysis
        if 'long_days' in metrics:
            print(f"Days in Long Positions: {metrics['long_days']}")
        if 'short_days' in metrics:
            print(f"Days in Short Positions: {metrics['short_days']}")
        if 'long_ratio' in metrics:
            print(f"Long Position Ratio: {metrics['long_ratio']:.2%}")
        if 'short_ratio' in metrics:
            print(f"Short Position Ratio: {metrics['short_ratio']:.2%}")
        
        # Buy and hold comparison
        if 'buy_hold_return' in metrics:
            print(f"\nBuy & Hold Return: {metrics['buy_hold_return']:.2%}")
        if 'strategy_vs_buy_hold' in metrics:
            print(f"Strategy vs Buy & Hold: {metrics['strategy_vs_buy_hold']:.2%}")
        
        # Trade breakdown
        if 'trade_breakdown' in metrics:
            print(f"\nTrade Breakdown:")
            for trade_type, count in metrics['trade_breakdown'].items():
                print(f"  {trade_type}: {count}")
        
        # EMA and BB analysis
        if 'uptrend_ratio' in metrics:
            print(f"\nUptrend Ratio (50 EMA > 200 EMA): {metrics['uptrend_ratio']:.2%}")
        if 'downtrend_ratio' in metrics:
            print(f"Downtrend Ratio (50 EMA < 200 EMA): {metrics['downtrend_ratio']:.2%}")
        
        # Show sample of results
        print("\n" + "=" * 40)
        print("SAMPLE RESULTS (Last 10 Days)")
        print("=" * 40)
        
        display_cols = ['close', 'ema_50', 'ema_200', 'bb_upper', 'bb_lower', 
                       'signal', 'position_type', 'trade_type', 'account_value']
        available_cols = [col for col in display_cols if col in results.columns]
        
        sample_results = results[available_cols].tail(10)
        print(sample_results.to_string())
        
        # Final summary with buy and hold comparison
        print(f"\n" + "=" * 60)
        print("FINAL RESULTS SUMMARY")
        print("=" * 60)
        
        if 'total_return' in metrics and 'buy_hold_return' in metrics:
            print(f"Strategy Return:     {metrics['total_return']:.2%}")
            print(f"Buy & Hold Return:   {metrics['buy_hold_return']:.2%}")
            print(f"Difference:          {metrics['strategy_vs_buy_hold']:.2%}")
            
            if metrics['total_return'] > metrics['buy_hold_return']:
                print("🎉 Strategy OUTPERFORMED buy & hold!")
            else:
                print("📉 Strategy UNDERPERFORMED buy & hold")
        
        print(f"\n" + "=" * 60)
        print("Strategy test completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"Error running strategy: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    success = main()
    if success:
        print("\n✅ Strategy implementation test passed!")
    else:
        print("\n❌ Strategy implementation test failed!")
        sys.exit(1)
