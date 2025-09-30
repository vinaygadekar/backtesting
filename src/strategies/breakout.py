"""
Breakout trading strategy implementation.
"""

import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy
from ..data.data_preprocessor import DataPreprocessor
import logging

logger = logging.getLogger(__name__)


class BreakoutStrategy(BaseStrategy):
    """
    Breakout strategy that buys on price breakouts above resistance
    and sells on breakdowns below support levels.
    
    Strategy Logic:
    - Buy when price breaks above recent high with volume confirmation
    - Sell when price breaks below recent low with volume confirmation
    - Uses multiple timeframes and confirmation signals
    """
    
    def __init__(self, lookback_period: int = 20, breakout_threshold: float = 0.02, **kwargs):
        """
        Initialize breakout strategy.
        
        Args:
            lookback_period: Period for calculating support/resistance levels
            breakout_threshold: Minimum percentage breakout required
            **kwargs: Additional parameters
        """
        parameters = {
            'lookback_period': lookback_period,
            'breakout_threshold': breakout_threshold,
            **kwargs
        }
        super().__init__('Breakout', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding breakout indicators.
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Data with added breakout indicators
        """
        df = data.copy()
        lookback = self.get_parameter('lookback_period', 20)
        
        # Support and resistance levels
        df['resistance'] = df['high'].rolling(window=lookback).max()
        df['support'] = df['low'].rolling(window=lookback).min()
        
        # Price position within range
        df['range_size'] = df['resistance'] - df['support']
        df['price_position'] = (df['close'] - df['support']) / df['range_size']
        
        # Breakout conditions
        df['above_resistance'] = df['close'] > df['resistance'].shift(1)
        df['below_support'] = df['close'] < df['support'].shift(1)
        
        # Breakout strength
        df['breakout_strength_up'] = (df['close'] - df['resistance'].shift(1)) / df['resistance'].shift(1)
        df['breakout_strength_down'] = (df['support'].shift(1) - df['close']) / df['support'].shift(1)
        
        # Volume analysis
        df['volume_sma'] = df['volume'].rolling(window=lookback).mean()
        df['volume_ratio'] = df['volume'] / df['volume_sma']
        df['volume_breakout'] = df['volume'] > df['volume_sma'] * 1.5
        
        # Volatility indicators
        df['atr'] = self._calculate_atr(df, lookback)
        df['volatility_ratio'] = df['atr'] / df['close']
        
        # Consolidation detection
        df['consolidation'] = self._detect_consolidation(df, lookback)
        
        # Multiple timeframe analysis
        short_period = max(5, lookback // 4)
        long_period = lookback * 2
        
        df['resistance_short'] = df['high'].rolling(window=short_period).max()
        df['support_short'] = df['low'].rolling(window=short_period).min()
        df['resistance_long'] = df['high'].rolling(window=long_period).max()
        df['support_long'] = df['low'].rolling(window=long_period).min()
        
        # Trend context
        df['sma_trend'] = df['close'].rolling(window=lookback).mean()
        df['trend_direction'] = np.where(df['close'] > df['sma_trend'], 1, -1)
        
        return df
    
    def _calculate_atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        """
        Calculate Average True Range (ATR).
        
        Args:
            data: DataFrame with OHLC data
            period: ATR calculation period
            
        Returns:
            ATR series
        """
        high_low = data['high'] - data['low']
        high_close = np.abs(data['high'] - data['close'].shift())
        low_close = np.abs(data['low'] - data['close'].shift())
        
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        atr = true_range.rolling(window=period).mean()
        
        return atr
    
    def _detect_consolidation(self, data: pd.DataFrame, period: int) -> pd.Series:
        """
        Detect consolidation periods (low volatility).
        
        Args:
            data: DataFrame with price data
            period: Period for consolidation detection
            
        Returns:
            Boolean series indicating consolidation periods
        """
        # Calculate rolling volatility
        returns = data['close'].pct_change()
        volatility = returns.rolling(window=period).std()
        
        # Consolidation when volatility is below 75th percentile
        volatility_threshold = volatility.quantile(0.25)
        consolidation = volatility < volatility_threshold
        
        return consolidation
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals based on breakout logic.
        
        Args:
            data: Prepared data with breakout indicators
            
        Returns:
            Series with trading signals (1=buy, -1=sell, 0=hold)
        """
        signals = pd.Series(0, index=data.index)
        
        breakout_threshold = self.get_parameter('breakout_threshold', 0.02)
        
        # Primary breakout conditions
        upward_breakout = (
            data['above_resistance'] & 
            (data['breakout_strength_up'] > breakout_threshold)
        )
        
        downward_breakout = (
            data['below_support'] & 
            (data['breakout_strength_down'] > breakout_threshold)
        )
        
        # Volume confirmation
        use_volume_confirmation = self.get_parameter('volume_confirmation', True)
        if use_volume_confirmation:
            upward_breakout = upward_breakout & data['volume_breakout']
            downward_breakout = downward_breakout & data['volume_breakout']
        
        # Consolidation filter (only trade breakouts from consolidation)
        use_consolidation_filter = self.get_parameter('consolidation_filter', True)
        if use_consolidation_filter:
            # Require recent consolidation before breakout
            recent_consolidation = data['consolidation'].rolling(window=5).any()
            upward_breakout = upward_breakout & recent_consolidation
            downward_breakout = downward_breakout & recent_consolidation
        
        # Trend filter (trade with the trend)
        use_trend_filter = self.get_parameter('trend_filter', False)
        if use_trend_filter:
            upward_breakout = upward_breakout & (data['trend_direction'] == 1)
            downward_breakout = downward_breakout & (data['trend_direction'] == -1)
        
        # Multiple timeframe confirmation
        use_mtf_confirmation = self.get_parameter('mtf_confirmation', False)
        if use_mtf_confirmation:
            # Confirm with shorter and longer timeframes
            mtf_up = (
                (data['close'] > data['resistance_short'].shift(1)) &
                (data['close'] < data['resistance_long'])  # Not at major resistance
            )
            mtf_down = (
                (data['close'] < data['support_short'].shift(1)) &
                (data['close'] > data['support_long'])  # Not at major support
            )
            upward_breakout = upward_breakout & mtf_up
            downward_breakout = downward_breakout & mtf_down
        
        # Volatility filter (avoid breakouts in extremely volatile conditions)
        use_volatility_filter = self.get_parameter('volatility_filter', True)
        if use_volatility_filter and 'volatility_ratio' in data.columns:
            normal_volatility = data['volatility_ratio'] < data['volatility_ratio'].quantile(0.9)
            upward_breakout = upward_breakout & normal_volatility
            downward_breakout = downward_breakout & normal_volatility
        
        # Apply signals
        signals[upward_breakout] = 1
        signals[downward_breakout] = -1
        
        # Optional: Add signal filtering to reduce false breakouts
        use_signal_filtering = self.get_parameter('signal_filtering', True)
        if use_signal_filtering:
            signals = self._filter_false_breakouts(signals, data)
        
        logger.info(f"Generated {(signals == 1).sum()} buy signals and {(signals == -1).sum()} sell signals")
        
        return signals
    
    def _filter_false_breakouts(self, signals: pd.Series, data: pd.DataFrame) -> pd.Series:
        """
        Filter out potential false breakouts.
        
        Args:
            signals: Raw signals
            data: Data with breakout indicators
            
        Returns:
            Filtered signals
        """
        filtered_signals = signals.copy()
        min_follow_through = self.get_parameter('min_follow_through', 3)
        
        for i in range(len(signals)):
            if signals.iloc[i] != 0:
                # Check for follow-through in subsequent periods
                end_idx = min(i + min_follow_through, len(signals) - 1)
                
                if signals.iloc[i] == 1:  # Buy signal
                    # Require price to stay above breakout level
                    resistance_level = data['resistance'].iloc[i-1] if i > 0 else data['resistance'].iloc[i]
                    follow_through = data['close'].iloc[i:end_idx+1] > resistance_level * 0.99
                    
                    if not follow_through.all():
                        filtered_signals.iloc[i] = 0
                
                elif signals.iloc[i] == -1:  # Sell signal
                    # Require price to stay below breakdown level
                    support_level = data['support'].iloc[i-1] if i > 0 else data['support'].iloc[i]
                    follow_through = data['close'].iloc[i:end_idx+1] < support_level * 1.01
                    
                    if not follow_through.all():
                        filtered_signals.iloc[i] = 0
        
        return filtered_signals
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate breakout strategy-specific metrics.
        
        Args:
            data: Data with signals and breakout indicators
            
        Returns:
            Dictionary of strategy metrics
        """
        if 'signal' not in data.columns:
            return {}
        
        metrics = {}
        
        # Breakout statistics
        if 'breakout_strength_up' in data.columns:
            buy_signals = data[data['signal'] == 1]
            if len(buy_signals) > 0:
                metrics['avg_breakout_strength_up'] = buy_signals['breakout_strength_up'].mean()
                metrics['max_breakout_strength_up'] = buy_signals['breakout_strength_up'].max()
        
        if 'breakout_strength_down' in data.columns:
            sell_signals = data[data['signal'] == -1]
            if len(sell_signals) > 0:
                metrics['avg_breakout_strength_down'] = sell_signals['breakout_strength_down'].mean()
                metrics['max_breakout_strength_down'] = sell_signals['breakout_strength_down'].max()
        
        # Volume analysis
        if 'volume_ratio' in data.columns:
            signal_data = data[data['signal'] != 0]
            if len(signal_data) > 0:
                metrics['avg_signal_volume_ratio'] = signal_data['volume_ratio'].mean()
        
        # Consolidation analysis
        if 'consolidation' in data.columns:
            consolidation_pct = data['consolidation'].mean()
            metrics['consolidation_percentage'] = consolidation_pct
            
            # Signals from consolidation
            signals_from_consolidation = data[
                (data['signal'] != 0) & 
                data['consolidation'].rolling(window=5).any()
            ]
            if len(data[data['signal'] != 0]) > 0:
                metrics['signals_from_consolidation_pct'] = (
                    len(signals_from_consolidation) / len(data[data['signal'] != 0])
                )
        
        # Range analysis
        if 'range_size' in data.columns and 'close' in data.columns:
            avg_range_pct = (data['range_size'] / data['close']).mean()
            metrics['avg_range_percentage'] = avg_range_pct
        
        return metrics
