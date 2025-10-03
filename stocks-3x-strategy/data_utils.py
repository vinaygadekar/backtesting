"""
Data utilities for handling missing leveraged ETF data and non-existent tickers
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime


def synthesize_leveraged_data(original_ticker, leverage_factor=2.0, start_date=None, end_date=None):
    """
    Synthesize leveraged product data when the actual leveraged ETF doesn't exist
    
    Args:
        original_ticker: The original stock ticker (e.g., 'TSLA')
        leverage_factor: The leverage multiplier (default 2.0 for 2x)
        start_date: Start date for synthetic data
        end_date: End date for synthetic data
        
    Returns:
        DataFrame with synthetic leveraged product data, or None if original ticker has no data
    """
    try:
        # Download original stock data
        print(f"  Synthesizing {leverage_factor}x leveraged data for {original_ticker}...")
        df_original = yf.download(original_ticker, start=start_date, end=end_date, progress=False)
        
        if df_original.empty:
            print(f"  Warning: No data available for {original_ticker}")
            return None
        
        # Calculate daily returns of original stock
        df_original['Daily_Return'] = df_original['Close'].pct_change()
        
        # Apply leverage to returns (2x the daily return)
        df_original['Leveraged_Return'] = df_original['Daily_Return'] * leverage_factor
        
        # Create synthetic leveraged prices
        # Start with an arbitrary base price (e.g., $50)
        base_price = 50.0
        df_synthetic = pd.DataFrame(index=df_original.index)
        
        # Calculate cumulative returns to build price series
        df_synthetic['Close'] = base_price * (1 + df_original['Leveraged_Return']).cumprod()
        
        # Fill NaN for first day
        df_synthetic['Close'].iloc[0] = base_price
        
        # Create other OHLC data (simplified - using Close as approximation)
        df_synthetic['Open'] = df_synthetic['Close'] * 0.995  # Approximate open
        df_synthetic['High'] = df_synthetic['Close'] * 1.01   # Approximate high
        df_synthetic['Low'] = df_synthetic['Close'] * 0.99    # Approximate low
        df_synthetic['Volume'] = df_original['Volume'] if 'Volume' in df_original.columns else 1000000
        
        print(f"  Successfully synthesized data for {original_ticker} ({len(df_synthetic)} days)")
        return df_synthetic
        
    except Exception as e:
        print(f"  Error synthesizing data for {original_ticker}: {e}")
        return None


def check_ticker_availability(ticker, start_date, end_date, min_days=100):
    """
    Check if a ticker has sufficient data for the specified date range
    
    Args:
        ticker: Stock ticker to check
        start_date: Required start date
        end_date: Required end date
        min_days: Minimum number of trading days required (default 100)
        
    Returns:
        dict with 'available' (bool), 'actual_start', 'actual_end', 'days_count'
    """
    try:
        print(f"  Checking availability for {ticker}...")
        df = yf.download(ticker, start=start_date, end=end_date, progress=False)
        
        if df.empty:
            return {
                'available': False,
                'ticker': ticker,
                'actual_start': None,
                'actual_end': None,
                'days_count': 0,
                'reason': 'No data available'
            }
        
        actual_start = df.index[0]
        actual_end = df.index[-1]
        days_count = len(df)
        
        # Check if we have minimum required days
        has_min_days = days_count >= min_days
        
        # Check if data covers requested period (allow some tolerance)
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        
        # Allow data to start up to 30 days after requested start
        starts_reasonably = actual_start <= start_dt + pd.Timedelta(days=30)
        
        available = has_min_days and starts_reasonably
        
        return {
            'available': available,
            'ticker': ticker,
            'actual_start': actual_start,
            'actual_end': actual_end,
            'days_count': days_count,
            'reason': 'OK' if available else f'Insufficient data (only {days_count} days, started {actual_start.date()})'
        }
        
    except Exception as e:
        return {
            'available': False,
            'ticker': ticker,
            'actual_start': None,
            'actual_end': None,
            'days_count': 0,
            'reason': f'Error: {str(e)}'
        }


def load_data_with_fallback(original_ticker, leveraged_ticker, start_date, end_date, 
                           use_synthetic=True, leverage_factor=2.0):
    """
    Load data for both original and leveraged ticker, with fallback to synthetic data
    
    Args:
        original_ticker: Original stock ticker
        leveraged_ticker: Leveraged ETF ticker
        start_date: Start date for data
        end_date: End date for data
        use_synthetic: If True, create synthetic leveraged data if real data unavailable
        leverage_factor: Leverage multiplier for synthetic data
        
    Returns:
        dict with 'original_data', 'leveraged_data', 'leveraged_is_synthetic', 'available'
    """
    result = {
        'original_ticker': original_ticker,
        'leveraged_ticker': leveraged_ticker,
        'original_data': None,
        'leveraged_data': None,
        'leveraged_is_synthetic': False,
        'available': False
    }
    
    # Check and load original ticker
    print(f"\nProcessing {original_ticker}/{leveraged_ticker}...")
    original_check = check_ticker_availability(original_ticker, start_date, end_date)
    
    if not original_check['available']:
        print(f"  Skipping {original_ticker}: {original_check['reason']}")
        return result
    
    # Load original data
    try:
        df_original = yf.download(original_ticker, start=start_date, end=end_date, progress=False)
        result['original_data'] = df_original
    except Exception as e:
        print(f"  Error loading {original_ticker}: {e}")
        return result
    
    # Try to load leveraged ticker
    try:
        df_leveraged = yf.download(leveraged_ticker, start=start_date, end=end_date, progress=False)
        
        if df_leveraged.empty or len(df_leveraged) < 100:
            print(f"  Leveraged ticker {leveraged_ticker} has insufficient data")
            if use_synthetic:
                # Synthesize leveraged data
                df_leveraged = synthesize_leveraged_data(
                    original_ticker, 
                    leverage_factor=leverage_factor,
                    start_date=start_date,
                    end_date=end_date
                )
                if df_leveraged is not None:
                    result['leveraged_is_synthetic'] = True
                    result['leveraged_data'] = df_leveraged
                    result['available'] = True
                    print(f"  Using synthetic {leverage_factor}x data for {original_ticker}")
        else:
            result['leveraged_data'] = df_leveraged
            result['available'] = True
            print(f"  Using actual {leveraged_ticker} data ({len(df_leveraged)} days)")
            
    except Exception as e:
        print(f"  Error loading {leveraged_ticker}: {e}")
        if use_synthetic:
            # Synthesize as fallback
            df_leveraged = synthesize_leveraged_data(
                original_ticker,
                leverage_factor=leverage_factor, 
                start_date=start_date,
                end_date=end_date
            )
            if df_leveraged is not None:
                result['leveraged_is_synthetic'] = True
                result['leveraged_data'] = df_leveraged
                result['available'] = True
                print(f"  Using synthetic {leverage_factor}x data for {original_ticker}")
    
    return result


def validate_stock_pairs(stock_pairs, start_date, end_date, use_synthetic=True, leverage_factor=2.0):
    """
    Validate which stock pairs have sufficient data for backtesting
    
    Args:
        stock_pairs: Dict of {original_ticker: leveraged_ticker}
        start_date: Backtest start date
        end_date: Backtest end date
        use_synthetic: Whether to use synthetic leveraged data
        leverage_factor: Leverage multiplier for synthetic data
        
    Returns:
        dict with available pairs and their data
    """
    print("="*80)
    print("VALIDATING STOCK PAIRS FOR DATE RANGE")
    print(f"Start Date: {start_date}")
    print(f"End Date: {end_date}")
    print(f"Synthetic Leveraged Data: {'Enabled' if use_synthetic else 'Disabled'}")
    print("="*80)
    
    available_pairs = {}
    
    for original, leveraged in stock_pairs.items():
        data = load_data_with_fallback(
            original, leveraged, start_date, end_date,
            use_synthetic=use_synthetic,
            leverage_factor=leverage_factor
        )
        
        if data['available']:
            available_pairs[original] = data
    
    print("\n" + "="*80)
    print(f"VALIDATION COMPLETE: {len(available_pairs)}/{len(stock_pairs)} pairs available")
    print("="*80)
    
    return available_pairs


if __name__ == "__main__":
    # Example usage
    print("Testing data utilities...\n")
    
    # Test 1: Check ticker availability
    print("Test 1: Checking TSLA availability for 2020...")
    result = check_ticker_availability('TSLA', '2020-01-01', '2020-12-31')
    print(f"Available: {result['available']}")
    print(f"Days: {result['days_count']}")
    print(f"Reason: {result['reason']}\n")
    
    # Test 2: Synthesize leveraged data
    print("Test 2: Synthesizing 2x leveraged TSLA data for 2020...")
    synthetic = synthesize_leveraged_data('TSLA', leverage_factor=2.0, 
                                         start_date='2020-01-01', end_date='2020-12-31')
    if synthetic is not None:
        print(f"Synthetic data created: {len(synthetic)} days")
        print(f"Price range: ${synthetic['Close'].min():.2f} - ${synthetic['Close'].max():.2f}\n")
    
    # Test 3: Load with fallback
    print("Test 3: Loading TSLA/TSLL with fallback for 2020...")
    data = load_data_with_fallback('TSLA', 'TSLL', '2020-01-01', '2020-12-31')
    print(f"Available: {data['available']}")
    print(f"Using synthetic: {data['leveraged_is_synthetic']}")
