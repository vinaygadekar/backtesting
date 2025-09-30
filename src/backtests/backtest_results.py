"""
Backtest results class for analyzing strategy performance.
"""

import pandas as pd
import numpy as np
import vectorbt as vbt
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class BacktestResults:
    """
    Class to store and analyze backtest results.
    """
    
    def __init__(self, portfolio: vbt.Portfolio, strategy, data: pd.DataFrame, initial_cash: float):
        """
        Initialize backtest results.
        
        Args:
            portfolio: VectorBT portfolio object
            strategy: Strategy instance used
            data: Strategy data with signals
            initial_cash: Initial cash amount
        """
        self.portfolio = portfolio
        self.strategy = strategy
        self.data = data
        self.initial_cash = initial_cash
        self._metrics = None
        
    @property
    def total_return(self) -> float:
        """Total return of the strategy."""
        return self.portfolio.total_return()
    
    @property
    def annualized_return(self) -> float:
        """Annualized return of the strategy."""
        return self.portfolio.annualized_return()
    
    @property
    def sharpe_ratio(self) -> float:
        """Sharpe ratio of the strategy."""
        return self.portfolio.sharpe_ratio()
    
    @property
    def max_drawdown(self) -> float:
        """Maximum drawdown of the strategy."""
        return self.portfolio.max_drawdown()
    
    @property
    def volatility(self) -> float:
        """Volatility (standard deviation of returns)."""
        returns = self.portfolio.returns()
        return returns.std() * np.sqrt(252)  # Annualized
    
    @property
    def win_rate(self) -> float:
        """Win rate (percentage of profitable trades)."""
        trades = self.portfolio.trades
        try:
            trades_df = trades.records_readable
            if len(trades_df) == 0 or 'pnl' not in trades_df.columns:
                return 0.0
            winning_trades = trades_df['pnl'] > 0
            return winning_trades.mean()
        except (KeyError, AttributeError):
            return 0.0
    
    @property
    def profit_factor(self) -> float:
        """Profit factor (gross profit / gross loss)."""
        trades = self.portfolio.trades
        try:
            trades_df = trades.records_readable
            if len(trades_df) == 0 or 'pnl' not in trades_df.columns:
                return 0.0
            
            pnl = trades_df['pnl']
            gross_profit = pnl[pnl > 0].sum()
            gross_loss = abs(pnl[pnl < 0].sum())
            
            if gross_loss == 0:
                return np.inf if gross_profit > 0 else 0.0
            
            return gross_profit / gross_loss
        except (KeyError, AttributeError):
            return 0.0
    
    @property
    def num_trades(self) -> int:
        """Total number of trades."""
        return len(self.portfolio.trades.records_readable)
    
    @property
    def avg_trade_duration(self) -> float:
        """Average trade duration in days."""
        trades = self.portfolio.trades.records_readable
        if len(trades) == 0:
            return 0.0
        
        durations = (trades['exit_idx'] - trades['entry_idx']).mean()
        return durations
    
    def get_comprehensive_metrics(self) -> Dict[str, Any]:
        """
        Get comprehensive performance metrics.
        
        Returns:
            Dictionary of performance metrics
        """
        if self._metrics is not None:
            return self._metrics
        
        # Basic performance metrics
        metrics = {
            'total_return': self.total_return,
            'annualized_return': self.annualized_return,
            'volatility': self.volatility,
            'sharpe_ratio': self.sharpe_ratio,
            'max_drawdown': self.max_drawdown,
            'calmar_ratio': self.annualized_return / abs(self.max_drawdown) if self.max_drawdown != 0 else 0,
        }
        
        # Trade-based metrics
        try:
            trades = self.portfolio.trades.records_readable
            if len(trades) > 0 and 'pnl' in trades.columns:
                pnl = trades['pnl']
                
                metrics.update({
                    'num_trades': self.num_trades,
                    'win_rate': self.win_rate,
                    'profit_factor': self.profit_factor,
                    'avg_trade_duration': self.avg_trade_duration,
                    'avg_trade_pnl': pnl.mean(),
                    'best_trade': pnl.max(),
                    'worst_trade': pnl.min(),
                    'avg_winning_trade': pnl[pnl > 0].mean() if (pnl > 0).any() else 0,
                    'avg_losing_trade': pnl[pnl < 0].mean() if (pnl < 0).any() else 0,
                })
            else:
                metrics.update({
                    'num_trades': 0,
                    'win_rate': 0,
                    'profit_factor': 0,
                    'avg_trade_duration': 0,
                    'avg_trade_pnl': 0,
                    'best_trade': 0,
                    'worst_trade': 0,
                    'avg_winning_trade': 0,
                    'avg_losing_trade': 0,
                })
        except (KeyError, AttributeError):
            metrics.update({
                'num_trades': 0,
                'win_rate': 0,
                'profit_factor': 0,
                'avg_trade_duration': 0,
                'avg_trade_pnl': 0,
                'best_trade': 0,
                'worst_trade': 0,
                'avg_winning_trade': 0,
                'avg_losing_trade': 0,
            })
        
        # Risk metrics
        returns = self.portfolio.returns()
        if len(returns) > 0:
            metrics.update({
                'skewness': returns.skew(),
                'kurtosis': returns.kurtosis(),
                'var_95': returns.quantile(0.05),  # Value at Risk (95%)
                'cvar_95': returns[returns <= returns.quantile(0.05)].mean(),  # Conditional VaR
            })
        
        # Drawdown analysis
        try:
            drawdowns = self.portfolio.drawdowns.records_readable
            if len(drawdowns) > 0 and 'drawdown' in drawdowns.columns:
                metrics.update({
                    'num_drawdown_periods': len(drawdowns),
                    'avg_drawdown': drawdowns['drawdown'].mean(),
                    'max_drawdown_duration': drawdowns['duration'].max() if 'duration' in drawdowns.columns else 0,
                    'avg_drawdown_duration': drawdowns['duration'].mean() if 'duration' in drawdowns.columns else 0,
                })
        except (KeyError, AttributeError):
            # No drawdown data available
            pass
        
        # Strategy-specific metrics
        if hasattr(self.strategy, 'get_strategy_metrics'):
            strategy_metrics = self.strategy.get_strategy_metrics(self.data)
            metrics.update(strategy_metrics)
        
        # Benchmark comparison (if available)
        if 'close' in self.data.columns:
            buy_hold_return = (self.data['close'].iloc[-1] / self.data['close'].iloc[0]) - 1
            metrics['buy_hold_return'] = buy_hold_return
            metrics['excess_return'] = self.total_return - buy_hold_return
        
        self._metrics = metrics
        return metrics
    
    def get_monthly_returns(self) -> pd.Series:
        """
        Get monthly returns.
        
        Returns:
            Series of monthly returns
        """
        returns = self.portfolio.returns()
        monthly_returns = returns.resample('M').apply(lambda x: (1 + x).prod() - 1)
        return monthly_returns
    
    def get_yearly_returns(self) -> pd.Series:
        """
        Get yearly returns.
        
        Returns:
            Series of yearly returns
        """
        returns = self.portfolio.returns()
        yearly_returns = returns.resample('Y').apply(lambda x: (1 + x).prod() - 1)
        return yearly_returns
    
    def get_rolling_metrics(self, window: int = 252) -> pd.DataFrame:
        """
        Get rolling performance metrics.
        
        Args:
            window: Rolling window size (default: 252 days = 1 year)
            
        Returns:
            DataFrame with rolling metrics
        """
        returns = self.portfolio.returns()
        
        rolling_metrics = pd.DataFrame(index=returns.index)
        rolling_metrics['rolling_return'] = returns.rolling(window).apply(lambda x: (1 + x).prod() - 1)
        rolling_metrics['rolling_volatility'] = returns.rolling(window).std() * np.sqrt(252)
        rolling_metrics['rolling_sharpe'] = (
            rolling_metrics['rolling_return'] / rolling_metrics['rolling_volatility']
        )
        
        # Rolling max drawdown
        cumulative_returns = (1 + returns).cumprod()
        rolling_max = cumulative_returns.rolling(window).max()
        rolling_metrics['rolling_drawdown'] = (cumulative_returns - rolling_max) / rolling_max
        
        return rolling_metrics
    
    def print_summary(self) -> None:
        """Print a summary of the backtest results."""
        metrics = self.get_comprehensive_metrics()
        
        print(f"\n{'='*50}")
        print(f"BACKTEST RESULTS: {self.strategy.name}")
        print(f"{'='*50}")
        
        print(f"\nPERFORMANCE METRICS:")
        print(f"Total Return:        {metrics['total_return']:.2%}")
        print(f"Annualized Return:   {metrics['annualized_return']:.2%}")
        print(f"Volatility:          {metrics['volatility']:.2%}")
        print(f"Sharpe Ratio:        {metrics['sharpe_ratio']:.2f}")
        print(f"Max Drawdown:        {metrics['max_drawdown']:.2%}")
        print(f"Calmar Ratio:        {metrics['calmar_ratio']:.2f}")
        
        print(f"\nTRADE STATISTICS:")
        print(f"Number of Trades:    {metrics['num_trades']}")
        print(f"Win Rate:            {metrics['win_rate']:.2%}")
        print(f"Profit Factor:       {metrics['profit_factor']:.2f}")
        print(f"Avg Trade Duration:  {metrics['avg_trade_duration']:.1f} days")
        
        if metrics['num_trades'] > 0:
            print(f"Best Trade:          {metrics['best_trade']:.2f}")
            print(f"Worst Trade:         {metrics['worst_trade']:.2f}")
            print(f"Avg Winning Trade:   {metrics['avg_winning_trade']:.2f}")
            print(f"Avg Losing Trade:    {metrics['avg_losing_trade']:.2f}")
        
        if 'buy_hold_return' in metrics:
            print(f"\nBENCHMARK COMPARISON:")
            print(f"Buy & Hold Return:   {metrics['buy_hold_return']:.2%}")
            print(f"Excess Return:       {metrics['excess_return']:.2%}")
        
        print(f"\n{'='*50}")
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert results to dictionary format.
        
        Returns:
            Dictionary representation of results
        """
        return {
            'strategy_name': self.strategy.name,
            'strategy_parameters': self.strategy.parameters,
            'metrics': self.get_comprehensive_metrics(),
            'num_data_points': len(self.data),
            'start_date': self.data.index[0],
            'end_date': self.data.index[-1],
        }
