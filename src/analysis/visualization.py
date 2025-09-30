"""
Visualization module for creating charts and plots of backtest results.
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Any, Optional
from ..backtests.backtest_results import BacktestResults
import logging

logger = logging.getLogger(__name__)


class Visualizer:
    """
    Visualization class for creating interactive charts and plots.
    """
    
    def __init__(self, theme: str = 'plotly_white'):
        """
        Initialize visualizer.
        
        Args:
            theme: Plotly theme to use
        """
        self.theme = theme
        self.colors = px.colors.qualitative.Set1
    
    def plot_equity_curve(self, results: BacktestResults, title: str = None) -> go.Figure:
        """
        Plot equity curve for a strategy.
        
        Args:
            results: BacktestResults object
            title: Chart title
            
        Returns:
            Plotly figure
        """
        portfolio_value = results.portfolio.value()
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=portfolio_value.index,
            y=portfolio_value.values,
            mode='lines',
            name='Portfolio Value',
            line=dict(color='blue', width=2)
        ))
        
        # Add buy/sell signals if available
        if 'signal' in results.data.columns:
            buy_signals = results.data[results.data['signal'] == 1]
            sell_signals = results.data[results.data['signal'] == -1]
            
            if len(buy_signals) > 0:
                fig.add_trace(go.Scatter(
                    x=buy_signals.index,
                    y=buy_signals['close'],
                    mode='markers',
                    name='Buy Signals',
                    marker=dict(color='green', size=8, symbol='triangle-up')
                ))
            
            if len(sell_signals) > 0:
                fig.add_trace(go.Scatter(
                    x=sell_signals.index,
                    y=sell_signals['close'],
                    mode='markers',
                    name='Sell Signals',
                    marker=dict(color='red', size=8, symbol='triangle-down')
                ))
        
        fig.update_layout(
            title=title or f'Equity Curve - {results.strategy.name}',
            xaxis_title='Date',
            yaxis_title='Portfolio Value',
            template=self.theme,
            hovermode='x unified'
        )
        
        return fig
    
    def plot_drawdown(self, results: BacktestResults, title: str = None) -> go.Figure:
        """
        Plot drawdown chart.
        
        Args:
            results: BacktestResults object
            title: Chart title
            
        Returns:
            Plotly figure
        """
        drawdown = results.portfolio.drawdown()
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=drawdown.index,
            y=drawdown.values * 100,  # Convert to percentage
            mode='lines',
            name='Drawdown',
            fill='tonexty',
            line=dict(color='red', width=1),
            fillcolor='rgba(255, 0, 0, 0.3)'
        ))
        
        # Add zero line
        fig.add_hline(y=0, line_dash="dash", line_color="black", opacity=0.5)
        
        fig.update_layout(
            title=title or f'Drawdown - {results.strategy.name}',
            xaxis_title='Date',
            yaxis_title='Drawdown (%)',
            template=self.theme,
            hovermode='x unified'
        )
        
        return fig
    
    def plot_returns_distribution(self, results: BacktestResults, title: str = None) -> go.Figure:
        """
        Plot returns distribution histogram.
        
        Args:
            results: BacktestResults object
            title: Chart title
            
        Returns:
            Plotly figure
        """
        returns = results.portfolio.returns() * 100  # Convert to percentage
        
        fig = go.Figure()
        
        fig.add_trace(go.Histogram(
            x=returns,
            nbinsx=50,
            name='Returns',
            opacity=0.7,
            marker_color='blue'
        ))
        
        # Add normal distribution overlay
        mean_return = returns.mean()
        std_return = returns.std()
        x_range = np.linspace(returns.min(), returns.max(), 100)
        normal_dist = (1 / (std_return * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((x_range - mean_return) / std_return) ** 2)
        
        # Scale normal distribution to match histogram
        hist_max = len(returns) * (returns.max() - returns.min()) / 50
        normal_dist = normal_dist * hist_max / normal_dist.max()
        
        fig.add_trace(go.Scatter(
            x=x_range,
            y=normal_dist,
            mode='lines',
            name='Normal Distribution',
            line=dict(color='red', width=2, dash='dash')
        ))
        
        fig.update_layout(
            title=title or f'Returns Distribution - {results.strategy.name}',
            xaxis_title='Daily Returns (%)',
            yaxis_title='Frequency',
            template=self.theme,
            showlegend=True
        )
        
        return fig
    
    def plot_rolling_metrics(self, results: BacktestResults, window: int = 252, title: str = None) -> go.Figure:
        """
        Plot rolling performance metrics.
        
        Args:
            results: BacktestResults object
            window: Rolling window size
            title: Chart title
            
        Returns:
            Plotly figure
        """
        rolling_metrics = results.get_rolling_metrics(window)
        
        fig = make_subplots(
            rows=3, cols=1,
            subplot_titles=['Rolling Returns', 'Rolling Volatility', 'Rolling Sharpe Ratio'],
            vertical_spacing=0.08
        )
        
        # Rolling returns
        fig.add_trace(
            go.Scatter(
                x=rolling_metrics.index,
                y=rolling_metrics['rolling_return'] * 100,
                mode='lines',
                name='Rolling Return',
                line=dict(color='blue')
            ),
            row=1, col=1
        )
        
        # Rolling volatility
        fig.add_trace(
            go.Scatter(
                x=rolling_metrics.index,
                y=rolling_metrics['rolling_volatility'] * 100,
                mode='lines',
                name='Rolling Volatility',
                line=dict(color='orange')
            ),
            row=2, col=1
        )
        
        # Rolling Sharpe ratio
        fig.add_trace(
            go.Scatter(
                x=rolling_metrics.index,
                y=rolling_metrics['rolling_sharpe'],
                mode='lines',
                name='Rolling Sharpe',
                line=dict(color='green')
            ),
            row=3, col=1
        )
        
        fig.update_layout(
            title=title or f'Rolling Metrics ({window}d) - {results.strategy.name}',
            template=self.theme,
            height=800,
            showlegend=False
        )
        
        fig.update_yaxes(title_text="Return (%)", row=1, col=1)
        fig.update_yaxes(title_text="Volatility (%)", row=2, col=1)
        fig.update_yaxes(title_text="Sharpe Ratio", row=3, col=1)
        fig.update_xaxes(title_text="Date", row=3, col=1)
        
        return fig
    
    def plot_strategy_comparison(self, results_dict: Dict[str, BacktestResults], 
                               metric: str = 'total_return', title: str = None) -> go.Figure:
        """
        Plot strategy comparison bar chart.
        
        Args:
            results_dict: Dictionary of strategy name -> BacktestResults
            metric: Metric to compare
            title: Chart title
            
        Returns:
            Plotly figure
        """
        strategies = []
        values = []
        
        for name, results in results_dict.items():
            metrics = results.get_comprehensive_metrics()
            strategies.append(name)
            values.append(metrics.get(metric, 0))
        
        # Convert to percentage if needed
        if metric in ['total_return', 'annualized_return', 'volatility', 'max_drawdown']:
            values = [v * 100 for v in values]
            y_title = f"{metric.replace('_', ' ').title()} (%)"
        else:
            y_title = metric.replace('_', ' ').title()
        
        fig = go.Figure(data=[
            go.Bar(
                x=strategies,
                y=values,
                marker_color=self.colors[:len(strategies)]
            )
        ])
        
        fig.update_layout(
            title=title or f'Strategy Comparison - {y_title}',
            xaxis_title='Strategy',
            yaxis_title=y_title,
            template=self.theme
        )
        
        return fig
    
    def plot_correlation_heatmap(self, results_dict: Dict[str, BacktestResults], 
                               title: str = None) -> go.Figure:
        """
        Plot correlation heatmap of strategy returns.
        
        Args:
            results_dict: Dictionary of strategy name -> BacktestResults
            title: Chart title
            
        Returns:
            Plotly figure
        """
        returns_data = {}
        
        for name, results in results_dict.items():
            returns = results.portfolio.returns()
            returns_data[name] = returns
        
        returns_df = pd.DataFrame(returns_data)
        correlation_matrix = returns_df.corr()
        
        fig = go.Figure(data=go.Heatmap(
            z=correlation_matrix.values,
            x=correlation_matrix.columns,
            y=correlation_matrix.index,
            colorscale='RdBu',
            zmid=0,
            text=correlation_matrix.round(3).values,
            texttemplate="%{text}",
            textfont={"size": 10},
            hoverongaps=False
        ))
        
        fig.update_layout(
            title=title or 'Strategy Returns Correlation Matrix',
            template=self.theme,
            width=600,
            height=600
        )
        
        return fig
    
    def plot_monthly_returns_heatmap(self, results: BacktestResults, title: str = None) -> go.Figure:
        """
        Plot monthly returns heatmap.
        
        Args:
            results: BacktestResults object
            title: Chart title
            
        Returns:
            Plotly figure
        """
        monthly_returns = results.get_monthly_returns()
        
        if len(monthly_returns) == 0:
            logger.warning("No monthly returns data available")
            return go.Figure()
        
        # Create pivot table for heatmap
        monthly_data = pd.DataFrame({
            'returns': monthly_returns * 100,  # Convert to percentage
            'year': monthly_returns.index.year,
            'month': monthly_returns.index.month
        })
        
        pivot_table = monthly_data.pivot(index='year', columns='month', values='returns')
        
        # Month names for x-axis
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        
        fig = go.Figure(data=go.Heatmap(
            z=pivot_table.values,
            x=[month_names[i-1] for i in pivot_table.columns],
            y=pivot_table.index,
            colorscale='RdYlGn',
            zmid=0,
            text=pivot_table.round(1).values,
            texttemplate="%{text}%",
            textfont={"size": 10},
            hoverongaps=False
        ))
        
        fig.update_layout(
            title=title or f'Monthly Returns Heatmap - {results.strategy.name}',
            xaxis_title='Month',
            yaxis_title='Year',
            template=self.theme
        )
        
        return fig
    
    def create_dashboard(self, results: BacktestResults) -> go.Figure:
        """
        Create comprehensive dashboard for a strategy.
        
        Args:
            results: BacktestResults object
            
        Returns:
            Plotly figure with subplots
        """
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=[
                'Equity Curve',
                'Drawdown',
                'Returns Distribution',
                'Rolling Sharpe Ratio'
            ],
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # Equity curve
        portfolio_value = results.portfolio.value()
        fig.add_trace(
            go.Scatter(x=portfolio_value.index, y=portfolio_value.values,
                      mode='lines', name='Portfolio Value', line=dict(color='blue')),
            row=1, col=1
        )
        
        # Drawdown
        drawdown = results.portfolio.drawdown()
        fig.add_trace(
            go.Scatter(x=drawdown.index, y=drawdown.values * 100,
                      mode='lines', name='Drawdown', fill='tonexty',
                      line=dict(color='red'), fillcolor='rgba(255, 0, 0, 0.3)'),
            row=1, col=2
        )
        
        # Returns distribution
        returns = results.portfolio.returns() * 100
        fig.add_trace(
            go.Histogram(x=returns, nbinsx=30, name='Returns', opacity=0.7),
            row=2, col=1
        )
        
        # Rolling Sharpe ratio
        rolling_metrics = results.get_rolling_metrics(252)
        fig.add_trace(
            go.Scatter(x=rolling_metrics.index, y=rolling_metrics['rolling_sharpe'],
                      mode='lines', name='Rolling Sharpe', line=dict(color='green')),
            row=2, col=2
        )
        
        fig.update_layout(
            title=f'Strategy Dashboard - {results.strategy.name}',
            template=self.theme,
            height=800,
            showlegend=False
        )
        
        return fig
    
    def save_figure(self, fig: go.Figure, filename: str, format: str = 'html') -> None:
        """
        Save figure to file.
        
        Args:
            fig: Plotly figure
            filename: Output filename
            format: Output format ('html', 'png', 'pdf', 'svg')
        """
        try:
            if format == 'html':
                fig.write_html(filename)
            elif format == 'png':
                fig.write_image(filename, format='png')
            elif format == 'pdf':
                fig.write_image(filename, format='pdf')
            elif format == 'svg':
                fig.write_image(filename, format='svg')
            else:
                raise ValueError(f"Unsupported format: {format}")
            
            logger.info(f"Figure saved to {filename}")
            
        except Exception as e:
            logger.error(f"Error saving figure: {str(e)}")
            raise
