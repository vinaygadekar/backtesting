"""
5-20-120 EMA Strategy with 2x Leveraged Products
Long-only strategy: Monitor signals on original stocks, trade 2x leveraged products
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import yaml
import sys
import os

# Import data utilities
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from data_utils import load_data_with_fallback


class EMALeveragedStrategy:
    """
    Strategy that monitors EMA crossovers on original stocks and trades 2x leveraged products
    
    Entry: 5 EMA crosses above 120 EMA on original stock
    Exit: 5 EMA crosses below 20 EMA on original stock
    """
    
    def __init__(self, config_path='config.yaml'):
        """Initialize strategy with configuration"""
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.stock_pairs = self.config['stock_pairs']
        self.ema_fast = self.config['ema_periods']['fast']
        self.ema_medium = self.config['ema_periods']['medium']
        self.ema_slow = self.config['ema_periods']['slow']
        
        self.start_date = self.config['backtest']['start_date']
        self.end_date = self.config['backtest']['end_date']
        self.initial_capital = self.config['backtest']['initial_capital']
        self.position_size = self.config['backtest']['position_size']
        
        # Calculate runway start date (120 days before actual start)
        start_dt = datetime.strptime(self.start_date, '%Y-%m-%d')
        self.runway_start = (start_dt - timedelta(days=180)).strftime('%Y-%m-%d')
        
        self.data = {}
        self.trades = []
        self.portfolio_values = []
        
    def load_data(self):
        """Load historical data for all stocks (original and leveraged) with fallback to synthetic data"""
        print(f"Loading data from {self.runway_start} to {self.end_date}...")
        print("Using data utilities with synthetic leveraged product fallback\n")
        
        available_pairs = []
        
        # Load each stock pair with fallback to synthetic leveraged data
        for original_ticker, leveraged_ticker in self.stock_pairs.items():
            data_result = load_data_with_fallback(
                original_ticker, 
                leveraged_ticker,
                start_date=self.runway_start,
                end_date=self.end_date,
                use_synthetic=True,
                leverage_factor=2.0
            )
            
            if data_result['available']:
                self.data[original_ticker] = data_result['original_data']
                self.data[leveraged_ticker] = data_result['leveraged_data']
                available_pairs.append(original_ticker)
                
                if data_result['leveraged_is_synthetic']:
                    print(f"  ✓ {original_ticker}/{leveraged_ticker}: Using SYNTHETIC 2x data")
                else:
                    print(f"  ✓ {original_ticker}/{leveraged_ticker}: Using REAL ETF data")
        
        # Update stock pairs to only include available ones
        self.stock_pairs = {k: v for k, v in self.stock_pairs.items() if k in available_pairs}
        
        # Load benchmark (SPY)
        print(f"\nLoading benchmark {self.config['benchmark']['ticker']}...")
        try:
            spy_data = yf.download(self.config['benchmark']['ticker'], 
                                  start=self.runway_start, 
                                  end=self.end_date, 
                                  progress=False)
            self.data[self.config['benchmark']['ticker']] = spy_data
            print(f"  ✓ Benchmark loaded: {len(spy_data)} days")
        except Exception as e:
            print(f"  Error loading benchmark: {e}")
        
        print(f"\n{'='*70}")
        print(f"Data loading complete: {len(available_pairs)} stock pairs available")
        print(f"{'='*70}")
        
    def calculate_emas(self, ticker):
        """Calculate EMAs for a given ticker"""
        if ticker not in self.data:
            return None
        
        df = self.data[ticker].copy()
        df['EMA_5'] = df['Close'].ewm(span=self.ema_fast, adjust=False).mean()
        df['EMA_20'] = df['Close'].ewm(span=self.ema_medium, adjust=False).mean()
        df['EMA_120'] = df['Close'].ewm(span=self.ema_slow, adjust=False).mean()
        
        return df
    
    def detect_crossover(self, df, col1, col2):
        """
        Detect when col1 crosses above col2
        Returns boolean series
        """
        prev_below = df[col1].shift(1) <= df[col2].shift(1)
        curr_above = df[col1] > df[col2]
        return prev_below & curr_above
    
    def detect_crossunder(self, df, col1, col2):
        """
        Detect when col1 crosses below col2
        Returns boolean series
        """
        prev_above = df[col1].shift(1) >= df[col2].shift(1)
        curr_below = df[col1] < df[col2]
        return prev_above & curr_below
    
    def run_backtest(self):
        """Run the backtest"""
        print("\nRunning backtest...")
        
        # Calculate EMAs for all original stocks
        ema_data = {}
        for original_stock in self.stock_pairs.keys():
            df_with_ema = self.calculate_emas(original_stock)
            if df_with_ema is not None:
                ema_data[original_stock] = df_with_ema
        
        # Filter to actual trading period
        start_dt = datetime.strptime(self.start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(self.end_date, '%Y-%m-%d')
        
        # Initialize portfolio
        cash = self.initial_capital
        position = None  # {'stock': original_stock, 'leveraged': leveraged_ticker, 'shares': shares, 'entry_price': price, 'entry_date': date}
        
        # Get trading dates from SPY (most reliable)
        spy_data = self.data[self.config['benchmark']['ticker']]
        trading_dates = spy_data.loc[start_dt:end_dt].index
        
        print(f"Trading from {trading_dates[0].date()} to {trading_dates[-1].date()}")
        print(f"Total trading days: {len(trading_dates)}")
        
        # Track portfolio value daily
        for date in trading_dates:
            portfolio_value = cash
            
            # If in position, add position value
            if position is not None:
                leveraged_ticker = position['leveraged']
                if leveraged_ticker in self.data and date in self.data[leveraged_ticker].index:
                    current_price = float(self.data[leveraged_ticker].loc[date, 'Close'])
                    position_value = position['shares'] * current_price
                    portfolio_value = position_value
                    
                    # Check exit signal on original stock
                    original_stock = position['stock']
                    if original_stock in ema_data and date in ema_data[original_stock].index:
                        df = ema_data[original_stock]
                        
                        # Exit: 5 EMA crosses below 20 EMA
                        if self.detect_crossunder(df.loc[:date], 'EMA_5', 'EMA_20').iloc[-1]:
                            # Exit position
                            exit_price = current_price
                            exit_value = position['shares'] * exit_price
                            profit = exit_value - (position['shares'] * position['entry_price'])
                            profit_pct = (exit_price / position['entry_price'] - 1) * 100
                            
                            self.trades.append({
                                'original_stock': original_stock,
                                'leveraged_ticker': leveraged_ticker,
                                'entry_date': position['entry_date'],
                                'exit_date': date,
                                'entry_price': position['entry_price'],
                                'exit_price': exit_price,
                                'shares': position['shares'],
                                'profit': profit,
                                'profit_pct': profit_pct,
                                'days_held': (date - position['entry_date']).days
                            })
                            
                            cash = exit_value
                            portfolio_value = cash
                            position = None
                            
                            print(f"EXIT: {date.date()} - {original_stock}/{leveraged_ticker} at ${exit_price:.2f} | Profit: ${profit:.2f} ({profit_pct:.2f}%)")
            
            # If not in position, check for entry signals
            if position is None:
                # Check stocks in order, take first signal found
                for original_stock in self.stock_pairs.keys():
                    if original_stock not in ema_data:
                        continue
                    
                    leveraged_ticker = self.stock_pairs[original_stock]
                    if leveraged_ticker not in self.data:
                        continue
                    
                    df = ema_data[original_stock]
                    if date not in df.index or date not in self.data[leveraged_ticker].index:
                        continue
                    
                    # Entry: 5 EMA crosses above 120 EMA
                    if self.detect_crossover(df.loc[:date], 'EMA_5', 'EMA_120').iloc[-1]:
                        # Enter position on leveraged product
                        entry_price = float(self.data[leveraged_ticker].loc[date, 'Close'])
                        shares = (cash * self.position_size) / entry_price
                        
                        position = {
                            'stock': original_stock,
                            'leveraged': leveraged_ticker,
                            'shares': shares,
                            'entry_price': entry_price,
                            'entry_date': date
                        }
                        
                        portfolio_value = shares * entry_price
                        cash = 0  # All in
                        
                        print(f"ENTRY: {date.date()} - {original_stock}/{leveraged_ticker} at ${entry_price:.2f} | Shares: {shares:.2f}")
                        break  # Only one position at a time, stop checking other stocks
            
            self.portfolio_values.append({
                'date': date,
                'value': portfolio_value,
                'in_position': position is not None
            })
        
        # Close any remaining position at end
        if position is not None:
            leveraged_ticker = position['leveraged']
            if leveraged_ticker in self.data:
                last_date = trading_dates[-1]
                if last_date in self.data[leveraged_ticker].index:
                    exit_price = float(self.data[leveraged_ticker].loc[last_date, 'Close'])
                    exit_value = position['shares'] * exit_price
                    profit = exit_value - (position['shares'] * position['entry_price'])
                    profit_pct = (exit_price / position['entry_price'] - 1) * 100
                    
                    self.trades.append({
                        'original_stock': position['stock'],
                        'leveraged_ticker': leveraged_ticker,
                        'entry_date': position['entry_date'],
                        'exit_date': last_date,
                        'entry_price': position['entry_price'],
                        'exit_price': exit_price,
                        'shares': position['shares'],
                        'profit': profit,
                        'profit_pct': profit_pct,
                        'days_held': (last_date - position['entry_date']).days
                    })
                    
                    print(f"EXIT (end): {last_date.date()} - {position['stock']}/{leveraged_ticker} at ${exit_price:.2f} | Profit: ${profit:.2f} ({profit_pct:.2f}%)")
        
        print(f"\nBacktest complete. Total trades: {len(self.trades)}")
    
    def calculate_metrics(self):
        """Calculate performance metrics"""
        df_portfolio = pd.DataFrame(self.portfolio_values)
        
        initial_value = self.initial_capital
        final_value = df_portfolio['value'].iloc[-1]
        total_return = (final_value / initial_value - 1) * 100
        
        # Calculate CAGR
        start_date = df_portfolio['date'].iloc[0]
        end_date = df_portfolio['date'].iloc[-1]
        years = (end_date - start_date).days / 365.25
        cagr = (np.power(final_value / initial_value, 1 / years) - 1) * 100 if years > 0 else 0
        
        # Calculate benchmark (SPY buy and hold)
        spy_ticker = self.config['benchmark']['ticker']
        spy_data = self.data[spy_ticker]
        spy_start_price = float(spy_data.loc[start_date:, 'Close'].iloc[0])
        spy_end_price = float(spy_data.loc[:end_date, 'Close'].iloc[-1])
        spy_shares = self.initial_capital / spy_start_price
        spy_final_value = spy_shares * spy_end_price
        spy_total_return = (spy_final_value / self.initial_capital - 1) * 100
        spy_cagr = (np.power(spy_final_value / self.initial_capital, 1 / years) - 1) * 100 if years > 0 else 0
        
        # Win rate
        if len(self.trades) > 0:
            winning_trades = sum(1 for t in self.trades if t['profit'] > 0)
            win_rate = (winning_trades / len(self.trades)) * 100
            avg_profit = np.mean([t['profit'] for t in self.trades])
            avg_profit_pct = np.mean([t['profit_pct'] for t in self.trades])
        else:
            win_rate = 0
            avg_profit = 0
            avg_profit_pct = 0
        
        return {
            'initial_capital': initial_value,
            'final_value': final_value,
            'total_return': total_return,
            'cagr': cagr,
            'total_trades': len(self.trades),
            'win_rate': win_rate,
            'avg_profit': avg_profit,
            'avg_profit_pct': avg_profit_pct,
            'spy_final_value': spy_final_value,
            'spy_total_return': spy_total_return,
            'spy_cagr': spy_cagr,
            'outperformance': total_return - spy_total_return
        }
    
    def print_results(self):
        """Print backtest results"""
        metrics = self.calculate_metrics()
        
        print("\n" + "="*70)
        print("BACKTEST RESULTS - 5-20-120 EMA Strategy with 2x Leveraged Products")
        print("="*70)
        print(f"\nStrategy: {self.config['strategy_name']}")
        print(f"Period: {self.start_date} to {self.end_date}")
        print(f"\nPORTFOLIO PERFORMANCE:")
        print(f"  Initial Capital:    ${metrics['initial_capital']:,.2f}")
        print(f"  Final Value:        ${metrics['final_value']:,.2f}")
        print(f"  Total Return:       {metrics['total_return']:.2f}%")
        print(f"  CAGR:              {metrics['cagr']:.2f}%")
        
        print(f"\nTRADING STATISTICS:")
        print(f"  Total Trades:       {metrics['total_trades']}")
        print(f"  Win Rate:          {metrics['win_rate']:.2f}%")
        print(f"  Avg Profit/Trade:  ${metrics['avg_profit']:.2f} ({metrics['avg_profit_pct']:.2f}%)")
        
        print(f"\nBENCHMARK (SPY Buy & Hold):")
        print(f"  Initial Capital:    ${metrics['initial_capital']:,.2f}")
        print(f"  Final Value:        ${metrics['spy_final_value']:,.2f}")
        print(f"  Total Return:       {metrics['spy_total_return']:.2f}%")
        print(f"  CAGR:              {metrics['spy_cagr']:.2f}%")
        
        print(f"\nOUTPERFORMANCE:")
        print(f"  Strategy vs SPY:    {metrics['outperformance']:.2f}%")
        
        if len(self.trades) > 0:
            print(f"\nTRADE HISTORY:")
            print("-" * 120)
            print(f"{'Entry Date':<12} {'Exit Date':<12} {'Stock':<10} {'Leveraged':<10} {'Entry $':<10} {'Exit $':<10} {'Profit $':<12} {'Profit %':<10} {'Days':<8}")
            print("-" * 120)
            for trade in self.trades:
                print(f"{trade['entry_date'].date()!s:<12} {trade['exit_date'].date()!s:<12} {trade['original_stock']:<10} {trade['leveraged_ticker']:<10} "
                      f"${trade['entry_price']:<9.2f} ${trade['exit_price']:<9.2f} ${trade['profit']:<11.2f} {trade['profit_pct']:<9.2f}% {trade['days_held']:<8}")
        
        print("="*70)
        
        return metrics
    
    def save_results(self):
        """Save results to CSV files"""
        # Save trades
        if len(self.trades) > 0:
            trades_df = pd.DataFrame(self.trades)
            trades_df.to_csv('stocks-3x-strategy/trades.csv', index=False)
            print("\nTrades saved to stocks-3x-strategy/trades.csv")
        
        # Save portfolio values
        portfolio_df = pd.DataFrame(self.portfolio_values)
        portfolio_df.to_csv('stocks-3x-strategy/portfolio_values.csv', index=False)
        print("Portfolio values saved to stocks-3x-strategy/portfolio_values.csv")
        
        # Save metrics
        metrics = self.calculate_metrics()
        metrics_df = pd.DataFrame([metrics])
        metrics_df.to_csv('stocks-3x-strategy/performance_metrics.csv', index=False)
        print("Performance metrics saved to stocks-3x-strategy/performance_metrics.csv")
