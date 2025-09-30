"""
Specialized backtest runner for the 20-120 EMA strategy.
This handles the complex position sizing and state management required by the strategy.
"""

import pandas as pd
import numpy as np
import sys
import os
import yaml
from typing import Dict, Any, Optional
import logging

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.data.data_loader import DataLoader
from ema_20_120_strategy import EMA20120Strategy

logger = logging.getLogger(__name__)


class EMA20120BacktestRunner:
    """
    Specialized backtest runner for EMA 20-120 strategy.
    
    This runner handles the complex position sizing logic where positions
    can be built up incrementally (25% at a time) and partially exited.
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize the backtest runner.
        
        Args:
            config_path: Path to configuration file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.data_loader = DataLoader()
        self.results = None
        
    def load_data(self, signal_symbol: str = None, trading_symbol: str = None, start_date: str = None, end_date: str = None) -> tuple:
        """Load data for backtesting - both signal and trading symbols"""
        signal_symbol = signal_symbol or self.config['data']['signal_symbol']
        trading_symbol = trading_symbol or self.config['data']['trading_symbol']
        start_date = start_date or self.config['backtest']['start_date']
        end_date = end_date or self.config['backtest']['end_date']
        
        logger.info(f"Loading signal data for {signal_symbol} from {start_date} to {end_date}")
        signal_data = self.data_loader.fetch_yahoo_data(
            symbol=signal_symbol,
            start_date=start_date,
            end_date=end_date,
            interval=self.config['data']['interval']
        )
        
        logger.info(f"Loading trading data for {trading_symbol} from {start_date} to {end_date}")
        trading_data = self.data_loader.fetch_yahoo_data(
            symbol=trading_symbol,
            start_date=start_date,
            end_date=end_date,
            interval=self.config['data']['interval']
        )
        
        return signal_data, trading_data
    
    def run_backtest(self, signal_data: pd.DataFrame = None, trading_data: pd.DataFrame = None, 
                     signal_symbol: str = None, trading_symbol: str = None) -> Dict[str, Any]:
        """
        Run the backtest with proper position sizing simulation using dual symbols.
        
        Args:
            signal_data: Price data for signal generation (if None, will load from config)
            trading_data: Price data for actual trading (if None, will load from config)
            signal_symbol: Symbol for signal generation (if None, will use config)
            trading_symbol: Symbol for trading (if None, will use config)
            
        Returns:
            Dictionary with backtest results
        """
        if signal_data is None or trading_data is None:
            signal_data, trading_data = self.load_data(signal_symbol, trading_symbol)
        
        # Initialize strategy
        strategy = EMA20120Strategy(parameters=self.config['parameters'])
        
        # Run strategy on signal data to get signals
        logger.info("Running strategy to generate signals on signal data...")
        prepared_signal_data = strategy.prepare_data(signal_data)
        signals_df = strategy.generate_signals(prepared_signal_data)
        
        # Align trading data with signal data dates
        logger.info("Aligning trading data with signal dates...")
        aligned_trading_data = trading_data.reindex(prepared_signal_data.index, method='ffill')
        
        # Combine signal data with trading prices and signals
        full_data = prepared_signal_data.copy()
        full_data['trading_close'] = aligned_trading_data['close']
        full_data['trading_high'] = aligned_trading_data['high']
        full_data['trading_low'] = aligned_trading_data['low']
        
        for col in signals_df.columns:
            full_data[col] = signals_df[col]
        
        # Run position-based backtest using trading prices
        logger.info("Running position-based backtest simulation using trading prices...")
        backtest_results = self._simulate_trading_dual_symbol(full_data)
        
        # Calculate performance metrics
        performance_metrics = self._calculate_performance_metrics_dual_symbol(backtest_results, full_data)
        
        # Combine all results
        results = {
            'strategy_name': strategy.name,
            'config': self.config,
            'signal_data': prepared_signal_data,
            'trading_data': aligned_trading_data,
            'combined_data': full_data,
            'trading_results': backtest_results,
            'performance_metrics': performance_metrics,
            'strategy_summary': strategy.get_strategy_summary(signals_df)
        }
        
        self.results = results
        return results
    
    def _simulate_trading(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Simulate trading with proper position sizing and cash management.
        
        Args:
            data: DataFrame with price data and signals
            
        Returns:
            Dictionary with trading simulation results
        """
        initial_cash = self.config['backtest']['initial_cash']
        commission_rate = self.config['backtest']['commission']
        
        # Initialize tracking variables
        cash = initial_cash
        shares = 0.0
        portfolio_values = []
        cash_values = []
        shares_values = []
        trades = []
        
        for i, (date, row) in enumerate(data.iterrows()):
            current_price = row['close']
            position_change = row['position_change']
            signal = row['signal']
            
            # Calculate current portfolio value
            portfolio_value = cash + (shares * current_price)
            
            # Execute trades if there's a position change
            if position_change != 0:
                if position_change > 0:  # Buy
                    # Calculate dollar amount to invest
                    dollar_amount = portfolio_value * position_change
                    shares_to_buy = dollar_amount / current_price
                    commission = dollar_amount * commission_rate
                    
                    if cash >= (dollar_amount + commission):
                        shares += shares_to_buy
                        cash -= (dollar_amount + commission)
                        
                        trades.append({
                            'date': date,
                            'action': 'BUY',
                            'shares': shares_to_buy,
                            'price': current_price,
                            'value': dollar_amount,
                            'commission': commission,
                            'reason': row['action_reason']
                        })
                        
                        logger.debug(f"{date}: BUY {shares_to_buy:.2f} shares at ${current_price:.2f}")
                
                elif position_change < 0:  # Sell
                    # Calculate shares to sell (negative position_change)
                    shares_to_sell = shares * abs(position_change)
                    dollar_amount = shares_to_sell * current_price
                    commission = dollar_amount * commission_rate
                    
                    if shares >= shares_to_sell:
                        shares -= shares_to_sell
                        cash += (dollar_amount - commission)
                        
                        trades.append({
                            'date': date,
                            'action': 'SELL',
                            'shares': shares_to_sell,
                            'price': current_price,
                            'value': dollar_amount,
                            'commission': commission,
                            'reason': row['action_reason']
                        })
                        
                        logger.debug(f"{date}: SELL {shares_to_sell:.2f} shares at ${current_price:.2f}")
            
            # Record daily values
            portfolio_value = cash + (shares * current_price)
            portfolio_values.append(portfolio_value)
            cash_values.append(cash)
            shares_values.append(shares)
        
        # Create results DataFrame
        results_df = pd.DataFrame({
            'date': data.index,
            'portfolio_value': portfolio_values,
            'cash': cash_values,
            'shares': shares_values,
            'price': data['close'].values
        })
        results_df.set_index('date', inplace=True)
        
        return {
            'results_df': results_df,
            'trades': trades,
            'final_portfolio_value': portfolio_values[-1],
            'final_cash': cash_values[-1],
            'final_shares': shares_values[-1],
            'total_trades': len(trades),
            'initial_cash': initial_cash
        }
    
    def _simulate_trading_dual_symbol(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Simulate trading with dual symbols - signals from one, trades on another.
        
        Args:
            data: DataFrame with signal data and trading prices
            
        Returns:
            Dictionary with trading simulation results
        """
        initial_cash = self.config['backtest']['initial_cash']
        commission_rate = self.config['backtest']['commission']
        
        # Initialize tracking variables
        cash = initial_cash
        shares = 0.0
        portfolio_values = []
        cash_values = []
        shares_values = []
        trades = []
        
        for i, (date, row) in enumerate(data.iterrows()):
            # Use trading price for actual transactions
            current_trading_price = row['trading_close']
            position_change = row['position_change']
            signal = row['signal']
            
            # Calculate current portfolio value using trading price
            portfolio_value = cash + (shares * current_trading_price)
            
            # Execute trades if there's a position change
            if position_change != 0:
                if position_change > 0:  # Buy TQQQ
                    # Calculate dollar amount to invest
                    dollar_amount = portfolio_value * position_change
                    shares_to_buy = dollar_amount / current_trading_price
                    commission = dollar_amount * commission_rate
                    
                    if cash >= (dollar_amount + commission):
                        shares += shares_to_buy
                        cash -= (dollar_amount + commission)
                        
                        trades.append({
                            'date': date,
                            'action': 'BUY',
                            'shares': shares_to_buy,
                            'price': current_trading_price,
                            'value': dollar_amount,
                            'commission': commission,
                            'reason': row['action_reason'],
                            'symbol': 'TQQQ'
                        })
                        
                        logger.debug(f"{date}: BUY {shares_to_buy:.2f} TQQQ shares at ${current_trading_price:.2f}")
                
                elif position_change < 0:  # Sell TQQQ
                    # Calculate shares to sell (negative position_change)
                    shares_to_sell = shares * abs(position_change)
                    dollar_amount = shares_to_sell * current_trading_price
                    commission = dollar_amount * commission_rate
                    
                    if shares >= shares_to_sell:
                        shares -= shares_to_sell
                        cash += (dollar_amount - commission)
                        
                        trades.append({
                            'date': date,
                            'action': 'SELL',
                            'shares': shares_to_sell,
                            'price': current_trading_price,
                            'value': dollar_amount,
                            'commission': commission,
                            'reason': row['action_reason'],
                            'symbol': 'TQQQ'
                        })
                        
                        logger.debug(f"{date}: SELL {shares_to_sell:.2f} TQQQ shares at ${current_trading_price:.2f}")
            
            # Record daily values using trading price
            portfolio_value = cash + (shares * current_trading_price)
            portfolio_values.append(portfolio_value)
            cash_values.append(cash)
            shares_values.append(shares)
        
        # Create results DataFrame
        results_df = pd.DataFrame({
            'date': data.index,
            'portfolio_value': portfolio_values,
            'cash': cash_values,
            'shares': shares_values,
            'trading_price': data['trading_close'].values
        })
        results_df.set_index('date', inplace=True)
        
        return {
            'results_df': results_df,
            'trades': trades,
            'final_portfolio_value': portfolio_values[-1],
            'final_cash': cash_values[-1],
            'final_shares': shares_values[-1],
            'total_trades': len(trades),
            'initial_cash': initial_cash
        }
    
    def _calculate_performance_metrics_dual_symbol(self, trading_results: Dict, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate performance metrics for dual symbol strategy"""
        results_df = trading_results['results_df']
        initial_value = trading_results['initial_cash']
        final_value = trading_results['final_portfolio_value']
        
        # Calculate returns based on TQQQ portfolio performance
        portfolio_returns = results_df['portfolio_value'].pct_change().dropna()
        
        # Total return
        total_return = (final_value - initial_value) / initial_value
        
        # Annualized return
        days = len(results_df)
        years = days / 252  # Assuming 252 trading days per year
        annualized_return = (final_value / initial_value) ** (1/years) - 1 if years > 0 else 0
        
        # Volatility (annualized)
        volatility = portfolio_returns.std() * np.sqrt(252)
        
        # Sharpe ratio
        risk_free_rate = self.config['analysis']['risk_free_rate']
        excess_return = annualized_return - risk_free_rate
        sharpe_ratio = excess_return / volatility if volatility > 0 else 0
        
        # Maximum drawdown
        rolling_max = results_df['portfolio_value'].expanding().max()
        drawdowns = (results_df['portfolio_value'] - rolling_max) / rolling_max
        max_drawdown = drawdowns.min()
        
        # Win rate (if we have trades)
        trades = trading_results['trades']
        win_rate = 0
        if len(trades) > 1:
            # Calculate P&L for each trade pair (buy-sell)
            buy_trades = [t for t in trades if t['action'] == 'BUY']
            sell_trades = [t for t in trades if t['action'] == 'SELL']
            
            wins = 0
            total_trade_pairs = min(len(buy_trades), len(sell_trades))
            
            for i in range(total_trade_pairs):
                if sell_trades[i]['price'] > buy_trades[i]['price']:
                    wins += 1
            
            win_rate = wins / total_trade_pairs if total_trade_pairs > 0 else 0
        
        # Calculate benchmark performance (QQQ buy and hold)
        benchmark_return = (data['close'].iloc[-1] - data['close'].iloc[0]) / data['close'].iloc[0]
        
        # Calculate TQQQ buy and hold for comparison
        tqqq_buy_hold_return = (data['trading_close'].iloc[-1] - data['trading_close'].iloc[0]) / data['trading_close'].iloc[0]
        
        return {
            'total_return': total_return,
            'annualized_return': annualized_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'benchmark_return': benchmark_return,  # QQQ buy & hold
            'tqqq_buy_hold_return': tqqq_buy_hold_return,  # TQQQ buy & hold
            'excess_return_vs_benchmark': total_return - benchmark_return,
            'excess_return_vs_tqqq_buy_hold': total_return - tqqq_buy_hold_return,
            'final_portfolio_value': final_value,
            'total_trades': len(trades)
        }
    
    def _calculate_performance_metrics(self, trading_results: Dict, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate performance metrics"""
        results_df = trading_results['results_df']
        initial_value = trading_results['initial_cash']
        final_value = trading_results['final_portfolio_value']
        
        # Calculate returns
        portfolio_returns = results_df['portfolio_value'].pct_change().dropna()
        
        # Total return
        total_return = (final_value - initial_value) / initial_value
        
        # Annualized return
        days = len(results_df)
        years = days / 252  # Assuming 252 trading days per year
        annualized_return = (final_value / initial_value) ** (1/years) - 1 if years > 0 else 0
        
        # Volatility (annualized)
        volatility = portfolio_returns.std() * np.sqrt(252)
        
        # Sharpe ratio
        risk_free_rate = self.config['analysis']['risk_free_rate']
        excess_return = annualized_return - risk_free_rate
        sharpe_ratio = excess_return / volatility if volatility > 0 else 0
        
        # Maximum drawdown
        rolling_max = results_df['portfolio_value'].expanding().max()
        drawdowns = (results_df['portfolio_value'] - rolling_max) / rolling_max
        max_drawdown = drawdowns.min()
        
        # Win rate (if we have trades)
        trades = trading_results['trades']
        win_rate = 0
        if len(trades) > 1:
            # Calculate P&L for each trade pair (buy-sell)
            buy_trades = [t for t in trades if t['action'] == 'BUY']
            sell_trades = [t for t in trades if t['action'] == 'SELL']
            
            wins = 0
            total_trade_pairs = min(len(buy_trades), len(sell_trades))
            
            for i in range(total_trade_pairs):
                if sell_trades[i]['price'] > buy_trades[i]['price']:
                    wins += 1
            
            win_rate = wins / total_trade_pairs if total_trade_pairs > 0 else 0
        
        # Calculate benchmark performance (buy and hold)
        benchmark_return = (data['close'].iloc[-1] - data['close'].iloc[0]) / data['close'].iloc[0]
        
        return {
            'total_return': total_return,
            'annualized_return': annualized_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'benchmark_return': benchmark_return,
            'excess_return_vs_benchmark': total_return - benchmark_return,
            'final_portfolio_value': final_value,
            'total_trades': len(trades)
        }
    
    def generate_report(self) -> str:
        """Generate a text report of the backtest results"""
        if self.results is None:
            return "No backtest results available. Run backtest first."
        
        perf = self.results['performance_metrics']
        strategy_summary = self.results['strategy_summary']
        
        # Handle dual symbol configuration
        signal_symbol = self.config['data'].get('signal_symbol', 'QQQ')
        trading_symbol = self.config['data'].get('trading_symbol', 'TQQQ')
        
        report = f"""
=== 20-120 EMA Strategy Backtest Report (Dual Symbol) ===

Strategy: {self.results['strategy_name']}
Period: {self.config['backtest']['start_date']} to {self.config['backtest']['end_date']}
Signal Symbol: {signal_symbol} (for EMA analysis)
Trading Symbol: {trading_symbol} (for actual trades)
Initial Capital: ${self.config['backtest']['initial_cash']:,.2f}

=== Performance Metrics ===
Total Return: {perf['total_return']:.2%}
Annualized Return: {perf['annualized_return']:.2%}
Volatility: {perf['volatility']:.2%}
Sharpe Ratio: {perf['sharpe_ratio']:.2f}
Maximum Drawdown: {perf['max_drawdown']:.2%}
Win Rate: {perf['win_rate']:.2%}

=== Benchmark Comparison ===
{signal_symbol} Buy & Hold Return: {perf['benchmark_return']:.2%}"""
        
        # Add TQQQ buy & hold comparison if available
        if 'tqqq_buy_hold_return' in perf:
            report += f"""
{trading_symbol} Buy & Hold Return: {perf['tqqq_buy_hold_return']:.2%}
Excess Return vs {signal_symbol}: {perf['excess_return_vs_benchmark']:.2%}
Excess Return vs {trading_symbol} Buy & Hold: {perf['excess_return_vs_tqqq_buy_hold']:.2%}"""
        else:
            report += f"""
Excess Return vs {signal_symbol}: {perf['excess_return_vs_benchmark']:.2%}"""
        
        report += f"""

=== Trading Statistics ===
Total Trades: {perf['total_trades']}
Buy Signals: {strategy_summary['buy_signals']}
Sell Signals: {strategy_summary['sell_signals']}
Max Position Size: {strategy_summary['max_position_size']:.1%}
Avg Position Size: {strategy_summary['avg_position_size']:.1%}

=== Final Portfolio ===
Final Portfolio Value: ${perf['final_portfolio_value']:,.2f}
Total Profit/Loss: ${perf['final_portfolio_value'] - self.config['backtest']['initial_cash']:,.2f}

=== Action Breakdown ===
"""
        
        for action, count in strategy_summary['action_breakdown'].items():
            report += f"{action}: {count}\n"
        
        return report
    
    def save_results(self, output_dir: str = None):
        """Save backtest results to files"""
        if self.results is None:
            logger.error("No results to save. Run backtest first.")
            return
        
        if output_dir is None:
            output_dir = os.path.join(os.path.dirname(__file__), 'results')
        
        os.makedirs(output_dir, exist_ok=True)
        
        # Save detailed data - use combined_data if available, otherwise fall back to data
        data_to_save = self.results.get('combined_data', self.results.get('data'))
        if data_to_save is not None:
            data_to_save.to_csv(os.path.join(output_dir, 'strategy_data.csv'))
        
        # Save signal data separately if available
        if 'signal_data' in self.results:
            self.results['signal_data'].to_csv(os.path.join(output_dir, 'signal_data.csv'))
        
        # Save trading data separately if available
        if 'trading_data' in self.results:
            self.results['trading_data'].to_csv(os.path.join(output_dir, 'trading_data.csv'))
        
        # Save trading results
        trading_df = self.results['trading_results']['results_df']
        trading_df.to_csv(os.path.join(output_dir, 'portfolio_values.csv'))
        
        # Save trades
        trades_df = pd.DataFrame(self.results['trading_results']['trades'])
        if not trades_df.empty:
            trades_df.to_csv(os.path.join(output_dir, 'trades.csv'), index=False)
        
        # Save performance report
        report = self.generate_report()
        with open(os.path.join(output_dir, 'performance_report.txt'), 'w') as f:
            f.write(report)
        
        logger.info(f"Results saved to {output_dir}")
