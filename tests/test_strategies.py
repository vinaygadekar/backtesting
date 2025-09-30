"""
Tests for trading strategies.
"""

import pytest
import pandas as pd
import numpy as np
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.momentum import MomentumStrategy
from src.strategies.breakout import BreakoutStrategy


class TestMeanReversionStrategy:
    """Test cases for MeanReversionStrategy."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.strategy = MeanReversionStrategy(window=20, threshold=2.0)
        
        # Create sample data
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        np.random.seed(42)
        prices = 100 + np.cumsum(np.random.randn(100) * 0.01)
        
        self.sample_data = pd.DataFrame({
            'open': prices * 0.99,
            'high': prices * 1.02,
            'low': prices * 0.98,
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
    
    def test_init(self):
        """Test strategy initialization."""
        assert self.strategy.name == 'MeanReversion'
        assert self.strategy.get_parameter('window') == 20
        assert self.strategy.get_parameter('threshold') == 2.0
    
    def test_validate_data(self):
        """Test data validation."""
        # Valid data
        assert self.strategy.validate_data(self.sample_data) == True
        
        # Invalid data (missing columns)
        invalid_data = self.sample_data.drop('close', axis=1)
        assert self.strategy.validate_data(invalid_data) == False
        
        # Empty data
        empty_data = pd.DataFrame()
        assert self.strategy.validate_data(empty_data) == False
    
    def test_prepare_data(self):
        """Test data preparation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        
        # Check that indicators were added
        assert 'sma' in prepared_data.columns
        assert 'upper_band' in prepared_data.columns
        assert 'lower_band' in prepared_data.columns
        assert 'price_position' in prepared_data.columns
    
    def test_generate_signals(self):
        """Test signal generation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        signals = self.strategy.generate_signals(prepared_data)
        
        assert isinstance(signals, pd.Series)
        assert len(signals) == len(self.sample_data)
        assert all(signal in [-1, 0, 1] for signal in signals)
    
    def test_run_strategy(self):
        """Test complete strategy run."""
        result = self.strategy.run(self.sample_data)
        
        assert isinstance(result, pd.DataFrame)
        assert 'signal' in result.columns
        assert len(result) == len(self.sample_data)


class TestMomentumStrategy:
    """Test cases for MomentumStrategy."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.strategy = MomentumStrategy(lookback_period=10, momentum_threshold=0.02)
        
        # Create sample data with trend
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        np.random.seed(42)
        trend = np.linspace(100, 120, 100)
        noise = np.random.randn(100) * 0.5
        prices = trend + noise
        
        self.sample_data = pd.DataFrame({
            'open': prices * 0.99,
            'high': prices * 1.02,
            'low': prices * 0.98,
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
    
    def test_init(self):
        """Test strategy initialization."""
        assert self.strategy.name == 'Momentum'
        assert self.strategy.get_parameter('lookback_period') == 10
        assert self.strategy.get_parameter('momentum_threshold') == 0.02
    
    def test_prepare_data(self):
        """Test data preparation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        
        # Check that momentum indicators were added
        assert 'price_momentum' in prepared_data.columns
        assert 'momentum_score' in prepared_data.columns
        assert 'ma_momentum' in prepared_data.columns
    
    def test_generate_signals(self):
        """Test signal generation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        signals = self.strategy.generate_signals(prepared_data)
        
        assert isinstance(signals, pd.Series)
        assert len(signals) == len(self.sample_data)
        assert all(signal in [-1, 0, 1] for signal in signals)


class TestBreakoutStrategy:
    """Test cases for BreakoutStrategy."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.strategy = BreakoutStrategy(lookback_period=20, breakout_threshold=0.02)
        
        # Create sample data with breakout pattern
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        np.random.seed(42)
        
        # Create consolidation followed by breakout
        prices = np.concatenate([
            np.random.normal(100, 1, 50),  # Consolidation
            np.linspace(100, 110, 50)      # Breakout
        ])
        
        self.sample_data = pd.DataFrame({
            'open': prices * 0.99,
            'high': prices * 1.02,
            'low': prices * 0.98,
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
    
    def test_init(self):
        """Test strategy initialization."""
        assert self.strategy.name == 'Breakout'
        assert self.strategy.get_parameter('lookback_period') == 20
        assert self.strategy.get_parameter('breakout_threshold') == 0.02
    
    def test_prepare_data(self):
        """Test data preparation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        
        # Check that breakout indicators were added
        assert 'resistance' in prepared_data.columns
        assert 'support' in prepared_data.columns
        assert 'breakout_strength_up' in prepared_data.columns
        assert 'consolidation' in prepared_data.columns
    
    def test_generate_signals(self):
        """Test signal generation."""
        prepared_data = self.strategy.prepare_data(self.sample_data)
        signals = self.strategy.generate_signals(prepared_data)
        
        assert isinstance(signals, pd.Series)
        assert len(signals) == len(self.sample_data)
        assert all(signal in [-1, 0, 1] for signal in signals)
