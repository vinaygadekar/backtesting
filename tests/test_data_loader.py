"""
Tests for data loading functionality.
"""

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from src.data.data_loader import DataLoader


class TestDataLoader:
    """Test cases for DataLoader class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.loader = DataLoader()
    
    def test_init(self):
        """Test DataLoader initialization."""
        assert isinstance(self.loader.cache, dict)
        assert len(self.loader.cache) == 0
    
    @patch('src.data.data_loader.yf.Ticker')
    def test_fetch_yahoo_data_success(self, mock_ticker):
        """Test successful data fetching from Yahoo Finance."""
        # Mock data
        mock_data = pd.DataFrame({
            'Open': [100, 101, 102],
            'High': [105, 106, 107],
            'Low': [99, 100, 101],
            'Close': [104, 105, 106],
            'Volume': [1000, 1100, 1200]
        }, index=pd.date_range('2023-01-01', periods=3))
        
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = mock_data
        mock_ticker.return_value = mock_ticker_instance
        
        # Test
        result = self.loader.fetch_yahoo_data('AAPL', '2023-01-01', '2023-01-03')
        
        # Assertions
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3
        assert 'close' in result.columns  # Should be lowercase
        mock_ticker.assert_called_once_with('AAPL')
    
    @patch('src.data.data_loader.yf.Ticker')
    def test_fetch_yahoo_data_empty(self, mock_ticker):
        """Test handling of empty data from Yahoo Finance."""
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = pd.DataFrame()
        mock_ticker.return_value = mock_ticker_instance
        
        with pytest.raises(ValueError, match="No data found for symbol"):
            self.loader.fetch_yahoo_data('INVALID', '2023-01-01', '2023-01-03')
    
    def test_cache_functionality(self):
        """Test data caching functionality."""
        # Mock successful fetch
        with patch('src.data.data_loader.yf.Ticker') as mock_ticker:
            mock_data = pd.DataFrame({
                'Close': [100, 101, 102]
            }, index=pd.date_range('2023-01-01', periods=3))
            
            mock_ticker_instance = MagicMock()
            mock_ticker_instance.history.return_value = mock_data
            mock_ticker.return_value = mock_ticker_instance
            
            # First call should fetch data
            result1 = self.loader.fetch_yahoo_data('AAPL', '2023-01-01', '2023-01-03')
            
            # Second call should use cache
            result2 = self.loader.fetch_yahoo_data('AAPL', '2023-01-01', '2023-01-03')
            
            # Should only call ticker once (first time)
            assert mock_ticker.call_count == 1
            pd.testing.assert_frame_equal(result1, result2)
    
    def test_clear_cache(self):
        """Test cache clearing functionality."""
        # Add something to cache
        self.loader.cache['test'] = 'data'
        assert len(self.loader.cache) == 1
        
        # Clear cache
        self.loader.clear_cache()
        assert len(self.loader.cache) == 0
    
    def test_load_csv_data(self):
        """Test CSV data loading."""
        # Create temporary CSV data
        test_data = pd.DataFrame({
            'date': ['2023-01-01', '2023-01-02', '2023-01-03'],
            'close': [100, 101, 102],
            'volume': [1000, 1100, 1200]
        })
        
        with patch('pandas.read_csv', return_value=test_data):
            result = self.loader.load_csv_data('test.csv')
            
            assert isinstance(result, pd.DataFrame)
            assert isinstance(result.index, pd.DatetimeIndex)
            assert len(result) == 3
    
    @patch('src.data.data_loader.yf.Ticker')
    def test_fetch_multiple_symbols(self, mock_ticker):
        """Test fetching data for multiple symbols."""
        mock_data = pd.DataFrame({
            'Close': [100, 101, 102]
        }, index=pd.date_range('2023-01-01', periods=3))
        
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = mock_data
        mock_ticker.return_value = mock_ticker_instance
        
        symbols = ['AAPL', 'MSFT', 'GOOGL']
        result = self.loader.fetch_multiple_symbols(symbols, '2023-01-01', '2023-01-03')
        
        assert isinstance(result, dict)
        assert len(result) == 3
        assert all(symbol in result for symbol in symbols)
        assert mock_ticker.call_count == 3
