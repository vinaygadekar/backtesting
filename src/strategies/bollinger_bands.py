"""
Bollinger Bands trading strategy implementation with position scaling and trend following.
"""

import pandas as pd
import numpy as np
from .base_strategy import BaseStrategy
import logging

logger = logging.getLogger(__name__)


class BollingerBandsStrategy(BaseStrategy):
    """
    Bollinger Bands strategy with dynamic position sizing and trend following.
    
    Strategy Logic:
    - Only long positions when basis line is trending upward
    - Initial position: 25% of account when price > basis and trending up
    - Scale positions: 20% of remaining balance daily while price between basis and upper band
    - Partial exit: 50% of position when price closes above upper band
    - Stop loss: Close ALL positions when price closes 2% below basis line
    """
    
    def __init__(self, 
                 bb_period: int = 20,
                 bb_std: float = 2.0,
                 initial_position_pct: float = 0.25,
                 scaling_position_pct: float = 0.20,
                 stop_loss_pct: float = 0.02,
                 trend_lookback: int = 3,
                 partial_exit_pct: float = 0.50,
                 initial_cash: float = 10000.0,
                 **kwargs):
        """
        Initialize Bollinger Bands strategy.
        
        Args:
            bb_period: Bollinger Bands period (default: 20)
            bb_std: Standard deviations for bands (default: 2.0)
            initial_position_pct: Initial position size as % of account (default: 0.25)
            scaling_position_pct: Scaling position size as % of remaining cash (default: 0.20)
            stop_loss_pct: Stop loss % below basis line (default: 0.02)
            trend_lookback: Periods to determine trend direction (default: 3)
            partial_exit_pct: % of position to exit at upper band (default: 0.50)
            initial_cash: Starting account balance (default: 10000.0)
            **kwargs: Additional parameters
        """
        parameters = {
            'bb_period': bb_period,
            'bb_std': bb_std,
            'initial_position_pct': initial_position_pct,
            'scaling_position_pct': scaling_position_pct,
            'stop_loss_pct': stop_loss_pct,
            'trend_lookback': trend_lookback,
            'partial_exit_pct': partial_exit_pct,
            'initial_cash': initial_cash,
            **kwargs
        }
        super().__init__('BollingerBands', parameters)
    
    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare data by adding Bollinger Bands and trend indicators.
        
        Args:
            data: Raw OHLCV data
            
        Returns:
            Data with added indicators
        """
        df = data.copy()
        bb_period = self.get_parameter('bb_period', 20)
        bb_std = self.get_parameter('bb_std', 2.0)
        trend_lookback = self.get_parameter('trend_lookback', 3)
        
        # Calculate Bollinger Bands
        df['basis'] = df['close'].rolling(window=bb_period).mean()
        df['bb_std'] = df['close'].rolling(window=bb_period).std()
        df['upper_band'] = df['basis'] + (df['bb_std'] * bb_std)
        df['lower_band'] = df['basis'] - (df['bb_std'] * bb_std)
        
        # Calculate trend direction (basis line slope)
        df['basis_slope'] = df['basis'].diff(trend_lookback) / trend_lookback
        df['is_uptrend'] = df['basis_slope'] > 0
        
        # Price position relative to bands
        df['price_vs_basis'] = df['close'] - df['basis']
        df['price_vs_upper'] = df['close'] - df['upper_band']
        
        # Stop loss level (2% below basis)
        stop_loss_pct = self.get_parameter('stop_loss_pct', 0.02)
        df['stop_loss_level'] = df['basis'] * (1 - stop_loss_pct)
        
        return df
    
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """
        Generate trading signals with position management.
        
        Args:
            data: Prepared data with indicators
            
        Returns:
            Series with detailed trading signals and position information
        """
        # Initialize tracking variables
        initial_cash = self.get_parameter('initial_cash', 10000.0)
        initial_position_pct = self.get_parameter('initial_position_pct', 0.25)
        scaling_position_pct = self.get_parameter('scaling_position_pct', 0.20)
        partial_exit_pct = self.get_parameter('partial_exit_pct', 0.50)
        
        # Create result DataFrame to track everything
        result = data.copy()
        result['signal'] = 0  # Trading signal
        result['position_shares'] = 0.0  # Current position in shares
        result['cash_balance'] = initial_cash  # Current cash balance
        result['account_value'] = initial_cash  # Total account value
        result['trade_type'] = ''  # Type of trade
        result['trade_amount'] = 0.0  # Amount of trade
        
        # State tracking
        current_shares = 0.0
        current_cash = initial_cash
        
        for i in range(len(result)):
            if i == 0:
                continue  # Skip first row (no previous data)
            
            current_row = result.iloc[i]
            prev_row = result.iloc[i-1]
            
            price = current_row['close']
            basis = current_row['basis']
            upper_band = current_row['upper_band']
            stop_loss_level = current_row['stop_loss_level']
            is_uptrend = current_row['is_uptrend']
            
            # Skip if we don't have valid indicators yet
            if pd.isna(basis) or pd.isna(upper_band) or pd.isna(is_uptrend):
                result.iloc[i, result.columns.get_loc('position_shares')] = current_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = current_cash
                result.iloc[i, result.columns.get_loc('account_value')] = current_cash + (current_shares * price)
                continue
            
            # Calculate current account value
            account_value = current_cash + (current_shares * price)
            
            # Check exit conditions first
            trade_executed = False
            
            # 1. Stop Loss: Close ALL positions if price closes 2% below basis
            if current_shares > 0 and price <= stop_loss_level:
                # Sell all shares
                trade_value = current_shares * price
                current_cash += trade_value
                
                result.iloc[i, result.columns.get_loc('signal')] = -1
                result.iloc[i, result.columns.get_loc('trade_type')] = 'STOP_LOSS'
                result.iloc[i, result.columns.get_loc('trade_amount')] = current_shares
                
                logger.info(f"Stop loss triggered at {price:.2f}, sold {current_shares:.2f} shares")
                current_shares = 0.0
                trade_executed = True
            
            # 2. Partial Exit: Sell 50% if price closes above upper band
            elif current_shares > 0 and price > upper_band:
                # Sell 50% of position
                shares_to_sell = current_shares * partial_exit_pct
                trade_value = shares_to_sell * price
                current_cash += trade_value
                current_shares -= shares_to_sell
                
                result.iloc[i, result.columns.get_loc('signal')] = -1
                result.iloc[i, result.columns.get_loc('trade_type')] = 'PARTIAL_EXIT'
                result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_sell
                
                logger.info(f"Partial exit at {price:.2f}, sold {shares_to_sell:.2f} shares")
                trade_executed = True
            
            # Check entry conditions if no exit was triggered
            if not trade_executed and is_uptrend:
                # 3. Initial Entry: 25% position if no current position and price > basis
                if current_shares == 0 and price > basis:
                    # Open initial position
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if current_cash >= position_value:
                        current_cash -= position_value
                        current_shares += shares_to_buy
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'INITIAL_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Initial entry at {price:.2f}, bought {shares_to_buy:.2f} shares")
                
                # 4. Scale In: 20% of remaining cash if have position and price between basis and upper band
                elif current_shares > 0 and basis < price < upper_band and current_cash > 0:
                    # Add to position
                    position_value = current_cash * scaling_position_pct
                    shares_to_buy = position_value / price
                    
                    if current_cash >= position_value:
                        current_cash -= position_value
                        current_shares += shares_to_buy
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SCALE_IN'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                        
                        logger.info(f"Scale in at {price:.2f}, bought {shares_to_buy:.2f} shares")
            
            # Update position tracking
            result.iloc[i, result.columns.get_loc('position_shares')] = current_shares
            result.iloc[i, result.columns.get_loc('cash_balance')] = current_cash
            result.iloc[i, result.columns.get_loc('account_value')] = current_cash + (current_shares * price)
        
        # Return just the signal column for compatibility with base class
        return result['signal']
    
    def run(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Run the complete strategy pipeline with detailed tracking.
        
        Args:
            data: Input OHLCV data
            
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
        # Re-run generate_signals to get the full result DataFrame
        result = self._generate_detailed_signals(prepared_data)
        
        logger.info(f"Strategy '{self.name}' executed successfully")
        return result
    
    def _generate_detailed_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate detailed signals with full position tracking (internal method).
        """
        # This is essentially the same as generate_signals but returns the full DataFrame
        initial_cash = self.get_parameter('initial_cash', 10000.0)
        initial_position_pct = self.get_parameter('initial_position_pct', 0.25)
        scaling_position_pct = self.get_parameter('scaling_position_pct', 0.20)
        partial_exit_pct = self.get_parameter('partial_exit_pct', 0.50)
        
        result = data.copy()
        result['signal'] = 0
        result['position_shares'] = 0.0
        result['cash_balance'] = initial_cash
        result['account_value'] = initial_cash
        result['trade_type'] = ''
        result['trade_amount'] = 0.0
        result['pnl'] = 0.0
        result['cumulative_pnl'] = 0.0
        
        current_shares = 0.0
        current_cash = initial_cash
        total_pnl = 0.0
        
        for i in range(len(result)):
            if i == 0:
                result.iloc[i, result.columns.get_loc('account_value')] = initial_cash
                continue
            
            current_row = result.iloc[i]
            price = current_row['close']
            basis = current_row['basis']
            upper_band = current_row['upper_band']
            stop_loss_level = current_row['stop_loss_level']
            is_uptrend = current_row['is_uptrend']
            
            if pd.isna(basis) or pd.isna(upper_band) or pd.isna(is_uptrend):
                result.iloc[i, result.columns.get_loc('position_shares')] = current_shares
                result.iloc[i, result.columns.get_loc('cash_balance')] = current_cash
                result.iloc[i, result.columns.get_loc('account_value')] = current_cash + (current_shares * price)
                result.iloc[i, result.columns.get_loc('cumulative_pnl')] = total_pnl
                continue
            
            account_value = current_cash + (current_shares * price)
            trade_executed = False
            daily_pnl = 0.0
            
            # Exit conditions
            if current_shares > 0 and price <= stop_loss_level:
                trade_value = current_shares * price
                daily_pnl = trade_value - (current_shares * result.iloc[i-1]['close'])
                current_cash += trade_value
                total_pnl += daily_pnl
                
                result.iloc[i, result.columns.get_loc('signal')] = -1
                result.iloc[i, result.columns.get_loc('trade_type')] = 'STOP_LOSS'
                result.iloc[i, result.columns.get_loc('trade_amount')] = current_shares
                result.iloc[i, result.columns.get_loc('pnl')] = daily_pnl
                
                current_shares = 0.0
                trade_executed = True
                
            elif current_shares > 0 and price > upper_band:
                shares_to_sell = current_shares * partial_exit_pct
                trade_value = shares_to_sell * price
                daily_pnl = trade_value - (shares_to_sell * result.iloc[i-1]['close'])
                current_cash += trade_value
                current_shares -= shares_to_sell
                total_pnl += daily_pnl
                
                result.iloc[i, result.columns.get_loc('signal')] = -1
                result.iloc[i, result.columns.get_loc('trade_type')] = 'PARTIAL_EXIT'
                result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_sell
                result.iloc[i, result.columns.get_loc('pnl')] = daily_pnl
                
                trade_executed = True
            
            # Entry conditions
            if not trade_executed and is_uptrend:
                if current_shares == 0 and price > basis:
                    position_value = account_value * initial_position_pct
                    shares_to_buy = position_value / price
                    
                    if current_cash >= position_value:
                        current_cash -= position_value
                        current_shares += shares_to_buy
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'INITIAL_ENTRY'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
                
                elif current_shares > 0 and basis < price < upper_band and current_cash > 0:
                    position_value = current_cash * scaling_position_pct
                    shares_to_buy = position_value / price
                    
                    if current_cash >= position_value:
                        current_cash -= position_value
                        current_shares += shares_to_buy
                        
                        result.iloc[i, result.columns.get_loc('signal')] = 1
                        result.iloc[i, result.columns.get_loc('trade_type')] = 'SCALE_IN'
                        result.iloc[i, result.columns.get_loc('trade_amount')] = shares_to_buy
            
            # Update tracking
            result.iloc[i, result.columns.get_loc('position_shares')] = current_shares
            result.iloc[i, result.columns.get_loc('cash_balance')] = current_cash
            result.iloc[i, result.columns.get_loc('account_value')] = current_cash + (current_shares * price)
            result.iloc[i, result.columns.get_loc('cumulative_pnl')] = total_pnl
        
        return result
    
    def get_strategy_metrics(self, data: pd.DataFrame) -> dict:
        """
        Calculate comprehensive strategy metrics including buy & hold comparison.
        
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
        if 'position_shares' in data.columns:
            max_position = data['position_shares'].max()
            avg_position = data[data['position_shares'] > 0]['position_shares'].mean()
            days_invested = (data['position_shares'] > 0).sum()
            investment_ratio = days_invested / len(data)
            
            metrics['max_position_shares'] = max_position
            metrics['avg_position_shares'] = avg_position if not pd.isna(avg_position) else 0
            metrics['days_invested'] = days_invested
            metrics['investment_ratio'] = investment_ratio
        
        # Bollinger Bands specific metrics
        if all(col in data.columns for col in ['close', 'basis', 'upper_band', 'lower_band']):
            valid_data = data.dropna(subset=['basis', 'upper_band', 'lower_band'])
            
            if len(valid_data) > 0:
                above_upper = (valid_data['close'] > valid_data['upper_band']).sum()
                below_lower = (valid_data['close'] < valid_data['lower_band']).sum()
                between_bands = len(valid_data) - above_upper - below_lower
                
                metrics['days_above_upper_band'] = above_upper
                metrics['days_below_lower_band'] = below_lower
                metrics['days_between_bands'] = between_bands
                metrics['pct_above_upper'] = above_upper / len(valid_data)
                metrics['pct_below_lower'] = below_lower / len(valid_data)
                metrics['pct_between_bands'] = between_bands / len(valid_data)
                
                if 'is_uptrend' in data.columns:
                    uptrend_days = valid_data['is_uptrend'].sum()
                    metrics['uptrend_days'] = uptrend_days
                    metrics['uptrend_ratio'] = uptrend_days / len(valid_data)
        
        return metrics
