"""
50-200 EMA with Bollinger Bands Simple Strategy Implementation.

This strategy trades QQQ data using TQQQ for long positions and SQQQ for short positions.
Uses 50 EMA, 200 EMA, and Bollinger Bands with specific entry, scaling, and exit rules.
"""

import pandas as pd
import numpy as np
import sys
import os
import logging

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, project_root)

from src.strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)


class EMA50_200_BBSimpleStrategy(BaseStrategy):
    """
    50-200 EMA with Bollinger Bands Simple Strategy.
    
    Strategy Logic:
    - Uses QQQ data for calculations
    - Long positions: trade with TQQQ
    - Short positions: trade with SQQQ
    - 50 EMA and 200 EMA for trend direction
    - Bollinger Bands for entry/exit signals
    - Position scaling with specific rules
    - Only one action per day allowed
    """
    
    def __init__(self, 
                 ema_short: int = 50,
                 ema_long: int = 200,
                 bb_period: int = 20,
                 bb_std: float = 2.0,
                 initial_position_pct: float = 0.25,
                 scaling_position_pct: float = 0.20,
                 max_scales: int = 3,
                 tolerance: float = 1e-8,
                 short_entry_buffer_pct: float = 0.03,
                 initial_cash: float = 10000.0,
                 **kwargs):
        """
        Initialize 50-200 EMA BB Simple strategy.
        
        Args:
            ema_short: Short EMA period (default: 50)
            ema_long: Long EMA period (default: 200)
            bb_period: Bollinger Bands period (default: 20)
            bb_std: Standard deviations for bands (default: 2.0)
            initial_position_pct: Initial position size as % of account (default: 0.25)
            scaling_position_pct: Scaling position size as % of remaining cash (default: 0.20)
            max_scales: Maximum number of scaling additions (default: 3)
            tolerance: EMA equality tolerance (default: 1e-8)
            short_entry_buffer_pct: Buffer % below upper BB for short entry (default: 0.03)
            initial_cash: Starting account balance (default: 10000.0)
            **kwargs: Additional parameters
        """
        parameters = {
            'ema_short': ema_short,
            'ema_long': ema_long,
            'bb_period': bb_period,
            'bb_std': bb_std,
            'initial_position_pct': initial_position_pct,
            'scaling_position_pct': scaling_position_pct,
            'max_scales': max_scales,
            'tolerance': tolerance,
            'short_entry_buffer_pct': short_entry_buffer_pct,
            'initial_cash': initial_cash,
            **kwargs
        }
        super().__init__('EMA50_200_BBSimple', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding EMAs and Bollinger Bands.
        
        Args:
            data: Raw OHLCV data (QQQ)
            
        Returns:
            Data with added indicators
        """
        df = data.copy()
        ema_short = self.get_parameter('ema_short', 50)
        ema_long = self.get_parameter('ema_long', 200)
        bb_period = self.get_parameter('bb_period', 20)
        bb_std = self.get_parameter('bb_std', 2.0)
        tolerance = self.get_parameter('tolerance', 1e-8)
        short_entry_buffer_pct = self.get_parameter('short_entry_buffer_pct', 0.03)
        
        # Calculate EMAs
        df['ema_50'] = df['close'].ewm(span=ema_short).mean()
        df['ema_200'] = df['close'].ewm(span=ema_long).mean()
        
        # Calculate Bollinger Bands
        df['bb_basis'] = df['close'].rolling(window=bb_period).mean()
        df['bb_std'] = df['close'].rolling(window=bb_period).std()
        df['bb_upper'] = df['bb_basis'] + (df['bb_std'] * bb_std)
        df['bb_lower'] = df['bb_basis'] - (df['bb_std'] * bb_std)
        
        # EMA trend signals
        df['ema_diff'] = df['ema_50'] - df['ema_200']
        df['ema_equal'] = abs(df['ema_diff']) <= tolerance
        df['ema_50_above_200'] = df['ema_50'] > df['ema_200']
        df['ema_50_below_200'] = df['ema_50'] < df['ema_200']
        
        # Short entry condition: price > (upper BB - 3% of price)
        df['short_entry_threshold'] = df['bb_upper'] - (df['close'] * short_entry_buffer_pct)
        df['short_entry_condition'] = df['close'] > df['short_entry_threshold']
        
        return df
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals with position management.
        
        Args:
            data: Prepared data with indicators
            
        Returns:
            Series with detailed trading signals
        """
        # Initialize tracking variables
        initial_cash = self.get_parameter('initial_cash', 10000.0)
        initial_position_pct = self.get_parameter('initial_position_pct', 0.25)
        scaling_position_pct = self.get_parameter('scaling_position_pct', 0.20)
        max_scales = self.get_parameter('max_scales', 3)
        
        # Create result DataFrame to track everything
        result = data.copy()
        result['signal'] = 0  # Trading signal
        result['long_shares'] = 0.0  # TQQQ shares
        result['short_shares'] = 0.0  # SQQQ shares
        result['cash_balance'] = initial_cash
        result['account_value'] = initial_cash
        result['trade_type'] = ''
        result['trade_amount'] = 0.0
        result['scales_used'] = 0  # Track number of scales used
        result['position_type'] = 'NONE'  # LONG, SHORT, or NONE
        
        # State tracking
        long_shares = 0.0
        short_shares = 0.0
        cash_balance = initial_cash
        scales_used = 0
        position_type = 'NONE'
        
        for i in range(len(result)):
            if i == 0:
                continue  # Skip first row
            
            current_row = result.iloc[i]
            price = current_row['close']  # QQQ price for calculations
            high = current_row['high']
            
            ema_50 = current_row['ema_50']
            ema_200 = current_row['ema_200']
            bb_upper = current_row['bb_upper']
            bb_lower = current_row['bb_lower']
            
            ema_equal = current_row['ema_equal']
            ema_50_above_200 = current_row['ema_50_above_200']
            ema_50_below_200 = current_row['ema_50_below_200']
            short_entry_condition = current_row['short_entry_condition']
            
            # Skip if we don't have valid indicators yet
            if pd.isna(ema_50) or pd.isna(ema_200) or pd.isna(bb_upper) or pd.isna(bb_lower):
                result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
                result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
                result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
                result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
                result.iloc[i, result.columns.get_loc('position_type')] = position_type
                continue
            
            # Skip if EMAs are equal (no signal)
            if ema_equal:
                result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
                result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
                result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
                result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
                result.iloc[i, result.columns.get_loc('position_type')] = position_type
                continue
            
            # Calculate current account value
            account_value = cash_balance + (long_shares * price) + (short_shares * price)
            trade_executed = False
            
            # === LONG POSITION LOGIC ===
            if position_type == 'LONG':
                # Stop Loss: If 50 EMA <= 200 EMA, close all long positions
                if not ema_50_above_200:
                    # Close all long positions
                    if long_shares > 0:
                        trade_value = long_shares * price
                        cash_balance += trade_value
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_STOP_LOSS'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = long_shares
                        
                        logger.info(f"Long stop loss at {price:.2f}, sold {long_shares:.2f} TQQQ shares")
                        long_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                # Take Profit: If high or close above upper BB, sell 50% of position
                elif not trade_executed and (high > bb_upper or price > bb_upper):
                    if long_shares > 0:
                        shares_to_sell = long_shares * 0.5
                        trade_value = shares_to_sell * price
                        cash_balance += trade_value
                        long_shares -= shares_to_sell
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_TAKE_PROFIT'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_sell
                        
                        logger.info(f"Long take profit at {price:.2f}, sold {shares_to_sell:.2f} TQQQ shares")
                        trade_executed = True
                
                # Scaling: If price below upper BB and haven't used all scales
                elif not trade_executed and price < bb_upper and scales_used < max_scales and cash_balance > 0:
                    scale_value = cash_balance * scaling_position_pct
                    shares_to_buy = scale_value / price
                    
                    if cash_balance >= scale_value:
                        cash_balance -= scale_value
                        long_shares += shares_to_buy
                        scales_used += 1
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_SCALE'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Long scale at {price:.2f}, bought {shares_to_buy:.2f} TQQQ shares (scale {scales_used})")
                        trade_executed = True
            
            # === SHORT POSITION LOGIC ===
            elif position_type == 'SHORT':
                # Stop Loss: If 50 EMA > 200 EMA, exit all short positions
                if ema_50_above_200:
                    if short_shares > 0:
                        trade_value = short_shares * price
                        cash_balance += trade_value
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_STOP_LOSS'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = short_shares
                        
                        logger.info(f"Short stop loss at {price:.2f}, closed {short_shares:.2f} SQQQ shares")
                        short_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                # Take Profit: If high or close below lower BB, close 100% of short position
                elif not trade_executed and (high < bb_lower or price < bb_lower):
                    if short_shares > 0:
                        trade_value = short_shares * price
                        cash_balance += trade_value
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_TAKE_PROFIT'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = short_shares
                        
                        logger.info(f"Short take profit at {price:.2f}, closed {short_shares:.2f} SQQQ shares")
                        short_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                # Scaling: If price above lower BB and haven't used all scales
                elif not trade_executed and price > bb_lower and scales_used < max_scales and cash_balance > 0:
                    scale_value = cash_balance * scaling_position_pct
                    shares_to_buy = scale_value / price
                    
                    if cash_balance >= scale_value:
                        cash_balance -= scale_value
                        short_shares += shares_to_buy
                        scales_used += 1
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_SCALE'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Short scale at {price:.2f}, bought {shares_to_buy:.2f} SQQQ shares (scale {scales_used})")
                        trade_executed = True
            
            # === ENTRY LOGIC (when no position) ===
            elif position_type == 'NONE' and not trade_executed:
                # Long Entry: If 50 EMA > 200 EMA, open long position (25% of account)
                if ema_50_above_200:
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if cash_balance >= position_value:
                        cash_balance -= position_value
                        long_shares += shares_to_buy
                        position_type = 'LONG'
                        scales_used = 0
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Long entry at {price:.2f}, bought {shares_to_buy:.2f} TQQQ shares")
                        trade_executed = True
                
                # Short Entry: If 50 EMA < 200 EMA and price > (upper BB - 3%), open short position (25% of account)
                elif ema_50_below_200 and short_entry_condition:
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if cash_balance >= position_value:
                        cash_balance -= position_value
                        short_shares += shares_to_buy
                        position_type = 'SHORT'
                        scales_used = 0
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Short entry at {price:.2f}, bought {shares_to_buy:.2f} SQQQ shares")
                        trade_executed = True
            
            # Update position tracking
            result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
            result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
            result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
            result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
            result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
            result.iloc[i, result.columns.get_loc('position_type')] = position_type
        
        # Return just the signal column for compatibility with base class
        return result['signal']
    
    def run(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Run the complete strategy pipeline with detailed tracking.
        
        Args:
            data: Input OHLCV data (QQQ)
            
        Returns:
            DataFrame with signals, positions, and account tracking
        """
        if not self.validate_data(data):
            raise ValueError("Invalid input data")
        
        # Prepare data (add indicators)
        prepared_data = self.prepare_data(data)
        
        # Generate signals (this also populates position tracking)
        signals = self.generate_signals(prepared_data)
        
        # Store results
        self.data = prepared_data
        self.signals = signals
        
        # Return the full result with all tracking information
        result = self._generate_detailed_signals(prepared_data)
        
        logger.info(f"Strategy '{self.name}' executed successfully")
        return result
    
    def _generate_detailed_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate detailed signals with full position tracking (internal method).
        """
        # This replicates the generate_signals logic but returns the full DataFrame
        initial_cash = self.get_parameter('initial_cash', 10000.0)
        initial_position_pct = self.get_parameter('initial_position_pct', 0.25)
        scaling_position_pct = self.get_parameter('scaling_position_pct', 0.20)
        max_scales = self.get_parameter('max_scales', 3)
        
        result = data.copy()
        result['signal'] = 0
        result['long_shares'] = 0.0
        result['short_shares'] = 0.0
        result['cash_balance'] = initial_cash
        result['account_value'] = initial_cash
        result['trade_type'] = ''
        result['trade_amount'] = 0.0
        result['scales_used'] = 0
        result['position_type'] = 'NONE'
        result['pnl'] = 0.0
        result['cumulative_pnl'] = 0.0
        
        long_shares = 0.0
        short_shares = 0.0
        cash_balance = initial_cash
        scales_used = 0
        position_type = 'NONE'
        total_pnl = 0.0
        
        for i in range(len(result)):
            if i == 0:
                result.iloc[i, result.columns.get_loc('account_value')] = initial_cash
                continue
            
            current_row = result.iloc[i]
            prev_row = result.iloc[i-1]
            price = current_row['close']
            high = current_row['high']
            
            ema_50 = current_row['ema_50']
            ema_200 = current_row['ema_200']
            bb_upper = current_row['bb_upper']
            bb_lower = current_row['bb_lower']
            
            ema_equal = current_row['ema_equal']
            ema_50_above_200 = current_row['ema_50_above_200']
            ema_50_below_200 = current_row['ema_50_below_200']
            short_entry_condition = current_row['short_entry_condition']
            
            if pd.isna(ema_50) or pd.isna(ema_200) or pd.isna(bb_upper) or pd.isna(bb_lower):
                result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
                result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
                result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
                result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
                result.iloc[i, result.columns.get_loc('position_type')] = position_type
                result.iloc[i, result.columns.get_loc('cumulative_pnl')] = total_pnl
                continue
            
            if ema_equal:
                result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
                result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
                result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
                result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
                result.iloc[i, result.columns.get_loc('position_type')] = position_type
                result.iloc[i, result.columns.get_loc('cumulative_pnl')] = total_pnl
                continue
            
            account_value = cash_balance + (long_shares * price) + (short_shares * price)
            trade_executed = False
            daily_pnl = 0.0
            
            # Calculate unrealized P&L from price changes
            if long_shares > 0:
                daily_pnl += long_shares * (price - prev_row['close'])
            if short_shares > 0:
                # For short positions, profit when price goes down
                daily_pnl += short_shares * (prev_row['close'] - price)
            
            # Long position logic (same as generate_signals)
            if position_type == 'LONG':
                if not ema_50_above_200:
                    if long_shares > 0:
                        trade_value = long_shares * price
                        realized_pnl = trade_value - (long_shares * prev_row['close'])
                        cash_balance += trade_value
                        total_pnl += realized_pnl
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_STOP_LOSS'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = long_shares
                        result.iloc[i, result.columns.get_loc('pnl')] = realized_pnl
                        
                        long_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                elif not trade_executed and (high > bb_upper or price > bb_upper):
                    if long_shares > 0:
                        shares_to_sell = long_shares * 0.5
                        trade_value = shares_to_sell * price
                        realized_pnl = trade_value - (shares_to_sell * prev_row['close'])
                        cash_balance += trade_value
                        long_shares -= shares_to_sell
                        total_pnl += realized_pnl
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_TAKE_PROFIT'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_sell
                        result.iloc[i, result.columns.get_loc('pnl')] = realized_pnl
                        
                        trade_executed = True
                
                elif not trade_executed and price < bb_upper and scales_used < max_scales and cash_balance > 0:
                    scale_value = cash_balance * scaling_position_pct
                    shares_to_buy = scale_value / price
                    
                    if cash_balance >= scale_value:
                        cash_balance -= scale_value
                        long_shares += shares_to_buy
                        scales_used += 1
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_SCALE'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        trade_executed = True
            
            # Short position logic (same as generate_signals)
            elif position_type == 'SHORT':
                if ema_50_above_200:
                    if short_shares > 0:
                        trade_value = short_shares * price
                        realized_pnl = short_shares * (prev_row['close'] - price)
                        cash_balance += trade_value
                        total_pnl += realized_pnl
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_STOP_LOSS'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = short_shares
                        result.iloc[i, result.columns.get_loc('pnl')] = realized_pnl
                        
                        short_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                elif not trade_executed and (high < bb_lower or price < bb_lower):
                    if short_shares > 0:
                        trade_value = short_shares * price
                        realized_pnl = short_shares * (prev_row['close'] - price)
                        cash_balance += trade_value
                        total_pnl += realized_pnl
                        
                        result.iloc[i, result.columns.get_loc('signal')] = -1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_TAKE_PROFIT'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = short_shares
                        result.iloc[i, result.columns.get_loc('pnl')] = realized_pnl
                        
                        short_shares = 0.0
                        scales_used = 0
                        position_type = 'NONE'
                        trade_executed = True
                
                elif not trade_executed and price > bb_lower and scales_used < max_scales and cash_balance > 0:
                    scale_value = cash_balance * scaling_position_pct
                    shares_to_buy = scale_value / price
                    
                    if cash_balance >= scale_value:
                        cash_balance -= scale_value
                        short_shares += shares_to_buy
                        scales_used += 1
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_SCALE'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        trade_executed = True
            
            # Entry logic (same as generate_signals)
            elif position_type == 'NONE' and not trade_executed:
                if ema_50_above_200:
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if cash_balance >= position_value:
                        cash_balance -= position_value
                        long_shares += shares_to_buy
                        position_type = 'LONG'
                        scales_used = 0
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'LONG_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        trade_executed = True
                
                elif ema_50_below_200 and short_entry_condition:
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if cash_balance >= position_value:
                        cash_balance -= position_value
                        short_shares += shares_to_buy
                        position_type = 'SHORT'
                        scales_used = 0
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SHORT_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        trade_executed = True
            
            # Update tracking
            result.iloc[i, result.columns.get_loc('long_shares')] = long_shares
            result.iloc[i, result.columns.get_loc('short_shares')] = short_shares
            result.iloc[i, result.columns.get_loc('cash_balance')] = cash_balance
            result.iloc[i, result.columns.get_loc('account_value')] = cash_balance + (long_shares * price) + (short_shares * price)
            result.iloc[i, result.columns.get_loc('scales_used')] = scales_used
            result.iloc[i, result.columns.get_loc('position_type')] = position_type
            result.iloc[i, result.columns.get_loc('cumulative_pnl')] = total_pnl
        
        return result
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate comprehensive strategy metrics for the 50-200 EMA BB strategy.
        
        Args:
            data: Data with signals and position tracking
            
        Returns:
            Dictionary of strategy metrics
        """
        metrics = {}
        
        # Basic performance metrics
        if 'account_value' in data.columns:
            initial_value = self.get_parameter('initial_cash', 10000.0)
            final_value = data['account_value'].iloc[-1]
            total_return = (final_value - initial_value) / initial_value
            
            metrics['total_return'] = total_return
            metrics['final_account_value'] = final_value
            metrics['initial_account_value'] = initial_value
            
            # Calculate buy and hold comparison
            if 'close' in data.columns:
                buy_hold_return = (data['close'].iloc[-1] - data['close'].iloc[0]) / data['close'].iloc[0]
                buy_hold_final_value = initial_value * (1 + buy_hold_return)
                
                metrics['buy_hold_return'] = buy_hold_return
                metrics['buy_hold_final_value'] = buy_hold_final_value
                metrics['strategy_vs_buy_hold'] = total_return - buy_hold_return
                metrics['outperformance_ratio'] = total_return / buy_hold_return if buy_hold_return != 0 else 0
        
        # Risk metrics
        if 'account_value' in data.columns:
            account_values = data['account_value'].dropna()
            if len(account_values) > 1:
                # Daily returns
                daily_returns = account_values.pct_change().dropna()
                
                # Maximum drawdown
                peak = account_values.expanding().max()
                drawdown = (account_values - peak) / peak
                max_drawdown = drawdown.min()
                
                # Volatility (annualized)
                volatility = daily_returns.std() * np.sqrt(252)
                
                # Sharpe ratio (assuming 0% risk-free rate)
                annualized_return = total_return * (252 / len(daily_returns))
                sharpe_ratio = annualized_return / volatility if volatility > 0 else 0
                
                # Calmar ratio (return / max drawdown)
                calmar_ratio = abs(annualized_return / max_drawdown) if max_drawdown < 0 else 0
                
                metrics['max_drawdown'] = max_drawdown
                metrics['volatility_annualized'] = volatility
                metrics['sharpe_ratio'] = sharpe_ratio
                metrics['calmar_ratio'] = calmar_ratio
                
                # Win rate and profit factor
                positive_returns = daily_returns[daily_returns > 0]
                negative_returns = daily_returns[daily_returns < 0]
                
                if len(daily_returns) > 0:
                    win_rate = len(positive_returns) / len(daily_returns)
                    metrics['win_rate'] = win_rate
                
                if len(positive_returns) > 0 and len(negative_returns) > 0:
                    avg_win = positive_returns.mean()
                    avg_loss = abs(negative_returns.mean())
                    profit_factor = avg_win / avg_loss
                    metrics['profit_factor'] = profit_factor
        
        # Trading activity metrics
        if 'signal' in data.columns:
            entry_signals = (data['signal'] == 1).sum()
            exit_signals = (data['signal'] == -1).sum()
            
            metrics['total_entries'] = entry_signals
            metrics['total_exits'] = exit_signals
            
            # Trade type breakdown
            if 'trade_type' in data.columns:
                trade_types = data[data['trade_type'] != '']['trade_type'].value_counts().to_dict()
                metrics['trade_breakdown'] = trade_types
        
        # Position analysis
        if 'long_shares' in data.columns and 'short_shares' in data.columns:
            max_long_position = data['long_shares'].max()
            max_short_position = data['short_shares'].max()
            avg_long_position = data[data['long_shares'] > 0]['long_shares'].mean()
            avg_short_position = data[data['short_shares'] > 0]['short_shares'].mean()
            
            long_days = (data['long_shares'] > 0).sum()
            short_days = (data['short_shares'] > 0).sum()
            total_days = len(data)
            
            metrics['max_long_position'] = max_long_position
            metrics['max_short_position'] = max_short_position
            metrics['avg_long_position'] = avg_long_position if not pd.isna(avg_long_position) else 0
            metrics['avg_short_position'] = avg_short_position if not pd.isna(avg_short_position) else 0
            metrics['long_days'] = long_days
            metrics['short_days'] = short_days
            metrics['long_ratio'] = long_days / total_days
            metrics['short_ratio'] = short_days / total_days
        
        # EMA and Bollinger Bands specific metrics
        if all(col in data.columns for col in ['ema_50', 'ema_200', 'bb_upper', 'bb_lower', 'close']):
            valid_data = data.dropna(subset=['ema_50', 'ema_200', 'bb_upper', 'bb_lower'])
            
            if len(valid_data) > 0:
                # EMA trend analysis
                ema_50_above_200_days = (valid_data['ema_50'] > valid_data['ema_200']).sum()
                ema_50_below_200_days = (valid_data['ema_50'] < valid_data['ema_200']).sum()
                
                metrics['ema_50_above_200_days'] = ema_50_above_200_days
                metrics['ema_50_below_200_days'] = ema_50_below_200_days
                metrics['uptrend_ratio'] = ema_50_above_200_days / len(valid_data)
                metrics['downtrend_ratio'] = ema_50_below_200_days / len(valid_data)
                
                # Bollinger Bands analysis
                above_upper = (valid_data['close'] > valid_data['bb_upper']).sum()
                below_lower = (valid_data['close'] < valid_data['bb_lower']).sum()
                between_bands = len(valid_data) - above_upper - below_lower
                
                metrics['days_above_upper_bb'] = above_upper
                metrics['days_below_lower_bb'] = below_lower
                metrics['days_between_bb'] = between_bands
                metrics['pct_above_upper_bb'] = above_upper / len(valid_data)
                metrics['pct_below_lower_bb'] = below_lower / len(valid_data)
                metrics['pct_between_bb'] = between_bands / len(valid_data)
        
        # Scaling analysis
        if 'scales_used' in data.columns:
            max_scales = data['scales_used'].max()
            avg_scales = data[data['scales_used'] > 0]['scales_used'].mean()
            
            metrics['max_scales_used'] = max_scales
            metrics['avg_scales_used'] = avg_scales if not pd.isna(avg_scales) else 0
        
        return metrics
