"""
Backtest runner using VectorBT for high-performance backtesting.
"""

import pandas as pd
import numpy as np
import vectorbt as vbt
from typing import Dict, Any, Optional, Union
from ..strategies.base_strategy import BaseStrategy
from .backtest_results import BacktestResults
import logging

logger = logging.getLogger(__name__)


class BacktestRunner:
    """
    High-performance backtest runner using VectorBT.
    """
    
    def __init__(self, initial_cash: float = 10000, commission: float = 0.001):
        """
        Initialize backtest runner.
        
        Args:
            initial_cash: Initial cash amount
            commission: Commission rate (e.g., 0.001 = 0.1%)
        """
        self.initial_cash = initial_cash
        self.commission = commission
        self.results = None
        
    def run_backtest(
        self,
        strategy: BaseStrategy,
        data: pd.DataFrame,
        **kwargs
    ) -> BacktestResults:
        """
        Run backtest for a given strategy.
        
        Args:
            strategy: Strategy instance
            data: Price data
            **kwargs: Additional backtest parameters
            
        Returns:
            BacktestResults object with performance metrics
        """
        logger.info(f"Running backtest for strategy: {strategy.name}")
        
        # Run strategy to get signals
        strategy_data = strategy.run(data)
        signals = strategy_data['signal']
        prices = strategy_data['close']
        
        # Convert signals to entries and exits
        entries, exits = self._signals_to_entries_exits(signals)
        
        # Run VectorBT simulation
        portfolio = vbt.Portfolio.from_signals(
            prices,
            entries=entries,
            exits=exits,
            init_cash=kwargs.get('initial_cash', self.initial_cash),
            fees=kwargs.get('commission', self.commission),
            freq='D'  # Daily frequency
        )
        
        # Create results object
        results = BacktestResults(
            portfolio=portfolio,
            strategy=strategy,
            data=strategy_data,
            initial_cash=kwargs.get('initial_cash', self.initial_cash)
        )
        
        self.results = results
        logger.info(f"Backtest completed. Total return: {results.total_return:.2%}")
        
        return results
    
    def run_multiple_backtests(
        self,
        strategies: Dict[str, BaseStrategy],
        data: pd.DataFrame,
        **kwargs
    ) -> Dict[str, BacktestResults]:
        """
        Run backtests for multiple strategies.
        
        Args:
            strategies: Dictionary of strategy name -> strategy instance
            data: Price data
            **kwargs: Additional backtest parameters
            
        Returns:
            Dictionary of strategy name -> BacktestResults
        """
        results = {}
        
        for name, strategy in strategies.items():
            logger.info(f"Running backtest for {name}")
            try:
                results[name] = self.run_backtest(strategy, data, **kwargs)
            except Exception as e:
                logger.error(f"Error running backtest for {name}: {str(e)}")
                continue
        
        return results
    
    def run_parameter_optimization(
        self,
        strategy_class,
        data: pd.DataFrame,
        param_ranges: Dict[str, list],
        optimization_metric: str = 'sharpe_ratio',
        **kwargs
    ) -> Dict[str, Any]:
        """
        Run parameter optimization for a strategy.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Price data
            param_ranges: Dictionary of parameter name -> list of values to test
            optimization_metric: Metric to optimize ('sharpe_ratio', 'total_return', etc.)
            **kwargs: Additional backtest parameters
            
        Returns:
            Dictionary with optimization results
        """
        logger.info(f"Running parameter optimization for {strategy_class.__name__}")
        
        best_params = None
        best_score = float('-inf')
        all_results = []
        
        # Generate all parameter combinations
        param_combinations = self._generate_param_combinations(param_ranges)
        
        for params in param_combinations:
            try:
                # Create strategy with current parameters
                strategy = strategy_class(**params)
                
                # Run backtest
                results = self.run_backtest(strategy, data, **kwargs)
                
                # Get optimization metric
                score = getattr(results, optimization_metric)
                
                # Store results
                result_dict = {
                    'parameters': params,
                    'score': score,
                    'results': results
                }
                all_results.append(result_dict)
                
                # Update best if better
                if score > best_score:
                    best_score = score
                    best_params = params
                
                logger.debug(f"Params: {params}, Score: {score:.4f}")
                
            except Exception as e:
                logger.warning(f"Error with params {params}: {str(e)}")
                continue
        
        optimization_results = {
            'best_parameters': best_params,
            'best_score': best_score,
            'all_results': all_results,
            'optimization_metric': optimization_metric
        }
        
        logger.info(f"Optimization completed. Best {optimization_metric}: {best_score:.4f}")
        logger.info(f"Best parameters: {best_params}")
        
        return optimization_results
    
    def _signals_to_entries_exits(self, signals: pd.Series) -> tuple:
        """
        Convert trading signals to entry/exit signals for VectorBT.
        
        Args:
            signals: Series with 1 (buy), -1 (sell), 0 (hold)
            
        Returns:
            Tuple of (entries, exits) boolean series
        """
        entries = pd.Series(False, index=signals.index)
        exits = pd.Series(False, index=signals.index)
        
        position = 0  # 0: no position, 1: long, -1: short
        
        for i, signal in enumerate(signals):
            if signal == 1 and position <= 0:  # Buy signal
                entries.iloc[i] = True
                if position == -1:  # Close short position first
                    exits.iloc[i] = True
                position = 1
            elif signal == -1 and position >= 0:  # Sell signal
                exits.iloc[i] = True
                position = 0
        
        return entries, exits
    
    def _generate_param_combinations(self, param_ranges: Dict[str, list]) -> list:
        """
        Generate all combinations of parameters.
        
        Args:
            param_ranges: Dictionary of parameter name -> list of values
            
        Returns:
            List of parameter dictionaries
        """
        import itertools
        
        keys = list(param_ranges.keys())
        values = list(param_ranges.values())
        
        combinations = []
        for combination in itertools.product(*values):
            param_dict = dict(zip(keys, combination))
            combinations.append(param_dict)
        
        return combinations
    
    def run_walk_forward_analysis(
        self,
        strategy_class,
        data: pd.DataFrame,
        train_period: int = 252,  # 1 year
        test_period: int = 63,   # 3 months
        step_size: int = 21,     # 1 month
        param_ranges: Dict[str, list] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Run walk-forward analysis.
        
        Args:
            strategy_class: Strategy class to test
            data: Price data
            train_period: Training period length
            test_period: Testing period length
            step_size: Step size for rolling window
            param_ranges: Parameter ranges for optimization
            **kwargs: Additional backtest parameters
            
        Returns:
            Walk-forward analysis results
        """
        logger.info("Running walk-forward analysis")
        
        results = []
        start_idx = train_period
        
        while start_idx + test_period <= len(data):
            # Define train and test periods
            train_start = start_idx - train_period
            train_end = start_idx
            test_start = start_idx
            test_end = start_idx + test_period
            
            train_data = data.iloc[train_start:train_end]
            test_data = data.iloc[test_start:test_end]
            
            logger.info(f"Train: {train_data.index[0]} to {train_data.index[-1]}")
            logger.info(f"Test: {test_data.index[0]} to {test_data.index[-1]}")
            
            try:
                # Optimize on training data
                if param_ranges:
                    opt_results = self.run_parameter_optimization(
                        strategy_class, train_data, param_ranges, **kwargs
                    )
                    best_params = opt_results['best_parameters']
                else:
                    best_params = {}
                
                # Test on out-of-sample data
                strategy = strategy_class(**best_params)
                test_results = self.run_backtest(strategy, test_data, **kwargs)
                
                period_result = {
                    'train_period': (train_data.index[0], train_data.index[-1]),
                    'test_period': (test_data.index[0], test_data.index[-1]),
                    'best_parameters': best_params,
                    'test_results': test_results
                }
                results.append(period_result)
                
            except Exception as e:
                logger.error(f"Error in walk-forward period: {str(e)}")
                continue
            
            start_idx += step_size
        
        # Aggregate results
        total_returns = [r['test_results'].total_return for r in results]
        sharpe_ratios = [r['test_results'].sharpe_ratio for r in results]
        
        wfa_results = {
            'period_results': results,
            'avg_return': np.mean(total_returns),
            'avg_sharpe': np.mean(sharpe_ratios),
            'return_std': np.std(total_returns),
            'sharpe_std': np.std(sharpe_ratios),
            'num_periods': len(results)
        }
        
        logger.info(f"Walk-forward analysis completed. Avg return: {wfa_results['avg_return']:.2%}")
        
        return wfa_results
