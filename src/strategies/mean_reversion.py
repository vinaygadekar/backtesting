"""
Mean reversion trading strategy implementation.
"""

import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy
from ..data.data_preprocessor import DataPreprocessor
import logging

logger = logging.getLogger(__name__)


class MeanReversionStrategy(BaseStrategy):
    """
    Mean reversion strategy that buys when price is below moving average
    by a threshold and sells when above.
    
    Strategy Logic:
    - Buy when price is below SMA by threshold * standard deviation
    - Sell when price is above SMA by threshold * standard deviation
    - Hold otherwise
    """
    
    def __init__(self, window: int = 20, threshold: float = 2.0, **kwargs):
        """
        Initialize mean reversion strategy.
        
        Args:
            window: Moving average window
            threshold: Number of standard deviations for signal generation
            **kwargs: Additional parameters
        """
        parameters = {
            'window': window,
            'threshold': threshold,
            **kwargs
        }
        super().__init__('MeanReversion', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding required indicators.
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Data with added indicators
        """
        df = data.copy()
        window = self.get_parameter('window', 20)
        
        # Add simple moving average
        df['sma'] = df['close'].rolling(window=window).mean()
        
        # Add rolling standard deviation
        df['std'] = df['close'].rolling(window=window).std()
        
        # Add Bollinger Bands
        threshold = self.get_parameter('threshold', 2.0)
        df['upper_band'] = df['sma'] + (df['std'] * threshold)
        df['lower_band'] = df['sma'] - (df['std'] * threshold)
        
        # Add price position relative to bands
        df['price_position'] = (df['close'] - df['sma']) / df['std']
        
        # Add additional technical indicators
        df = DataPreprocessor.add_technical_indicators(df)
        
        return df
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals based on mean reversion logic.
        
        Args:
            data: Prepared data with indicators
            
        Returns:
            Series with trading signals (1=buy, -1=sell, 0=hold)
        """
        signals = pd.Series(0, index=data.index)
        
        threshold = self.get_parameter('threshold', 2.0)
        
        # Buy when price is below lower band (oversold)
        buy_condition = data['close'] < data['lower_band']
        
        # Sell when price is above upper band (overbought)
        sell_condition = data['close'] > data['upper_band']
        
        # Additional filters (optional)
        volume_filter = self.get_parameter('volume_filter', False)
        if volume_filter:
            # Only trade when volume is above average
            volume_condition = data['volume'] > data['volume'].rolling(20).mean()
            buy_condition = buy_condition & volume_condition
            sell_condition = sell_condition & volume_condition
        
        rsi_filter = self.get_parameter('rsi_filter', False)
        if rsi_filter and 'rsi' in data.columns:
            # Additional RSI confirmation
            rsi_oversold = data['rsi'] < 30
            rsi_overbought = data['rsi'] > 70
            buy_condition = buy_condition & rsi_oversold
            sell_condition = sell_condition & rsi_overbought
        
        # Apply signals
        signals[buy_condition] = 1
        signals[sell_condition] = -1
        
        # Optional: Add signal smoothing to reduce noise
        smooth_signals = self.get_parameter('smooth_signals', False)
        if smooth_signals:
            signals = self._smooth_signals(signals)
        
        logger.info(f"Generated {(signals == 1).sum()} buy signals and {(signals == -1).sum()} sell signals")
        
        return signals
    
    def _smooth_signals(self, signals: pd.Series, min_hold_period: int = 5) -> pd.Series:
        """
        Smooth signals to reduce noise and avoid frequent trading.
        
        Args:
            signals: Raw signals
            min_hold_period: Minimum periods to hold a position
            
        Returns:
            Smoothed signals
        """
        smoothed = signals.copy()
        current_position = 0
        hold_counter = 0
        
        for i in range(len(signals)):
            if hold_counter > 0:
                # Continue holding current position
                smoothed.iloc[i] = 0  # No new signal while holding
                hold_counter -= 1
            elif signals.iloc[i] != 0:
                # New signal
                smoothed.iloc[i] = signals.iloc[i]
                current_position = signals.iloc[i]
                hold_counter = min_hold_period - 1
            else:
                smoothed.iloc[i] = 0
        
        return smoothed
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate strategy-specific metrics.
        
        Args:
            data: Data with signals
            
        Returns:
            Dictionary of strategy metrics
        """
        if 'signal' not in data.columns:
            return {}
        
        metrics = {}
        
        # Signal frequency
        total_signals = (data['signal'] != 0).sum()
        metrics['signal_frequency'] = total_signals / len(data)
        
        # Average time between signals
        signal_dates = data[data['signal'] != 0].index
        if len(signal_dates) > 1:
            avg_time_between = (signal_dates[-1] - signal_dates[0]) / (len(signal_dates) - 1)
            metrics['avg_days_between_signals'] = avg_time_between.days
        
        # Band statistics
        if 'price_position' in data.columns:
            metrics['avg_price_position'] = data['price_position'].mean()
            metrics['price_position_std'] = data['price_position'].std()
            metrics['max_deviation'] = data['price_position'].abs().max()
        
        return metrics
