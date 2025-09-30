"""
Main execution script for 5-20-120 EMA Strategy

This script loads the strategy configuration, fetches data, runs the strategy,
and generates performance analysis and visualizations.
"""

import sys
import os
import yaml
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import logging

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from strategy import EMA5_20_120Strategy
from src.data.data_loader import DataLoader
from src.backtests.backtest_runner import BacktestRunner
from src.analysis.performance_analyzer import PerformanceAnalyzer
# from src.analysis.visualization import Visualization  # Not needed for basic functionality

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_config(config_path: str = 'config.yaml') -> dict:
    """Load strategy configuration from YAML file"""
    # Try different paths for the config file
    possible_paths = [
        config_path,
        os.path.join(os.path.dirname(__file__), config_path),
        os.path.join('5-20-120ema', config_path)
    ]
    
    for path in possible_paths:
        try:
            with open(path, 'r') as file:
                config = yaml.safe_load(file)
            logger.info(f"Configuration loaded from {path}")
            return config
        except FileNotFoundError:
            continue
    
    logger.error(f"Configuration file not found in any of these paths: {possible_paths}")
    raise FileNotFoundError(f"Configuration file {config_path} not found")


def fetch_data(config: dict) -> pd.DataFrame:
    """Fetch market data based on configuration"""
    data_config = config['data']
    
    try:
        # Initialize data loader
        data_loader = DataLoader()
        
        # Fetch data for the primary symbol (QQQ)
        data = data_loader.fetch_yahoo_data(
            symbol=data_config['symbol'],
            start_date=data_config['start_date'],
            end_date=data_config['end_date']
        )
        
        logger.info(f"Data loaded for {data_config['symbol']}: {len(data)} rows")
        logger.info(f"Date range: {data.index[0]} to {data.index[-1]}")
        
        return data
        
    except Exception as e:
        logger.error(f"Error fetching data: {e}")
        raise


def run_strategy(strategy: EMA5_20_120Strategy, data: pd.DataFrame) -> pd.DataFrame:
    """Run the strategy on the provided data"""
    try:
        logger.info("Running 5-20-120 EMA strategy...")
        
        # Run the strategy
        results = strategy.run(data)
        
        # Get detailed strategy signals
        signals_df = strategy.generate_detailed_signals(results)
        summary = strategy.get_strategy_summary(signals_df)
        
        logger.info("Strategy execution completed")
        logger.info(f"Strategy Summary: {summary}")
        
        # Combine results with signals (drop the duplicate signal column first)
        signals_df_clean = signals_df.drop(columns=['signal'], errors='ignore')
        results = results.join(signals_df_clean, how='left')
        
        return results
        
    except Exception as e:
        logger.error(f"Error running strategy: {e}")
        raise


def run_backtest(results: pd.DataFrame, config: dict) -> dict:
    """Run backtest analysis on strategy results"""
    try:
        logger.info("Running backtest analysis...")
        
        backtest_config = config['backtest']
        
        # Initialize backtest runner
        backtest_runner = BacktestRunner(
            initial_cash=backtest_config['initial_capital'],
            commission=backtest_config['commission']
        )
        
        # Create a simple strategy wrapper for the backtest runner
        class StrategyWrapper:
            def __init__(self, name, signals_data):
                self.name = name
                self.signals_data = signals_data
            
            def run(self, data):
                # Return the data with signals already computed
                return self.signals_data
        
        strategy_wrapper = StrategyWrapper("EMA5_20_120", results)
        
        # Run backtest
        backtest_results = backtest_runner.run_backtest(
            strategy=strategy_wrapper,
            data=results
        )
        
        logger.info("Backtest completed")
        return backtest_results
        
    except Exception as e:
        logger.error(f"Error running backtest: {e}")
        raise


def analyze_performance(results: pd.DataFrame, backtest_results: dict, config: dict) -> dict:
    """Analyze strategy performance"""
    try:
        logger.info("Analyzing performance...")
        
        # Initialize performance analyzer
        analyzer = PerformanceAnalyzer()
        
        # Add results to analyzer and get comprehensive metrics
        analyzer.add_results("EMA5_20_120", backtest_results)
        performance_metrics = backtest_results.get_comprehensive_metrics()
        
        logger.info("Performance analysis completed")
        logger.info(f"Performance Metrics: {performance_metrics}")
        
        return performance_metrics
        
    except Exception as e:
        logger.error(f"Error analyzing performance: {e}")
        raise


