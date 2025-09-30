"""
Momentum trading strategy implementation.
"""

import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy
from ..data.data_preprocessor import DataPreprocessor
import logging

logger = logging.getLogger(__name__)


class MomentumStrategy(BaseStrategy):
    """
    Momentum strategy that buys on upward price momentum and sells on downward momentum.
    
    Strategy Logic:
    - Buy when price momentum is positive and above threshold
    - Sell when price momentum is negative and below threshold
    - Uses multiple momentum indicators for confirmation
    """
    
    def __init__(self, lookback_period: int = 10, momentum_threshold: float = 0.02, **kwargs):
        """
        Initialize momentum strategy.
        
        Args:
            lookback_period: Period for momentum calculation
            momentum_threshold: Minimum momentum required for signal
            **kwargs: Additional parameters
        """
        parameters = {
            'lookback_period': lookback_period,
            'momentum_threshold': momentum_threshold,
            **kwargs
        }
        super().__init__('Momentum', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding momentum indicators.
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Data with added momentum indicators
        """
        df = data.copy()
        lookback = self.get_parameter('lookback_period', 10)
        
        # Price momentum (rate of change)
        df['price_momentum'] = df['close'].pct_change(periods=lookback)
        
        # Moving average momentum
        df['sma_short'] = df['close'].rolling(window=lookback).mean()
        df['sma_long'] = df['close'].rolling(window=lookback*2).mean()
        df['ma_momentum'] = (df['sma_short'] - df['sma_long']) / df['sma_long']
        
        # Volume momentum
        df['volume_momentum'] = df['volume'].pct_change(periods=lookback)
        
        # RSI momentum
        df['rsi'] = DataPreprocessor._calculate_rsi(df['close'])
        df['rsi_momentum'] = df['rsi'].diff(periods=lookback)
        
        # MACD momentum
        df['ema_12'] = df['close'].ewm(span=12).mean()
        df['ema_26'] = df['close'].ewm(span=26).mean()
        df['macd'] = df['ema_12'] - df['ema_26']
        df['macd_signal'] = df['macd'].ewm(span=9).mean()
        df['macd_momentum'] = df['macd'] - df['macd_signal']
        
        # Bollinger Band position (momentum indicator)
        bb_window = 20
        df['bb_middle'] = df['close'].rolling(window=bb_window).mean()
        bb_std = df['close'].rolling(window=bb_window).std()
        df['bb_upper'] = df['bb_middle'] + (bb_std * 2)
        df['bb_lower'] = df['bb_middle'] - (bb_std * 2)
        df['bb_position'] = (df['close'] - df['bb_middle']) / (bb_std * 2)
        
        # Momentum score (composite)
        df['momentum_score'] = self._calculate_momentum_score(df)
        
        return df
    
    def _calculate_momentum_score(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate composite momentum score from multiple indicators.
        
        Args:
            data: DataFrame with momentum indicators
            
        Returns:
            Composite momentum score
        """
        score = pd.Series(0.0, index=data.index)
        
        # Price momentum component (40% weight)
        if 'price_momentum' in data.columns:
            price_score = np.tanh(data['price_momentum'] * 10)  # Normalize to [-1, 1]
            score += 0.4 * price_score
        
        # Moving average momentum component (20% weight)
        if 'ma_momentum' in data.columns:
            ma_score = np.tanh(data['ma_momentum'] * 20)
            score += 0.2 * ma_score
        
        # MACD momentum component (20% weight)
        if 'macd_momentum' in data.columns:
            macd_score = np.tanh(data['macd_momentum'] * 5)
            score += 0.2 * macd_score
        
        # RSI momentum component (10% weight)
        if 'rsi_momentum' in data.columns:
            rsi_score = np.tanh(data['rsi_momentum'] * 0.1)
            score += 0.1 * rsi_score
        
        # Bollinger Band position component (10% weight)
        if 'bb_position' in data.columns:
            bb_score = np.tanh(data['bb_position'] * 2)
            score += 0.1 * bb_score
        
        return score
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals based on momentum logic.
        
        Args:
            data: Prepared data with momentum indicators
            
        Returns:
            Series with trading signals (1=buy, -1=sell, 0=hold)
        """
        signals = pd.Series(0, index=data.index)
        
        momentum_threshold = self.get_parameter('momentum_threshold', 0.02)
        
        # Primary momentum conditions
        strong_positive_momentum = data['momentum_score'] > momentum_threshold
        strong_negative_momentum = data['momentum_score'] < -momentum_threshold
        
        # Additional confirmation filters
        use_volume_confirmation = self.get_parameter('volume_confirmation', True)
        if use_volume_confirmation and 'volume_momentum' in data.columns:
            volume_confirmation_buy = data['volume_momentum'] > 0
            volume_confirmation_sell = data['volume_momentum'] > 0  # High volume on sell too
            strong_positive_momentum = strong_positive_momentum & volume_confirmation_buy
            strong_negative_momentum = strong_negative_momentum & volume_confirmation_sell
        
        # RSI filter to avoid extreme conditions
        use_rsi_filter = self.get_parameter('rsi_filter', True)
        if use_rsi_filter and 'rsi' in data.columns:
            rsi_not_overbought = data['rsi'] < 80
            rsi_not_oversold = data['rsi'] > 20
            strong_positive_momentum = strong_positive_momentum & rsi_not_overbought
            strong_negative_momentum = strong_negative_momentum & rsi_not_oversold
        
        # Trend filter (only trade in direction of longer-term trend)
        use_trend_filter = self.get_parameter('trend_filter', False)
        if use_trend_filter and 'sma_long' in data.columns:
            uptrend = data['close'] > data['sma_long']
            downtrend = data['close'] < data['sma_long']
            strong_positive_momentum = strong_positive_momentum & uptrend
            strong_negative_momentum = strong_negative_momentum & downtrend
        
        # Apply signals
        signals[strong_positive_momentum] = 1
        signals[strong_negative_momentum] = -1
        
        # Optional: Add momentum persistence filter
        use_persistence_filter = self.get_parameter('persistence_filter', False)
        if use_persistence_filter:
            signals = self._apply_persistence_filter(signals, data)
        
        logger.info(f"Generated {(signals == 1).sum()} buy signals and {(signals == -1).sum()} sell signals")
        
        return signals
    
    def _apply_persistence_filter(self, signals: pd.Series, data: pd.DataFrame, min_persistence: int = 3) -> pd.Series:
        """
        Apply persistence filter to ensure momentum persists for minimum periods.
        
        Args:
            signals: Raw signals
            data: Data with momentum indicators
            min_persistence: Minimum periods momentum must persist
            
        Returns:
            Filtered signals
        """
        filtered_signals = pd.Series(0, index=signals.index)
        momentum_threshold = self.get_parameter('momentum_threshold', 0.02)
        
        for i in range(min_persistence, len(signals)):
            # Check if momentum has been consistent for min_persistence periods
            recent_momentum = data['momentum_score'].iloc[i-min_persistence+1:i+1]
            
            if signals.iloc[i] == 1:  # Buy signal
                if all(recent_momentum > momentum_threshold):
                    filtered_signals.iloc[i] = 1
            elif signals.iloc[i] == -1:  # Sell signal
                if all(recent_momentum < -momentum_threshold):
                    filtered_signals.iloc[i] = -1
        
        return filtered_signals
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate momentum strategy-specific metrics.
        
        Args:
            data: Data with signals and momentum indicators
            
        Returns:
            Dictionary of strategy metrics
        """
        if 'signal' not in data.columns:
            return {}
        
        metrics = {}
        
        # Momentum statistics
        if 'momentum_score' in data.columns:
            metrics['avg_momentum_score'] = data['momentum_score'].mean()
            metrics['momentum_volatility'] = data['momentum_score'].std()
            metrics['max_momentum'] = data['momentum_score'].max()
            metrics['min_momentum'] = data['momentum_score'].min()
        
        # Signal timing analysis
        buy_signals = data[data['signal'] == 1]
        sell_signals = data[data['signal'] == -1]
        
        if len(buy_signals) > 0 and 'momentum_score' in data.columns:
            metrics['avg_buy_momentum'] = buy_signals['momentum_score'].mean()
        
        if len(sell_signals) > 0 and 'momentum_score' in data.columns:
            metrics['avg_sell_momentum'] = sell_signals['momentum_score'].mean()
        
        # Momentum persistence
        if 'momentum_score' in data.columns:
            momentum_changes = (data['momentum_score'].diff().abs() > 0.01).sum()
            metrics['momentum_persistence'] = 1 - (momentum_changes / len(data))
        
        return metrics
