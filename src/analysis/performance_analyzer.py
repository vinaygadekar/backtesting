"""
Performance analyzer for detailed backtest analysis and comparison.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from ..backtests.backtest_results import BacktestResults
import logging

logger = logging.getLogger(__name__)


class PerformanceAnalyzer:
    """
    Analyzer for detailed performance analysis and strategy comparison.
    """
    
    def __init__(self):
        self.results = {}
    
    def add_results(self, name: str, results: BacktestResults) -> None:
        """
        Add backtest results for analysis.
        
        Args:
            name: Name identifier for the results
            results: BacktestResults object
        """
        self.results[name] = results
        logger.info(f"Added results for {name}")
    
    def compare_strategies(self, metric: str = 'sharpe_ratio') -> pd.DataFrame:
        """
        Compare multiple strategies on a specific metric.
        
        Args:
            metric: Metric to compare ('sharpe_ratio', 'total_return', etc.)
            
        Returns:
            DataFrame with strategy comparison
        """
        if not self.results:
            logger.warning("No results to compare")
            return pd.DataFrame()
        
        comparison_data = []
        
        for name, results in self.results.items():
            metrics = results.get_comprehensive_metrics()
            
            comparison_data.append({
                'strategy': name,
                'total_return': metrics.get('total_return', 0),
                'annualized_return': metrics.get('annualized_return', 0),
                'volatility': metrics.get('volatility', 0),
                'sharpe_ratio': metrics.get('sharpe_ratio', 0),
                'max_drawdown': metrics.get('max_drawdown', 0),
                'calmar_ratio': metrics.get('calmar_ratio', 0),
                'win_rate': metrics.get('win_rate', 0),
                'profit_factor': metrics.get('profit_factor', 0),
                'num_trades': metrics.get('num_trades', 0),
            })
        
        df = pd.DataFrame(comparison_data)
        df = df.set_index('strategy')
        
        # Sort by the specified metric
        if metric in df.columns:
            df = df.sort_values(metric, ascending=False)
        
        return df
    
    def risk_return_analysis(self) -> pd.DataFrame:
        """
        Perform risk-return analysis.
        
        Returns:
            DataFrame with risk-return metrics
        """
        risk_return_data = []
        
        for name, results in self.results.items():
            metrics = results.get_comprehensive_metrics()
            
            risk_return_data.append({
                'strategy': name,
                'return': metrics.get('annualized_return', 0),
                'risk': metrics.get('volatility', 0),
                'sharpe': metrics.get('sharpe_ratio', 0),
                'max_dd': metrics.get('max_drawdown', 0),
                'calmar': metrics.get('calmar_ratio', 0),
                'skewness': metrics.get('skewness', 0),
                'kurtosis': metrics.get('kurtosis', 0),
                'var_95': metrics.get('var_95', 0),
            })
        
        return pd.DataFrame(risk_return_data).set_index('strategy')
    
    def correlation_analysis(self) -> pd.DataFrame:
        """
        Analyze correlation between strategy returns.
        
        Returns:
            Correlation matrix of strategy returns
        """
        if len(self.results) < 2:
            logger.warning("Need at least 2 strategies for correlation analysis")
            return pd.DataFrame()
        
        returns_data = {}
        
        for name, results in self.results.items():
            returns = results.portfolio.returns()
            returns_data[name] = returns
        
        returns_df = pd.DataFrame(returns_data)
        correlation_matrix = returns_df.corr()
        
        return correlation_matrix
    
    def drawdown_analysis(self) -> Dict[str, pd.DataFrame]:
        """
        Analyze drawdown characteristics for all strategies.
        
        Returns:
            Dictionary of strategy name -> drawdown analysis
        """
        drawdown_analysis = {}
        
        for name, results in self.results.items():
            portfolio = results.portfolio
            
            # Get drawdown records
            drawdowns = portfolio.drawdowns.records_readable
            
            if len(drawdowns) > 0:
                analysis = {
                    'num_drawdowns': len(drawdowns),
                    'max_drawdown': drawdowns['drawdown'].max(),
                    'avg_drawdown': drawdowns['drawdown'].mean(),
                    'max_duration': drawdowns['duration'].max(),
                    'avg_duration': drawdowns['duration'].mean(),
                    'recovery_factor': results.total_return / abs(drawdowns['drawdown'].max()) if drawdowns['drawdown'].max() != 0 else 0
                }
                
                drawdown_analysis[name] = pd.Series(analysis)
            else:
                drawdown_analysis[name] = pd.Series({
                    'num_drawdowns': 0,
                    'max_drawdown': 0,
                    'avg_drawdown': 0,
                    'max_duration': 0,
                    'avg_duration': 0,
                    'recovery_factor': 0
                })
        
        return drawdown_analysis
    
    def monthly_performance_analysis(self) -> Dict[str, pd.DataFrame]:
        """
        Analyze monthly performance patterns.
        
        Returns:
            Dictionary of strategy name -> monthly analysis
        """
        monthly_analysis = {}
        
        for name, results in self.results.items():
            monthly_returns = results.get_monthly_returns()
            
            if len(monthly_returns) > 0:
                analysis = pd.DataFrame({
                    'returns': monthly_returns,
                    'month': monthly_returns.index.month,
                    'year': monthly_returns.index.year
                })
                
                # Monthly statistics
                monthly_stats = analysis.groupby('month')['returns'].agg([
                    'mean', 'std', 'min', 'max', 'count'
                ]).round(4)
                
                monthly_stats.index = [
                    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'
                ][:len(monthly_stats)]
                
                monthly_analysis[name] = monthly_stats
        
        return monthly_analysis
    
    def trade_analysis(self) -> Dict[str, Dict[str, Any]]:
        """
        Analyze trading patterns and characteristics.
        
        Returns:
            Dictionary of strategy name -> trade analysis
        """
        trade_analysis = {}
        
        for name, results in self.results.items():
            trades = results.portfolio.trades.records_readable
            
            if len(trades) > 0:
                pnl = trades['pnl']
                durations = trades['exit_idx'] - trades['entry_idx']
                
                winning_trades = pnl[pnl > 0]
                losing_trades = pnl[pnl < 0]
                
                analysis = {
                    'total_trades': len(trades),
                    'winning_trades': len(winning_trades),
                    'losing_trades': len(losing_trades),
                    'win_rate': len(winning_trades) / len(trades),
                    'avg_win': winning_trades.mean() if len(winning_trades) > 0 else 0,
                    'avg_loss': losing_trades.mean() if len(losing_trades) > 0 else 0,
                    'largest_win': winning_trades.max() if len(winning_trades) > 0 else 0,
                    'largest_loss': losing_trades.min() if len(losing_trades) > 0 else 0,
                    'avg_duration': durations.mean(),
                    'max_duration': durations.max(),
                    'min_duration': durations.min(),
                    'profit_factor': winning_trades.sum() / abs(losing_trades.sum()) if len(losing_trades) > 0 else np.inf,
                    'expectancy': pnl.mean(),
                }
                
                trade_analysis[name] = analysis
            else:
                trade_analysis[name] = {
                    'total_trades': 0,
                    'winning_trades': 0,
                    'losing_trades': 0,
                    'win_rate': 0,
                    'avg_win': 0,
                    'avg_loss': 0,
                    'largest_win': 0,
                    'largest_loss': 0,
                    'avg_duration': 0,
                    'max_duration': 0,
                    'min_duration': 0,
                    'profit_factor': 0,
                    'expectancy': 0,
                }
        
        return trade_analysis
    
    def rolling_performance_analysis(self, window: int = 252) -> Dict[str, pd.DataFrame]:
        """
        Analyze rolling performance metrics.
        
        Args:
            window: Rolling window size in days
            
        Returns:
            Dictionary of strategy name -> rolling metrics
        """
        rolling_analysis = {}
        
        for name, results in self.results.items():
            rolling_metrics = results.get_rolling_metrics(window)
            rolling_analysis[name] = rolling_metrics
        
        return rolling_analysis
    
    def generate_performance_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive performance report.
        
        Returns:
            Dictionary with complete performance analysis
        """
        if not self.results:
            logger.warning("No results available for report generation")
            return {}
        
        report = {
            'strategy_comparison': self.compare_strategies(),
            'risk_return_analysis': self.risk_return_analysis(),
            'correlation_analysis': self.correlation_analysis(),
            'drawdown_analysis': self.drawdown_analysis(),
            'monthly_analysis': self.monthly_performance_analysis(),
            'trade_analysis': self.trade_analysis(),
            'rolling_analysis': self.rolling_performance_analysis(),
        }
        
        # Summary statistics
        comparison_df = report['strategy_comparison']
        if not comparison_df.empty:
            report['summary'] = {
                'best_sharpe': comparison_df['sharpe_ratio'].idxmax(),
                'best_return': comparison_df['total_return'].idxmax(),
                'lowest_drawdown': comparison_df['max_drawdown'].idxmin(),
                'highest_win_rate': comparison_df['win_rate'].idxmax(),
                'most_trades': comparison_df['num_trades'].idxmax(),
            }
        
        logger.info("Performance report generated successfully")
        return report
    
    def export_results(self, filename: str = 'backtest_results.xlsx') -> None:
        """
        Export analysis results to Excel file.
        
        Args:
            filename: Output filename
        """
        try:
            with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                # Strategy comparison
                comparison_df = self.compare_strategies()
                if not comparison_df.empty:
                    comparison_df.to_excel(writer, sheet_name='Strategy_Comparison')
                
                # Risk-return analysis
                risk_return_df = self.risk_return_analysis()
                if not risk_return_df.empty:
                    risk_return_df.to_excel(writer, sheet_name='Risk_Return')
                
                # Correlation matrix
                corr_df = self.correlation_analysis()
                if not corr_df.empty:
                    corr_df.to_excel(writer, sheet_name='Correlations')
                
                # Trade analysis
                trade_data = self.trade_analysis()
                if trade_data:
                    trade_df = pd.DataFrame(trade_data).T
                    trade_df.to_excel(writer, sheet_name='Trade_Analysis')
                
                # Monthly analysis
                monthly_data = self.monthly_performance_analysis()
                for strategy_name, monthly_df in monthly_data.items():
                    sheet_name = f'Monthly_{strategy_name}'[:31]  # Excel sheet name limit
                    monthly_df.to_excel(writer, sheet_name=sheet_name)
            
            logger.info(f"Results exported to {filename}")
            
        except Exception as e:
            logger.error(f"Error exporting results: {str(e)}")
            raise
