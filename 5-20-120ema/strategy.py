"""
5-20-120 EMA Trading Strategy Implementation

This strategy trades QQQ using TQQQ (3x long) and SQQQ (3x short) based on EMA crossovers.
- Multiple entry paths: LONG_11, LONG_21, and SHORT
- Scaling positions with different sizing rules
- Complex exit conditions and stops
- Tolerance-based comparisons to avoid noise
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


class EMA5_20_120Strategy(BaseStrategy):
    """
    5-20-120 EMA Trading Strategy
    
    Strategy Logic:
    - Uses QQQ data for signals, trades TQQQ/SQQQ
    - Three EMAs: 5, 20, 120 periods
    - Multiple entry paths with different scaling rules
    - Tolerance-based comparisons to avoid noise
    - Complex position management with stops and scaling
    """
    
    def __init__(self, name: str = "EMA5_20_120Strategy", parameters: dict = None):
        default_params = {
            'ema_fast': 5,
            'ema_mid': 20,
            'ema_slow': 120,
            'tol_abs': 0.01,  # 1 cent minimum tolerance
            'tol_rel': 0.0005,  # 5 bps relative tolerance
            'warmup_bars': 120,
            'long_position_size': 0.25,  # 25% per scale for long positions
            'short_position_size': 0.50,  # 50% per scale for short positions
            'max_long_scales': 4,
            'max_short_scales': 2,
            'long_21_stop_multiplier': 0.98  # 2% below EMA120 for LONG_21 stop
        }
        
        if parameters:
            default_params.update(parameters)
            
        super().__init__(name, default_params)
        
        # Strategy state variables
        self.position = "FLAT"  # FLAT, LONG, SHORT
        self.path = "NONE"  # NONE, LONG_11, LONG_21, SHORT
        self.scale_steps = 0
        self.was_below = False  # For LONG_21 logic
        self.saw_cross_up = False  # For LONG_21 exit logic
        self.short_stop_level = None
        self.pos_target_notional = None
        self.current_position_size = 0.0
        
    def calculate_ema(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average"""
        return data.ewm(span=period, adjust=False).mean()
    
    def tol(self, px: float) -> float:
        """Calculate tolerance for price comparisons"""
        return max(self.get_parameter('tol_abs'), self.get_parameter('tol_rel') * px)
    
    def gt(self, a: float, b: float, px: float) -> bool:
        """Greater than with tolerance"""
        return a > b + self.tol(px)
    
    def lt(self, a: float, b: float, px: float) -> bool:
        """Less than with tolerance"""
        return a < b - self.tol(px)
    
    def eq(self, a: float, b: float, px: float) -> bool:
        """Equal with tolerance"""
        return abs(a - b) <= self.tol(px)
    
    def cross_up(self, a: float, b: float, px: float, a_prev: float, b_prev: float, px_prev: float) -> bool:
        """Cross up detection with tolerance"""
        return (a_prev <= b_prev + self.tol(px_prev)) and self.gt(a, b, px)
    
    def cross_down(self, a: float, b: float, px: float, a_prev: float, b_prev: float, px_prev: float) -> bool:
        """Cross down detection with tolerance"""
        return (a_prev >= b_prev - self.tol(px_prev)) and self.lt(a, b, px)
    
    def reset_state(self):
        """Reset all strategy state variables"""
        self.position = "FLAT"
        self.path = "NONE"
        self.scale_steps = 0
        self.was_below = False
        self.saw_cross_up = False
        self.short_stop_level = None
        self.pos_target_notional = None
        self.current_position_size = 0.0
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare data with EMAs and derived values"""
        prepared_data = data.copy()
        
        # Calculate EMAs
        prepared_data['ema_5'] = self.calculate_ema(data['close'], self.get_parameter('ema_fast'))
        prepared_data['ema_20'] = self.calculate_ema(data['close'], self.get_parameter('ema_mid'))
        prepared_data['ema_120'] = self.calculate_ema(data['close'], self.get_parameter('ema_slow'))
        
        # Calculate average of EMA20 and EMA120
        prepared_data['avg_20_120'] = (prepared_data['ema_20'] + prepared_data['ema_120']) / 2
        
        return prepared_data
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals based on 5-20-120 EMA strategy
        
        Returns Series with:
        - signal: 1 (buy), -1 (sell), 0 (hold)
        """
        # Generate detailed signals first
        detailed_signals = self.generate_detailed_signals(data)
        
        # Return just the signal column for base strategy compatibility
        return detailed_signals['signal']
    
    def generate_detailed_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate detailed trading signals with all information
        
        Returns DataFrame with:
        - signal: 1 (buy), -1 (sell), 0 (hold)
        - position_change: actual position change
        - instrument: TQQQ or SQQQ
        - action_reason: reason for the action
        - position_size: current total position size
        - path: current strategy path
        - scale_steps: current scale step
        """
        signals_df = pd.DataFrame(index=data.index)
        signals_df['signal'] = 0
        signals_df['position_change'] = 0.0
        signals_df['instrument'] = ''
        signals_df['action_reason'] = ''
        signals_df['position_size'] = 0.0
        signals_df['path'] = 'NONE'
        signals_df['scale_steps'] = 0
        signals_df['short_stop_level'] = np.nan
        
        # Reset state variables
        self.reset_state()
        
        # Store previous values for cross detection
        prev_ema_5 = None
        prev_ema_20 = None
        prev_ema_120 = None
        prev_close = None
        
        for i, (date, row) in enumerate(data.iterrows()):
            # Skip warmup period
            if i < self.get_parameter('warmup_bars'):
                signals_df.loc[date, 'position_size'] = self.current_position_size
                signals_df.loc[date, 'path'] = self.path
                signals_df.loc[date, 'scale_steps'] = self.scale_steps
                continue
            
            current_price = row['close']
            ema_5 = row['ema_5']
            ema_20 = row['ema_20']
            ema_120 = row['ema_120']
            avg_20_120 = row['avg_20_120']
            current_high = row['high']
            
            # Check for equality guard (no new entries if EMAs are equal within tolerance)
            equal_emas = (self.eq(ema_5, ema_20, current_price) or 
                         self.eq(ema_20, ema_120, current_price) or 
                         self.eq(ema_5, ema_120, current_price))
            
            exit_signal = False
            
            # Handle existing positions first
            if self.position == "LONG":
                # LONG_21 specific stops
                if self.path == "LONG_21":
                    if (current_price < ema_120 * self.get_parameter('long_21_stop_multiplier') or 
                        self.lt(ema_20, ema_120, current_price)):
                        exit_signal = True
                        signals_df.loc[date, 'action_reason'] = 'LONG_21 stop: price < EMA120*0.98 or EMA20 < EMA120'
                
                # Take profit conditions
                if not exit_signal:
                    if self.path == "LONG_11":
                        if (prev_ema_5 is not None and prev_ema_20 is not None and prev_close is not None and
                            self.cross_down(ema_5, ema_20, current_price, prev_ema_5, prev_ema_20, prev_close)):
                            exit_signal = True
                            signals_df.loc[date, 'action_reason'] = 'LONG_11 exit: EMA5 crossed down EMA20'
                    
                    elif self.path == "LONG_21":
                        # Update was_below flag
                        self.was_below = self.was_below or self.lt(ema_5, ema_20, current_price)
                        
                        # Check for cross up to set saw_cross_up flag
                        if (not self.saw_cross_up and prev_ema_5 is not None and prev_ema_20 is not None and prev_close is not None and
                            self.cross_up(ema_5, ema_20, current_price, prev_ema_5, prev_ema_20, prev_close)):
                            self.saw_cross_up = True
                        
                        # Exit on cross down after seeing cross up
                        if (self.saw_cross_up and prev_ema_5 is not None and prev_ema_20 is not None and prev_close is not None and
                            self.cross_down(ema_5, ema_20, current_price, prev_ema_5, prev_ema_20, prev_close)):
                            exit_signal = True
                            signals_df.loc[date, 'action_reason'] = 'LONG_21 exit: EMA5 crossed down EMA20 after cross up'
                
                if exit_signal:
                    signals_df.loc[date, 'signal'] = -1
                    signals_df.loc[date, 'position_change'] = -self.current_position_size
                    signals_df.loc[date, 'instrument'] = 'TQQQ'
                    self.reset_state()
                else:
                    # Check for scaling opportunities
                    if self.path == "LONG_11":
                        if (self.gt(ema_5, ema_20, current_price) and 
                            self.gt(ema_20, ema_120, current_price) and 
                            self.scale_steps < self.get_parameter('max_long_scales')):
                            
                            position_add = self.get_parameter('long_position_size')
                            signals_df.loc[date, 'signal'] = 1
                            signals_df.loc[date, 'position_change'] = position_add
                            signals_df.loc[date, 'instrument'] = 'TQQQ'
                            signals_df.loc[date, 'action_reason'] = 'LONG_11 scale: EMA5 > EMA20 > EMA120'
                            self.current_position_size += position_add
                            self.scale_steps += 1
                    
                    elif self.path == "LONG_21":
                        if (current_price < ema_20 and current_price > ema_120 and 
                            self.scale_steps < self.get_parameter('max_long_scales')):
                            
                            position_add = self.get_parameter('long_position_size')
                            signals_df.loc[date, 'signal'] = 1
                            signals_df.loc[date, 'position_change'] = position_add
                            signals_df.loc[date, 'instrument'] = 'TQQQ'
                            signals_df.loc[date, 'action_reason'] = 'LONG_21 scale: EMA120 < price < EMA20'
                            self.current_position_size += position_add
                            self.scale_steps += 1
            
            elif self.position == "SHORT":
                # Short exit conditions
                exit_on_close = False
                
                if self.gt(ema_20, ema_120, current_price):
                    exit_on_close = True
                    signals_df.loc[date, 'action_reason'] = 'SHORT exit: EMA20 > EMA120'
                elif ((prev_ema_5 is not None and prev_ema_20 is not None and prev_close is not None and
                       self.cross_up(ema_5, ema_20, current_price, prev_ema_5, prev_ema_20, prev_close)) or 
                      current_price > ema_120):
                    exit_on_close = True
                    signals_df.loc[date, 'action_reason'] = 'SHORT exit: EMA5 crossed up EMA20 or price > EMA120'
                
                if exit_on_close:
                    signals_df.loc[date, 'signal'] = -1
                    signals_df.loc[date, 'position_change'] = -self.current_position_size
                    signals_df.loc[date, 'instrument'] = 'SQQQ'
                    self.reset_state()
                else:
                    # Check for short scaling
                    if (self.lt(ema_5, ema_120, current_price) and 
                        self.scale_steps < self.get_parameter('max_short_scales')):
                        
                        position_add = self.get_parameter('short_position_size')
                        signals_df.loc[date, 'signal'] = 1
                        signals_df.loc[date, 'position_change'] = position_add
                        signals_df.loc[date, 'instrument'] = 'SQQQ'
                        signals_df.loc[date, 'action_reason'] = 'SHORT scale: EMA5 < EMA120'
                        self.current_position_size += position_add
                        self.scale_steps += 1
            
            # Entry conditions when FLAT
            elif self.position == "FLAT" and not equal_emas:
                # Short entry has priority
                if self.lt(ema_5, ema_120, current_price):
                    self.position = "SHORT"
                    self.path = "SHORT"
                    self.scale_steps = 1
                    self.short_stop_level = current_high * 1.02
                    self.pos_target_notional = self.get_parameter('short_position_size')
                    self.current_position_size = self.pos_target_notional
                    
                    signals_df.loc[date, 'signal'] = 1
                    signals_df.loc[date, 'position_change'] = self.pos_target_notional
                    signals_df.loc[date, 'instrument'] = 'SQQQ'
                    signals_df.loc[date, 'action_reason'] = 'SHORT entry: EMA5 < EMA120'
                
                # Long entries (only if not already short)
                elif self.gt(ema_5, ema_20, current_price) and self.gt(ema_20, ema_120, current_price):
                    # LONG_11 entry
                    self.position = "LONG"
                    self.path = "LONG_11"
                    self.scale_steps = 1
                    self.pos_target_notional = self.get_parameter('long_position_size')
                    self.current_position_size = self.pos_target_notional
                    self.saw_cross_up = False
                    
                    signals_df.loc[date, 'signal'] = 1
                    signals_df.loc[date, 'position_change'] = self.pos_target_notional
                    signals_df.loc[date, 'instrument'] = 'TQQQ'
                    signals_df.loc[date, 'action_reason'] = 'LONG_11 entry: EMA5 > EMA20 > EMA120'
                
                elif (self.gt(ema_20, ema_120, current_price) and 
                      current_price < avg_20_120 and 
                      current_price > ema_120):
                    # LONG_21 entry
                    self.position = "LONG"
                    self.path = "LONG_21"
                    self.scale_steps = 1
                    self.pos_target_notional = self.get_parameter('long_position_size')
                    self.current_position_size = self.pos_target_notional
                    self.was_below = self.lt(ema_5, ema_20, current_price)
                    self.saw_cross_up = False
                    
                    signals_df.loc[date, 'signal'] = 1
                    signals_df.loc[date, 'position_change'] = self.pos_target_notional
                    signals_df.loc[date, 'instrument'] = 'TQQQ'
                    signals_df.loc[date, 'action_reason'] = 'LONG_21 entry: EMA20 > EMA120, EMA120 < price < avg(EMA20,EMA120)'
            
            # Record current state
            signals_df.loc[date, 'position_size'] = self.current_position_size
            signals_df.loc[date, 'path'] = self.path
            signals_df.loc[date, 'scale_steps'] = self.scale_steps
            signals_df.loc[date, 'short_stop_level'] = self.short_stop_level if self.short_stop_level else np.nan
            
            # Store current values as previous for next iteration
            prev_ema_5 = ema_5
            prev_ema_20 = ema_20
            prev_ema_120 = ema_120
            prev_close = current_price
        
        return signals_df
    
    def get_strategy_summary(self, signals_df: pd.DataFrame) -> dict:
        """Get summary statistics of the strategy performance"""
        total_trades = len(signals_df[signals_df['signal'] != 0])
        buy_signals = len(signals_df[signals_df['signal'] == 1])
        sell_signals = len(signals_df[signals_df['signal'] == -1])
        
        # Count different types of actions
        action_counts = signals_df['action_reason'].value_counts().to_dict()
        
        # Count by instrument
        tqqq_trades = len(signals_df[(signals_df['signal'] != 0) & (signals_df['instrument'] == 'TQQQ')])
        sqqq_trades = len(signals_df[(signals_df['signal'] != 0) & (signals_df['instrument'] == 'SQQQ')])
        
        max_position = signals_df['position_size'].max()
        avg_position = signals_df['position_size'].mean()
        
        # Path statistics
        path_counts = signals_df['path'].value_counts().to_dict()
        
        return {
            'total_trades': total_trades,
            'buy_signals': buy_signals,
            'sell_signals': sell_signals,
            'tqqq_trades': tqqq_trades,
            'sqqq_trades': sqqq_trades,
            'max_position_size': max_position,
            'avg_position_size': avg_position,
            'action_breakdown': action_counts,
            'path_distribution': path_counts
        }
