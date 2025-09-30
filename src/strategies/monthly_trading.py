"""
Monthly trading strategy implementation.
"""

import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy
import logging

logger = logging.getLogger(__name__)


class MonthlyTradingStrategy(BaseStrategy):
    """
    Simple monthly trading strategy that:
    - Buys 10 shares on the first trading day of each month
    - Sells all shares on the last trading day of each month
    
    This strategy is designed to match TradingView backtesting for validation.
    """
    
    def __init__(self, shares_per_trade: int = 10, **kwargs):
        """
        Initialize monthly trading strategy.
        
        Args:
            shares_per_trade: Number of shares to buy each month
            **kwargs: Additional parameters
        """
        parameters = {
            'shares_per_trade': shares_per_trade,
            **kwargs
        }
        super().__init__('MonthlyTrading', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding monthly trading indicators.
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Data with added monthly trading indicators
        """
        df = data.copy()
        
        # Add month and year columns
        df['year'] = df.index.year
        df['month'] = df.index.month
        df['day'] = df.index.day
        
        # Find first and last trading day of each month
        df['is_first_trading_day'] = False
        df['is_last_trading_day'] = False
        
        # Group by year-month to find first and last trading days
        for (year, month), group in df.groupby(['year', 'month']):
            first_idx = group.index[0]  # First trading day of the month
            last_idx = group.index[-1]  # Last trading day of the month
            
            df.loc[first_idx, 'is_first_trading_day'] = True
            df.loc[last_idx, 'is_last_trading_day'] = True
        
        logger.info(f"Identified {df['is_first_trading_day'].sum()} first trading days and {df['is_last_trading_day'].sum()} last trading days")
        
        return df
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals based on monthly trading logic.
        
        Args:
            data: Prepared data with monthly indicators
            
        Returns:
            Series with trading signals (1=buy, -1=sell, 0=hold)
        """
        signals = pd.Series(0, index=data.index)
        
        # Buy signal on first trading day of month
        buy_condition = data['is_first_trading_day']
        signals[buy_condition] = 1
        
        # Sell signal on last trading day of month
        sell_condition = data['is_last_trading_day']
        signals[sell_condition] = -1
        
        # Handle case where first and last day are the same (single trading day in month)
        # In this case, we don't trade
        same_day_condition = data['is_first_trading_day'] & data['is_last_trading_day']
        signals[same_day_condition] = 0
        
        buy_signals = (signals == 1).sum()
        sell_signals = (signals == -1).sum()
        
        logger.info(f"Generated {buy_signals} buy signals and {sell_signals} sell signals")
        
        return signals
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate monthly trading strategy-specific metrics.
        
        Args:
            data: Data with signals
            
        Returns:
            Dictionary of strategy metrics
        """
        if 'signal' not in data.columns:
            return {}
        
        metrics = {}
        
        # Count monthly trades
        buy_signals = data[data['signal'] == 1]
        sell_signals = data[data['signal'] == -1]
        
        metrics['months_traded'] = len(buy_signals)
        metrics['buy_signals'] = len(buy_signals)
        metrics['sell_signals'] = len(sell_signals)
        
        # Calculate average monthly holding period
        if len(buy_signals) > 0 and len(sell_signals) > 0:
            # For each buy signal, find the corresponding sell signal
            holding_periods = []
            
            for buy_date in buy_signals.index:
                # Find the next sell signal after this buy signal
                future_sells = sell_signals[sell_signals.index > buy_date]
                if len(future_sells) > 0:
                    sell_date = future_sells.index[0]
                    holding_period = (sell_date - buy_date).days
                    holding_periods.append(holding_period)
            
            if holding_periods:
                metrics['avg_holding_period_days'] = np.mean(holding_periods)
                metrics['min_holding_period_days'] = np.min(holding_periods)
                metrics['max_holding_period_days'] = np.max(holding_periods)
        
        # Monthly statistics
        if 'is_first_trading_day' in data.columns:
            unique_months = data.groupby(['year', 'month']).size()
            metrics['total_months_in_data'] = len(unique_months)
            metrics['trading_frequency'] = len(buy_signals) / len(unique_months) if len(unique_months) > 0 else 0
        
        return metrics
