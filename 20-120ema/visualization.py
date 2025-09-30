"""
Visualization module for the 20-120 EMA strategy.
Creates comprehensive charts showing strategy performance, signals, and analysis.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import seaborn as sns
from typing import Dict, Any, Optional
import sys
import os

# Set style
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class EMA20120Visualizer:
    """
    Visualization class for 20-120 EMA strategy results.
    """
    
    def __init__(self, results: Dict[str, Any]):
        """
        Initialize visualizer with backtest results.
        
        Args:
            results: Dictionary containing backtest results
        """
        self.results = results
        # Handle both old and new data structure
        self.data = results.get('combined_data', results.get('data'))
        self.signal_data = results.get('signal_data')
        self.trading_data = results.get('trading_data')
        self.trading_results = results['trading_results']
        self.performance_metrics = results['performance_metrics']
        
    def create_comprehensive_chart(self, figsize: tuple = (20, 16), save_path: str = None):
        """
        Create a comprehensive chart with multiple subplots showing all aspects of the strategy.
        
        Args:
            figsize: Figure size (width, height)
            save_path: Path to save the chart (optional)
        """
        fig, axes = plt.subplots(5, 1, figsize=figsize, sharex=True)
        fig.suptitle('20-120 EMA Trading Strategy Analysis', fontsize=16, fontweight='bold')
        
        # Subplot 1: Price, EMAs, and Signals
        self._plot_price_and_signals(axes[0])
        
        # Subplot 2: Position Size Over Time
        self._plot_position_size(axes[1])
        
        # Subplot 3: Portfolio Value vs Benchmark
        self._plot_portfolio_performance(axes[2])
        
        # Subplot 4: EMA Slopes
        self._plot_ema_slopes(axes[3])
        
        # Subplot 5: Drawdown
        self._plot_drawdown(axes[4])
        
        # Format x-axis
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=6))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Chart saved to {save_path}")
        
        plt.show()
    
    def _plot_price_and_signals(self, ax):
        """Plot price, EMAs, and trading signals"""
        # Plot price and EMAs
        ax.plot(self.data.index, self.data['close'], label='Close Price', color='black', linewidth=1)
        ax.plot(self.data.index, self.data['ema_20'], label='20 EMA', color='blue', linewidth=1.5)
        ax.plot(self.data.index, self.data['ema_120'], label='120 EMA', color='red', linewidth=1.5)
        ax.plot(self.data.index, self.data['ema_avg'], label='EMA Average', color='purple', 
                linewidth=1, linestyle='--', alpha=0.7)
        
        # Plot stop loss levels
        stop_loss_data = self.data['stop_loss'].dropna()
        if not stop_loss_data.empty:
            ax.plot(stop_loss_data.index, stop_loss_data.values, 
                   label='Stop Loss', color='orange', linewidth=1, linestyle=':', alpha=0.8)
        
        # Plot buy and sell signals
        buy_signals = self.data[self.data['signal'] == 1]
        sell_signals = self.data[self.data['signal'] == -1]
        
        if not buy_signals.empty:
            ax.scatter(buy_signals.index, buy_signals['close'], 
                      color='green', marker='^', s=100, label='Buy Signal', zorder=5)
        
        if not sell_signals.empty:
            ax.scatter(sell_signals.index, sell_signals['close'], 
                      color='red', marker='v', s=100, label='Sell Signal', zorder=5)
        
        ax.set_title('Price Action, EMAs, and Trading Signals')
        ax.set_ylabel('Price ($)')
        ax.legend(loc='upper left')
        ax.grid(True, alpha=0.3)
    
    def _plot_position_size(self, ax):
        """Plot position size over time"""
        ax.fill_between(self.data.index, 0, self.data['position_size'] * 100, 
                       alpha=0.6, color='lightblue', label='Position Size')
        ax.plot(self.data.index, self.data['position_size'] * 100, 
               color='blue', linewidth=1.5)
        
        ax.set_title('Position Size Over Time')
        ax.set_ylabel('Position Size (%)')
        ax.set_ylim(0, 105)
        ax.grid(True, alpha=0.3)
        
        # Add horizontal lines for reference
        ax.axhline(y=25, color='gray', linestyle='--', alpha=0.5, label='25% Level')
        ax.axhline(y=50, color='gray', linestyle='--', alpha=0.5, label='50% Level')
        ax.axhline(y=75, color='gray', linestyle='--', alpha=0.5, label='75% Level')
        ax.axhline(y=100, color='gray', linestyle='--', alpha=0.5, label='100% Level')
        ax.legend(loc='upper right')
    
    def _plot_portfolio_performance(self, ax):
        """Plot portfolio value vs benchmark"""
        portfolio_df = self.trading_results['results_df']
        
        # Normalize to starting value for comparison
        initial_value = portfolio_df['portfolio_value'].iloc[0]
        initial_price = self.data['close'].iloc[0]
        
        portfolio_normalized = (portfolio_df['portfolio_value'] / initial_value) * 100
        benchmark_normalized = (self.data['close'] / initial_price) * 100
        
        ax.plot(portfolio_df.index, portfolio_normalized, 
               label='Strategy Portfolio', color='green', linewidth=2)
        ax.plot(self.data.index, benchmark_normalized, 
               label='Buy & Hold Benchmark', color='gray', linewidth=1.5, alpha=0.7)
        
        ax.set_title('Portfolio Performance vs Benchmark (Normalized to 100)')
        ax.set_ylabel('Normalized Value')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # Add performance text
        strategy_return = self.performance_metrics['total_return']
        benchmark_return = self.performance_metrics['benchmark_return']
        excess_return = strategy_return - benchmark_return
        
        textstr = f'Strategy: {strategy_return:.1%}\nBenchmark: {benchmark_return:.1%}\nExcess: {excess_return:.1%}'
        props = dict(boxstyle='round', facecolor='wheat', alpha=0.8)
        ax.text(0.02, 0.98, textstr, transform=ax.transAxes, fontsize=10,
                verticalalignment='top', bbox=props)
    
    def _plot_ema_slopes(self, ax):
        """Plot EMA slopes"""
        ax.plot(self.data.index, self.data['ema_20_slope'], 
               label='20 EMA Slope', color='blue', linewidth=1.5)
        ax.plot(self.data.index, self.data['ema_120_slope'], 
               label='120 EMA Slope', color='red', linewidth=1.5)
        
        # Add zero line
        ax.axhline(y=0, color='black', linestyle='-', alpha=0.5, linewidth=0.8)
        
        # Highlight positive slope areas
        ax.fill_between(self.data.index, 0, self.data['ema_20_slope'], 
                       where=(self.data['ema_20_slope'] > 0), 
                       alpha=0.3, color='blue', interpolate=True)
        ax.fill_between(self.data.index, 0, self.data['ema_120_slope'], 
                       where=(self.data['ema_120_slope'] > 0), 
                       alpha=0.3, color='red', interpolate=True)
        
        ax.set_title('EMA Slopes (Trend Strength)')
        ax.set_ylabel('Slope (%/day)')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def _plot_drawdown(self, ax):
        """Plot portfolio drawdown"""
        portfolio_df = self.trading_results['results_df']
        
        # Calculate drawdown
        rolling_max = portfolio_df['portfolio_value'].expanding().max()
        drawdown = (portfolio_df['portfolio_value'] - rolling_max) / rolling_max * 100
        
        ax.fill_between(portfolio_df.index, 0, drawdown, 
                       alpha=0.6, color='red', label='Drawdown')
        ax.plot(portfolio_df.index, drawdown, color='darkred', linewidth=1)
        
        ax.set_title('Portfolio Drawdown')
        ax.set_ylabel('Drawdown (%)')
        ax.set_ylim(min(drawdown.min() * 1.1, -1), 1)
        ax.grid(True, alpha=0.3)
        
        # Add max drawdown text
        max_dd = self.performance_metrics['max_drawdown']
        textstr = f'Max Drawdown: {max_dd:.1%}'
        props = dict(boxstyle='round', facecolor='lightcoral', alpha=0.8)
        ax.text(0.02, 0.02, textstr, transform=ax.transAxes, fontsize=10,
                verticalalignment='bottom', bbox=props)
    
    def create_performance_summary_chart(self, figsize: tuple = (12, 8), save_path: str = None):
        """
        Create a performance summary chart with key metrics.
        
        Args:
            figsize: Figure size (width, height)
            save_path: Path to save the chart (optional)
        """
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle('20-120 EMA Strategy Performance Summary', fontsize=14, fontweight='bold')
        
        # 1. Monthly Returns Heatmap
        self._plot_monthly_returns_heatmap(ax1)
        
        # 2. Return Distribution
        self._plot_return_distribution(ax2)
        
        # 3. Rolling Sharpe Ratio
        self._plot_rolling_sharpe(ax3)
        
        # 4. Trade Analysis
        self._plot_trade_analysis(ax4)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Performance summary saved to {save_path}")
        
        plt.show()
    
    def _plot_monthly_returns_heatmap(self, ax):
        """Plot monthly returns heatmap"""
        portfolio_df = self.trading_results['results_df']
        monthly_returns = portfolio_df['portfolio_value'].resample('M').last().pct_change().dropna()
        
        # Create year-month matrix
        monthly_returns.index = pd.to_datetime(monthly_returns.index)
        monthly_data = monthly_returns.groupby([monthly_returns.index.year, monthly_returns.index.month]).first()
        
        # Reshape for heatmap
        years = sorted(monthly_data.index.get_level_values(0).unique())
        months = range(1, 13)
        
        heatmap_data = np.full((len(years), 12), np.nan)
        
        for i, year in enumerate(years):
            for j, month in enumerate(months):
                if (year, month) in monthly_data.index:
                    heatmap_data[i, j] = monthly_data.loc[(year, month)] * 100
        
        # Create heatmap
        im = ax.imshow(heatmap_data, cmap='RdYlGn', aspect='auto', vmin=-10, vmax=10)
        
        # Set labels
        ax.set_xticks(range(12))
        ax.set_xticklabels(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                           'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
        ax.set_yticks(range(len(years)))
        ax.set_yticklabels(years)
        ax.set_title('Monthly Returns Heatmap (%)')
        
        # Add colorbar
        plt.colorbar(im, ax=ax, shrink=0.8)
    
    def _plot_return_distribution(self, ax):
        """Plot return distribution"""
        portfolio_df = self.trading_results['results_df']
        daily_returns = portfolio_df['portfolio_value'].pct_change().dropna() * 100
        
        ax.hist(daily_returns, bins=50, alpha=0.7, color='skyblue', edgecolor='black')
        ax.axvline(daily_returns.mean(), color='red', linestyle='--', 
                  label=f'Mean: {daily_returns.mean():.2f}%')
        ax.axvline(daily_returns.median(), color='green', linestyle='--', 
                  label=f'Median: {daily_returns.median():.2f}%')
        
        ax.set_title('Daily Returns Distribution')
        ax.set_xlabel('Daily Return (%)')
        ax.set_ylabel('Frequency')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def _plot_rolling_sharpe(self, ax):
        """Plot rolling Sharpe ratio"""
        portfolio_df = self.trading_results['results_df']
        daily_returns = portfolio_df['portfolio_value'].pct_change().dropna()
        
        # Calculate rolling Sharpe ratio (252-day window)
        rolling_sharpe = daily_returns.rolling(window=252).apply(
            lambda x: (x.mean() * 252 - 0.02) / (x.std() * np.sqrt(252))
        )
        
        ax.plot(rolling_sharpe.index, rolling_sharpe.values, color='purple', linewidth=2)
        ax.axhline(y=1, color='gray', linestyle='--', alpha=0.7, label='Sharpe = 1.0')
        ax.axhline(y=0, color='black', linestyle='-', alpha=0.5)
        
        ax.set_title('Rolling Sharpe Ratio (252-day)')
        ax.set_ylabel('Sharpe Ratio')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def _plot_trade_analysis(self, ax):
        """Plot trade analysis"""
        trades = self.trading_results['trades']
        
        if not trades:
            ax.text(0.5, 0.5, 'No trades to analyze', ha='center', va='center', 
                   transform=ax.transAxes, fontsize=12)
            ax.set_title('Trade Analysis')
            return
        
        # Count trades by reason
        trade_reasons = {}
        for trade in trades:
            reason = trade['reason']
            if reason not in trade_reasons:
                trade_reasons[reason] = {'BUY': 0, 'SELL': 0}
            trade_reasons[reason][trade['action']] += 1
        
        # Create stacked bar chart
        reasons = list(trade_reasons.keys())
        buy_counts = [trade_reasons[reason]['BUY'] for reason in reasons]
        sell_counts = [trade_reasons[reason]['SELL'] for reason in reasons]
        
        x = np.arange(len(reasons))
        width = 0.35
        
        ax.bar(x - width/2, buy_counts, width, label='Buy', color='green', alpha=0.7)
        ax.bar(x + width/2, sell_counts, width, label='Sell', color='red', alpha=0.7)
        
        ax.set_title('Trades by Action Reason')
        ax.set_xlabel('Action Reason')
        ax.set_ylabel('Number of Trades')
        ax.set_xticks(x)
        ax.set_xticklabels(reasons, rotation=45, ha='right')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def save_all_charts(self, output_dir: str = None):
        """Save all charts to the specified directory"""
        if output_dir is None:
            output_dir = os.path.join(os.path.dirname(__file__), 'results', 'charts')
        
        os.makedirs(output_dir, exist_ok=True)
        
        # Create and save comprehensive chart
        self.create_comprehensive_chart(save_path=os.path.join(output_dir, 'comprehensive_analysis.png'))
        plt.close()
        
        # Create and save performance summary
        self.create_performance_summary_chart(save_path=os.path.join(output_dir, 'performance_summary.png'))
        plt.close()
        
        print(f"All charts saved to {output_dir}")
