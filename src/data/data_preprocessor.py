"""
Data preprocessing utilities for cleaning and transforming financial data.
"""

import pandas as pd
import numpy as np
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)


class DataPreprocessor:
    """
    Utility class for preprocessing financial data.
    """
    
    @staticmethod
    def add_technical_indicators(data: pd.DataFrame) -> pd.DataFrame:
        """
        Add common technical indicators to the data.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with added technical indicators
        """
        df = data.copy()
        
        # Simple Moving Averages
        df['sma_10'] = df['close'].rolling(window=10).mean()
        df['sma_20'] = df['close'].rolling(window=20).mean()
        df['sma_50'] = df['close'].rolling(window=50).mean()
        
        # Exponential Moving Averages
        df['ema_12'] = df['close'].ewm(span=12).mean()
        df['ema_26'] = df['close'].ewm(span=26).mean()
        
        # MACD
        df['macd'] = df['ema_12'] - df['ema_26']
        df['macd_signal'] = df['macd'].ewm(span=9).mean()
        df['macd_histogram'] = df['macd'] - df['macd_signal']
        
        # RSI
        df['rsi'] = DataPreprocessor._calculate_rsi(df['close'])
        
        # Bollinger Bands
        bb_window = 20
        bb_std = 2
        df['bb_middle'] = df['close'].rolling(window=bb_window).mean()
        bb_std_dev = df['close'].rolling(window=bb_window).std()
        df['bb_upper'] = df['bb_middle'] + (bb_std_dev * bb_std)
        df['bb_lower'] = df['bb_middle'] - (bb_std_dev * bb_std)
        
        # Volume indicators
        df['volume_sma'] = df['volume'].rolling(window=20).mean()
        df['volume_ratio'] = df['volume'] / df['volume_sma']
        
        # Price change indicators
        df['returns'] = df['close'].pct_change()
        df['log_returns'] = np.log(df['close'] / df['close'].shift(1))
        
        logger.info("Added technical indicators to data")
        return df
    
    @staticmethod
    def _calculate_rsi(prices: pd.Series, window: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index (RSI).
        
        Args:
            prices: Price series
            window: RSI calculation window
            
        Returns:
            RSI series
        """
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    @staticmethod
    def clean_data(data: pd.DataFrame) -> pd.DataFrame:
        """
        Clean the data by handling missing values and outliers.
        
        Args:
            data: Raw DataFrame
            
        Returns:
            Cleaned DataFrame
        """
        df = data.copy()
        
        # Remove rows with all NaN values
        df = df.dropna(how='all')
        
        # Forward fill missing values for price data
        price_columns = ['open', 'high', 'low', 'close']
        for col in price_columns:
            if col in df.columns:
                df[col] = df[col].fillna(method='ffill')
        
        # Fill volume with 0 if missing
        if 'volume' in df.columns:
            df['volume'] = df['volume'].fillna(0)
        
        # Remove extreme outliers (beyond 5 standard deviations)
        for col in price_columns:
            if col in df.columns:
                mean = df[col].mean()
                std = df[col].std()
                df = df[np.abs(df[col] - mean) <= (5 * std)]
        
        logger.info(f"Data cleaned, {len(df)} rows remaining")
        return df
    
    @staticmethod
    def resample_data(data: pd.DataFrame, frequency: str) -> pd.DataFrame:
        """
        Resample data to different frequency.
        
        Args:
            data: DataFrame with datetime index
            frequency: Resampling frequency ('D', 'W', 'M', etc.)
            
        Returns:
            Resampled DataFrame
        """
        if not isinstance(data.index, pd.DatetimeIndex):
            raise ValueError("Data must have datetime index for resampling")
        
        # Define aggregation rules
        agg_rules = {
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }
        
        # Only use rules for columns that exist
        available_rules = {k: v for k, v in agg_rules.items() if k in data.columns}
        
        # Add mean aggregation for other numeric columns
        for col in data.columns:
            if col not in available_rules and pd.api.types.is_numeric_dtype(data[col]):
                available_rules[col] = 'mean'
        
        resampled = data.resample(frequency).agg(available_rules)
        
        logger.info(f"Data resampled to {frequency} frequency, {len(resampled)} rows")
        return resampled
    
    @staticmethod
    def normalize_data(data: pd.DataFrame, method: str = 'minmax') -> pd.DataFrame:
        """
        Normalize numerical data.
        
        Args:
            data: DataFrame to normalize
            method: Normalization method ('minmax', 'zscore')
            
        Returns:
            Normalized DataFrame
        """
        df = data.copy()
        numeric_columns = df.select_dtypes(include=[np.number]).columns
        
        if method == 'minmax':
            df[numeric_columns] = (df[numeric_columns] - df[numeric_columns].min()) / (
                df[numeric_columns].max() - df[numeric_columns].min()
            )
        elif method == 'zscore':
            df[numeric_columns] = (df[numeric_columns] - df[numeric_columns].mean()) / df[numeric_columns].std()
        else:
            raise ValueError("Method must be 'minmax' or 'zscore'")
        
        logger.info(f"Data normalized using {method} method")
        return df
