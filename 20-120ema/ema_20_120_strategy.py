"""
20-120 EMA Trading Strategy Implementation

This strategy manages trades daily based on EMA crossovers and slopes.
- Long positions only
- 25% position sizing on entries
- Dynamic stop loss based on lowest low when below 20 EMA
- Position management based on EMA slopes
"""

import pandas as pd
import numpy as np
import sys
import os

# Add parent directories to path to import from src
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.strategies.base_strategy import BaseStrategy
import logging

logger = logging.getLogger(__name__)


class EMA20120Strategy(BaseStrategy):
    """
    20-120 EMA Trading Strategy
    
    Strategy Logic:
    1. Exit all positions if 20 EMA < 120 EMA
    2. Primary Entry: 120 EMA slope upward (7 days) + price < avg(20EMA, 120EMA) -> 25% position
    3. Secondary Entry: Both EMAs upward + 20EMA > 120EMA + 20EMA slope > 120EMA slope -> 25% position
    4. Stop Loss: Lowest low when price was below 20 EMA
    5. Partial Exit: 50% exit when 20 EMA slope turns flat/negative (3 days)
    """
    
    def __init__(self, name: str = "EMA20120Strategy", parameters: dict = None):
        default_params = {
            'ema_short': 20,
            'ema_long': 120,
            'slope_short_period': 3,
            'slope_long_period': 7,
            'position_size': 0.25,  # 25% of account
            'partial_exit_ratio': 0.5  # 50% exit
        }
        
        if parameters:
            default_params.update(parameters)
            
        super().__init__(name, default_params)
        
        # Strategy state variables
        self.current_position = 0.0  # Current position size (0.0 to 1.0)
        self.stop_loss_level = None
        self.lowest_low_tracker = None
        
    def calculate_ema(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average"""
        return data.ewm(span=period, adjust=False).mean()
    
    def calculate_slope(self, data: pd.Series, period: int) -> pd.Series:
        """
        Calculate slope of a series over specified period
        Returns the slope as percentage change per day
        """
        slopes = pd.Series(index=data.index, dtype=float)
        
        for i in range(period, len(data)):
            y_values = data.iloc[i-period+1:i+1].values
            x_values = np.arange(len(y_values))
            
            if len(y_values) >= 2:
                # Calculate linear regression slope
                slope = np.polyfit(x_values, y_values, 1)[0]
                # Convert to percentage change per day
                slopes.iloc[i] = (slope / y_values[0]) * 100 if y_values[0] != 0 else 0
            else:
                slopes.iloc[i] = 0
                
        return slopes
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare data with EMAs and slopes"""
        prepared_data = data.copy()
        
        # Calculate EMAs
        prepared_data['ema_20'] = self.calculate_ema(data['close'], self.get_parameter('ema_short'))
        prepared_data['ema_120'] = self.calculate_ema(data['close'], self.get_parameter('ema_long'))
        
        # Calculate EMA slopes
        prepared_data['ema_20_slope'] = self.calculate_slope(
            prepared_data['ema_20'], 
            self.get_parameter('slope_short_period')
        )
        prepared_data['ema_120_slope'] = self.calculate_slope(
            prepared_data['ema_120'], 
            self.get_parameter('slope_long_period')
        )
        
        # Calculate average of EMAs
        prepared_data['ema_avg'] = (prepared_data['ema_20'] + prepared_data['ema_120']) / 2
        
        return prepared_data
    
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate trading signals based on 20-120 EMA strategy
        
        Returns DataFrame with:
        - signal: 1 (buy), -1 (sell), 0 (hold)
        - position_change: actual position change
        - stop_loss: current stop loss level
        - position_size: current position size
        """
        signals_df = pd.DataFrame(index=data.index)
        signals_df['signal'] = 0
        signals_df['position_change'] = 0.0
        signals_df['stop_loss'] = np.nan
        signals_df['position_size'] = 0.0
        signals_df['action_reason'] = ''
        
        # Reset state variables
        self.current_position = 0.0
        self.stop_loss_level = None
        self.lowest_low_tracker = None
        
        for i, (date, row) in enumerate(data.iterrows()):
            if i < max(self.get_parameter('ema_long'), self.get_parameter('slope_long_period')):
                # Not enough data for calculations
                signals_df.loc[date, 'position_size'] = self.current_position
                continue
            
            current_price = row['close']
            ema_20 = row['ema_20']
            ema_120 = row['ema_120']
            ema_20_slope = row['ema_20_slope']
            ema_120_slope = row['ema_120_slope']
            ema_avg = row['ema_avg']
            current_low = row['low']
            
            # Track lowest low when price is below 20 EMA
            if current_price < ema_20:
                if self.lowest_low_tracker is None:
                    self.lowest_low_tracker = current_low
                else:
                    self.lowest_low_tracker = min(self.lowest_low_tracker, current_low)
                
                # Set stop loss if we have a position
                if self.current_position > 0:
                    self.stop_loss_level = self.lowest_low_tracker
            
            # Reset lowest low tracker if no position
            if self.current_position == 0:
                self.lowest_low_tracker = None
                self.stop_loss_level = None
            
            # Check stop loss first
            if (self.current_position > 0 and 
                self.stop_loss_level is not None and 
                current_price <= self.stop_loss_level):
                
                # Exit all positions due to stop loss
                signals_df.loc[date, 'signal'] = -1
                signals_df.loc[date, 'position_change'] = -self.current_position
                signals_df.loc[date, 'action_reason'] = 'Stop Loss Hit'
                self.current_position = 0.0
                self.stop_loss_level = None
                self.lowest_low_tracker = None
            
            # Rule 1: Exit all positions if 20 EMA < 120 EMA
            elif ema_20 < ema_120 and self.current_position > 0:
                signals_df.loc[date, 'signal'] = -1
                signals_df.loc[date, 'position_change'] = -self.current_position
                signals_df.loc[date, 'action_reason'] = '20 EMA below 120 EMA'
                self.current_position = 0.0
                self.stop_loss_level = None
                self.lowest_low_tracker = None
            
            # Rule 2: Partial exit when 20 EMA slope turns flat/negative
            elif (self.current_position > 0 and 
                  ema_20_slope <= 0):
                
                partial_exit = self.current_position * self.get_parameter('partial_exit_ratio')
                signals_df.loc[date, 'signal'] = -1
                signals_df.loc[date, 'position_change'] = -partial_exit
                signals_df.loc[date, 'action_reason'] = '20 EMA slope flat/negative - partial exit'
                self.current_position -= partial_exit
            
            # Entry conditions (only if 20 EMA >= 120 EMA)
            elif ema_20 >= ema_120:
                
                # Primary Entry: 120 EMA slope upward + price < avg(20EMA, 120EMA)
                if (ema_120_slope > 0 and 
                    current_price < ema_avg and
                    self.current_position < 1.0):
                    
                    position_add = min(self.get_parameter('position_size'), 1.0 - self.current_position)
                    signals_df.loc[date, 'signal'] = 1
                    signals_df.loc[date, 'position_change'] = position_add
                    signals_df.loc[date, 'action_reason'] = 'Primary Entry: 120 EMA up + price < EMA avg'
                    self.current_position += position_add
                
                # Secondary Entry: Both EMAs upward + 20EMA > 120EMA + 20EMA slope > 120EMA slope
                elif (ema_20_slope > 0 and 
                      ema_120_slope > 0 and
                      ema_20 > ema_120 and
                      ema_20_slope > ema_120_slope and
                      self.current_position < 1.0):
                    
                    position_add = min(self.get_parameter('position_size'), 1.0 - self.current_position)
                    signals_df.loc[date, 'signal'] = 1
                    signals_df.loc[date, 'position_change'] = position_add
                    signals_df.loc[date, 'action_reason'] = 'Secondary Entry: Both EMAs up + 20>120 + 20 slope > 120 slope'
                    self.current_position += position_add
            
            # Record current state
            signals_df.loc[date, 'position_size'] = self.current_position
            signals_df.loc[date, 'stop_loss'] = self.stop_loss_level if self.stop_loss_level else np.nan
        
        return signals_df
    
    def get_strategy_summary(self, signals_df: pd.DataFrame) -> dict:
        """Get summary statistics of the strategy performance"""
        total_trades = len(signals_df[signals_df['signal'] != 0])
        buy_signals = len(signals_df[signals_df['signal'] == 1])
        sell_signals = len(signals_df[signals_df['signal'] == -1])
        
        # Count different types of actions
        action_counts = signals_df['action_reason'].value_counts().to_dict()
        
        max_position = signals_df['position_size'].max()
        avg_position = signals_df['position_size'].mean()
        
        return {
            'total_trades': total_trades,
            'buy_signals': buy_signals,
            'sell_signals': sell_signals,
            'max_position_size': max_position,
            'avg_position_size': avg_position,
            'action_breakdown': action_counts
        }