def create_visualizations(results: pd.DataFrame, config: dict):
    """Create strategy visualizations"""
    try:
        logger.info("Creating visualizations...")
        
        # Set up the plot
        fig, axes = plt.subplots(4, 1, figsize=(15, 20))
        fig.suptitle('5-20-120 EMA Strategy Analysis', fontsize=16, fontweight='bold')
        
        # Plot 1: Price and EMAs
        ax1 = axes[0]
        ax1.plot(results.index, results['close'], label='QQQ Close', linewidth=1, alpha=0.8)
        ax1.plot(results.index, results['ema_5'], label='EMA 5', linewidth=1)
        ax1.plot(results.index, results['ema_20'], label='EMA 20', linewidth=1)
        ax1.plot(results.index, results['ema_120'], label='EMA 120', linewidth=1)
        ax1.plot(results.index, results['avg_20_120'], label='Avg(EMA20,EMA120)', 
                linewidth=1, linestyle='--', alpha=0.7)
        
        # Add entry/exit points
        buy_signals = results[results['signal'] == 1]
        sell_signals = results[results['signal'] == -1]
        
        ax1.scatter(buy_signals.index, buy_signals['close'], 
                   color='green', marker='^', s=50, alpha=0.7, label='Buy Signals')
        ax1.scatter(sell_signals.index, sell_signals['close'], 
                   color='red', marker='v', s=50, alpha=0.7, label='Sell Signals')
        
        ax1.set_title('Price Action and EMA Signals')
        ax1.set_ylabel('Price ($)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Plot 2: Position Size and Path
        ax2 = axes[1]
        ax2.plot(results.index, results['position_size'], label='Position Size', linewidth=2)
        ax2.fill_between(results.index, 0, results['position_size'], alpha=0.3)
        ax2.set_title('Position Size Over Time')
        ax2.set_ylabel('Position Size')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # Plot 3: Strategy Path Distribution
        ax3 = axes[2]
        path_data = results['path'].value_counts()
        colors = ['lightblue', 'lightgreen', 'lightcoral', 'lightyellow']
        ax3.pie(path_data.values, labels=path_data.index, autopct='%1.1f%%', 
                colors=colors[:len(path_data)])
        ax3.set_title('Strategy Path Distribution')
        
        # Plot 4: Cumulative Signals by Action
        ax4 = axes[3]
        
        # Create cumulative signal counts
        results_copy = results.copy()
        results_copy['buy_cumsum'] = (results_copy['signal'] == 1).cumsum()
        results_copy['sell_cumsum'] = (results_copy['signal'] == -1).cumsum()
        
        ax4.plot(results_copy.index, results_copy['buy_cumsum'], 
                label='Cumulative Buy Signals', color='green', linewidth=2)
        ax4.plot(results_copy.index, results_copy['sell_cumsum'], 
                label='Cumulative Sell Signals', color='red', linewidth=2)
        
        ax4.set_title('Cumulative Signal Count')
        ax4.set_ylabel('Signal Count')
        ax4.set_xlabel('Date')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # Save plot
        output_config = config.get('output', {})
        plot_file = output_config.get('plot_file', 'strategy_plot.png')
        plt.savefig(plot_file, dpi=300, bbox_inches='tight')
        logger.info(f"Plot saved to {plot_file}")
        
        plt.show()
        
    except Exception as e:
        logger.error(f"Error creating visualizations: {e}")
        raise


def save_results(results: pd.DataFrame, performance_metrics: dict, config: dict):
    """Save strategy results to files"""
    try:
        output_config = config.get('output', {})
        
        if output_config.get('save_signals', False):
            signals_file = output_config.get('signals_file', 'signals.csv')
            signals_df = results[['signal', 'position_change', 'instrument', 'action_reason', 
                                'position_size', 'path', 'scale_steps']].copy()
            signals_df.to_csv(signals_file)
            logger.info(f"Signals saved to {signals_file}")
        
        if output_config.get('save_performance', False):
            performance_file = output_config.get('performance_file', 'performance.csv')
            performance_df = pd.DataFrame([performance_metrics])
            performance_df.to_csv(performance_file, index=False)
            logger.info(f"Performance metrics saved to {performance_file}")
            
    except Exception as e:
        logger.error(f"Error saving results: {e}")
        raise


def main():
    """Main execution function"""
    try:
        # Load configuration
        config = load_config()
        
        # Fetch data
        data = fetch_data(config)
        
        # Initialize strategy
        strategy_config = config['strategy']
        strategy = EMA5_20_120Strategy(
            name=strategy_config['name'],
            parameters=strategy_config
        )
        
        # Run strategy
        results = run_strategy(strategy, data)
        
        # Run backtest (if backtest runner is available)
        try:
            backtest_results = run_backtest(results, config)
            performance_metrics = analyze_performance(results, backtest_results, config)
        except Exception as e:
            logger.warning(f"Backtest analysis failed: {e}")
            performance_metrics = {}
        
        # Create visualizations
        if config.get('output', {}).get('plot_results', True):
            create_visualizations(results, config)
        
        # Save results
        save_results(results, performance_metrics, config)
        
        # Print summary
        print("\n" + "="*60)
        print("5-20-120 EMA STRATEGY EXECUTION COMPLETED")
        print("="*60)
        
        # Strategy summary
        signals_df = strategy.generate_detailed_signals(results)
        summary = strategy.get_strategy_summary(signals_df)
        
        print(f"\nStrategy Summary:")
        print(f"- Total Trades: {summary.get('total_trades', 0)}")
        print(f"- Buy Signals: {summary.get('buy_signals', 0)}")
        print(f"- Sell Signals: {summary.get('sell_signals', 0)}")
        print(f"- TQQQ Trades: {summary.get('tqqq_trades', 0)}")
        print(f"- SQQQ Trades: {summary.get('sqqq_trades', 0)}")
        print(f"- Max Position Size: {summary.get('max_position_size', 0):.2%}")
        print(f"- Avg Position Size: {summary.get('avg_position_size', 0):.2%}")
        
        print(f"\nPath Distribution:")
        for path, count in summary.get('path_distribution', {}).items():
            print(f"- {path}: {count}")
        
        print(f"\nAction Breakdown:")
        for action, count in summary.get('action_breakdown', {}).items():
            if action:  # Skip empty actions
                print(f"- {action}: {count}")
        
        if performance_metrics:
            print(f"\nPerformance Metrics:")
            for metric, value in performance_metrics.items():
                if isinstance(value, (int, float)):
                    print(f"- {metric}: {value:.4f}")
                else:
                    print(f"- {metric}: {value}")
        
        print("\n" + "="*60)
        
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        raise


if __name__ == "__main__":
    main()
