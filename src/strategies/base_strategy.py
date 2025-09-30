"""
Base strategy class that all trading strategies should inherit from.
"""

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    
    All strategy implementations should inherit from this class and implement
    the generate_signals method.
    """
    
    def __init__(self, name: str, parameters: Dict[str, Any] = None):
        """
        Initialize the base strategy.
        
        Args:
            name: Strategy name
            parameters: Dictionary of strategy parameters
        """
        self.name = name
        self.parameters = parameters or {}
        self.signals = None
        self.data = None
        
    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate trading signals based on the input data.
        
        Args:
            data: DataFrame with OHLCV data and any additional indicators
            
        Returns:
            DataFrame with trading signals (1 for buy, -1 for sell, 0 for hold)
        """
        pass
    
    def validate_data(self, data: pd.DataFrame) -> bool:
        """
        Validate that the input data has required columns.
        
        Args:
            data: DataFrame to validate
            
        Returns:
            True if data is valid, False otherwise
        """
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in data.columns]
        
        if missing_columns:
            logger.error(f"Missing required columns: {missing_columns}")
            return False
        
        if data.empty:
            logger.error("Data is empty")
            return False
        
        return True
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data for strategy execution (can be overridden by subclasses).
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Prepared data with any additional indicators
        """
        return data.copy()
    
    def get_parameter(self, key: str, default: Any = None) -> Any:
        """
        Get a strategy parameter with optional default value.
        
        Args:
            key: Parameter key
            default: Default value if key not found
            
        Returns:
            Parameter value or default
        """
        return self.parameters.get(key, default)
    
    def set_parameter(self, key: str, value: Any) -> None:
        """
        Set a strategy parameter.
        
        Args:
            key: Parameter key
            value: Parameter value
        """
        self.parameters[key] = value
    
    def run(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Run the complete strategy pipeline.
        
        Args:
            data: Input OHLCV data
            
        Returns:
            DataFrame with signals and prepared data
        """
        if not self.validate_data(data):
            raise ValueError("Invalid input data")
        
        # Prepare data (add indicators, etc.)
        prepared_data = self.prepare_data(data)
        
        # Generate signals
        signals = self.generate_signals(prepared_data)
        
        # Store results
        self.data = prepared_data
        self.signals = signals
        
        # Combine data and signals
        result = prepared_data.copy()
        result['signal'] = signals
        
        logger.info(f"Strategy '{self.name}' executed successfully")
        return result
    
    def get_signal_summary(self) -> Dict[str, int]:
        """
        Get summary of generated signals.
        
        Returns:
            Dictionary with signal counts
        """
        if self.signals is None:
            return {"error": "No signals generated yet"}
        
        signal_counts = self.signals.value_counts().to_dict()
        return {
            "buy_signals": signal_counts.get(1, 0),
            "sell_signals": signal_counts.get(-1, 0),
            "hold_signals": signal_counts.get(0, 0),
            "total_signals": len(self.signals)
        }
    
    def __str__(self) -> str:
        """String representation of the strategy."""
        return f"{self.name} Strategy with parameters: {self.parameters}"
    
    def __repr__(self) -> str:
        """Detailed string representation of the strategy."""
        return f"BaseStrategy(name='{self.name}', parameters={self.parameters})"
