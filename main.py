#!/usr/bin/env python3
"""
Main entry point for the trading strategy backtesting framework.

This script allows you to run backtests from the command line using configuration files
or command-line arguments.
"""

import argparse
import sys
import os
import yaml
import logging
from pathlib import Path
from typing import Dict, Any

# Add src to path
sys.path.append(str(Path(__file__).parent / 'src'))

from src.data.data_loader import DataLoader
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.momentum import MomentumStrategy
from src.strategies.breakout import BreakoutStrategy
from src.strategies.monthly_trading import MonthlyTradingStrategy
from src.backtests.backtest_runner import BacktestRunner
from src.analysis.performance_analyzer import PerformanceAnalyzer
from src.analysis.visualization import Visualizer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Strategy mapping
STRATEGIES = {
    'mean_reversion': MeanReversionStrategy,
    'momentum': MomentumStrategy,
    'breakout': BreakoutStrategy,
    'monthly_trading': MonthlyTradingStrategy
}


def load_config(config_path: str) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Configuration dictionary
    """
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded configuration from {config_path}")
        return config
    except Exception as e:
        logger.error(f"Error loading configuration: {str(e)}")
        raise


def create_strategy(strategy_name: str, parameters: Dict[str, Any]):
    """
    Create strategy instance from name and parameters.
    
    Args:
        strategy_name: Name of the strategy
        parameters: Strategy parameters
        
    Returns:
        Strategy instance
    """
    if strategy_name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy_name}. Available: {list(STRATEGIES.keys())}")
    
    strategy_class = STRATEGIES[strategy_name]
    return strategy_class(**parameters)


def run_single_backtest(args):
    """Run a single backtest based on command line arguments or config file."""
    
    # Load configuration if provided
    if args.config:
        config = load_config(args.config)
        
        # Extract configuration sections
        strategy_config = config.get('strategy', {})
        backtest_config = config.get('backtest', {})
        data_config = config.get('data', {})
        
        # Override with command line arguments if provided
        strategy_name = args.strategy or strategy_config.get('name')
        symbol = args.symbol or data_config.get('symbol')
        start_date = args.start or backtest_config.get('start_date')
        end_date = args.end or backtest_config.get('end_date')
        initial_cash = args.cash or backtest_config.get('initial_cash', 10000)
        commission = args.commission or backtest_config.get('commission', 0.001)
        
        strategy_params = strategy_config.get('parameters', {})
        
    else:
        # Use command line arguments only
        strategy_name = args.strategy
        symbol = args.symbol
        start_date = args.start
        end_date = args.end
        initial_cash = args.cash
        commission = args.commission
        strategy_params = {}
    
    # Validate required parameters
    if not all([strategy_name, symbol, start_date, end_date]):
        logger.error("Missing required parameters: strategy, symbol, start_date, end_date")
        return
    
    logger.info(f"Running backtest for {strategy_name} on {symbol} from {start_date} to {end_date}")
    
    try:
        # Load data
        loader = DataLoader()
        data = loader.fetch_yahoo_data(symbol, start_date, end_date)
        logger.info(f"Loaded {len(data)} data points")
        
        # Create strategy
        strategy = create_strategy(strategy_name, strategy_params)
        logger.info(f"Created strategy: {strategy}")
        
        # Run backtest
        runner = BacktestRunner(initial_cash=initial_cash, commission=commission)
        results = runner.run_backtest(strategy, data)
        
        # Print results
        results.print_summary()
        
        # Save results if requested
        if args.output:
            # Create analyzer and add results
            analyzer = PerformanceAnalyzer()
            analyzer.add_results(strategy_name, results)
            
            # Export to Excel
            output_file = args.output if args.output.endswith('.xlsx') else f"{args.output}.xlsx"
            analyzer.export_results(output_file)
            logger.info(f"Results saved to {output_file}")
        
        # Create visualizations if requested
        if args.plot:
            viz = Visualizer()
            
            # Create dashboard
            dashboard = viz.create_dashboard(results)
            dashboard_file = f"{strategy_name}_{symbol}_dashboard.html"
            viz.save_figure(dashboard, dashboard_file)
            logger.info(f"Dashboard saved to {dashboard_file}")
            
            # Create equity curve
            equity_fig = viz.plot_equity_curve(results)
            equity_file = f"{strategy_name}_{symbol}_equity.html"
            viz.save_figure(equity_fig, equity_file)
            logger.info(f"Equity curve saved to {equity_file}")
        
    except Exception as e:
        logger.error(f"Backtest failed: {str(e)}")
        raise


def run_comparison(args):
    """Run comparison of multiple strategies."""
    
    if not args.strategies:
        logger.error("No strategies specified for comparison")
        return
    
    # Load data
    loader = DataLoader()
    data = loader.fetch_yahoo_data(args.symbol, args.start, args.end)
    logger.info(f"Loaded {len(data)} data points for comparison")
    
    # Initialize backtest runner
    runner = BacktestRunner(initial_cash=args.cash, commission=args.commission)
    
    # Initialize analyzer
    analyzer = PerformanceAnalyzer()
    
    # Run backtests for each strategy
    results = {}
    
    for strategy_name in args.strategies:
        try:
            logger.info(f"Running backtest for {strategy_name}")
            
            # Load config if available
            config_file = f"configs/{strategy_name}.yaml"
            if os.path.exists(config_file):
                config = load_config(config_file)
                strategy_params = config.get('strategy', {}).get('parameters', {})
            else:
                strategy_params = {}
            
            # Create and run strategy
            strategy = create_strategy(strategy_name, strategy_params)
            result = runner.run_backtest(strategy, data)
            results[strategy_name] = result
            analyzer.add_results(strategy_name, result)
            
            logger.info(f"✓ {strategy_name} completed")
            
        except Exception as e:
            logger.error(f"✗ {strategy_name} failed: {str(e)}")
            continue
    
    if not results:
        logger.error("No successful backtests to compare")
        return
    
    # Print comparison
    print(f"\n{'='*80}")
    print("STRATEGY COMPARISON RESULTS")
    print(f"{'='*80}")
    
    comparison = analyzer.compare_strategies()
    print(comparison.round(4))
    
    # Print individual summaries
    for name, result in results.items():
        print(f"\n{'-'*60}")
        print(f"DETAILED RESULTS: {name}")
        print(f"{'-'*60}")
        result.print_summary()
    
    # Save comparison results
    if args.output:
        output_file = args.output if args.output.endswith('.xlsx') else f"{args.output}.xlsx"
        analyzer.export_results(output_file)
        logger.info(f"Comparison results saved to {output_file}")
    
    # Create comparison visualizations
    if args.plot:
        viz = Visualizer()
        
        # Strategy comparison chart
        comp_fig = viz.plot_strategy_comparison(results, metric='sharpe_ratio')
        comp_file = f"strategy_comparison_{args.symbol}.html"
        viz.save_figure(comp_fig, comp_file)
        logger.info(f"Comparison chart saved to {comp_file}")
        
        # Correlation heatmap
        if len(results) > 1:
            corr_fig = viz.plot_correlation_heatmap(results)
            corr_file = f"correlation_matrix_{args.symbol}.html"
            viz.save_figure(corr_fig, corr_file)
            logger.info(f"Correlation matrix saved to {corr_file}")


def run_optimization(args):
    """Run parameter optimization for a strategy."""
    
    logger.info(f"Running parameter optimization for {args.strategy}")
    
    # Define parameter ranges (you can extend this)
    param_ranges = {
        'mean_reversion': {
            'window': [10, 15, 20, 25, 30],
            'threshold': [1.5, 2.0, 2.5, 3.0]
        },
        'momentum': {
            'lookback_period': [5, 10, 15, 20],
            'momentum_threshold': [0.01, 0.02, 0.03, 0.05]
        },
        'breakout': {
            'lookback_period': [10, 15, 20, 25, 30],
            'breakout_threshold': [0.01, 0.02, 0.03, 0.05]
        }
    }
    
    if args.strategy not in param_ranges:
        logger.error(f"No parameter ranges defined for {args.strategy}")
        return
    
    try:
        # Load data
        loader = DataLoader()
        data = loader.fetch_yahoo_data(args.symbol, args.start, args.end)
        
        # Use subset for optimization if data is large
        if len(data) > 1000:
            data = data.iloc[-1000:]  # Last 1000 days
            logger.info("Using last 1000 days for optimization")
        
        # Run optimization
        runner = BacktestRunner(initial_cash=args.cash, commission=args.commission)
        strategy_class = STRATEGIES[args.strategy]
        
        opt_results = runner.run_parameter_optimization(
            strategy_class,
            data,
            param_ranges[args.strategy],
            optimization_metric='sharpe_ratio'
        )
        
        # Print results
        print(f"\n{'='*60}")
        print(f"OPTIMIZATION RESULTS: {args.strategy}")
        print(f"{'='*60}")
        print(f"Best parameters: {opt_results['best_parameters']}")
        print(f"Best Sharpe ratio: {opt_results['best_score']:.4f}")
        
        # Show top results
        all_results = opt_results['all_results']
        sorted_results = sorted(all_results, key=lambda x: x['score'], reverse=True)
        
        print(f"\nTop {min(10, len(sorted_results))} parameter combinations:")
        for i, result in enumerate(sorted_results[:10]):
            print(f"{i+1:2d}. {result['parameters']} -> Sharpe: {result['score']:.4f}")
        
        # Save optimization results
        if args.output:
            import json
            output_file = args.output if args.output.endswith('.json') else f"{args.output}.json"
            
            # Prepare results for JSON serialization
            json_results = {
                'strategy': args.strategy,
                'symbol': args.symbol,
                'best_parameters': opt_results['best_parameters'],
                'best_score': opt_results['best_score'],
                'top_results': [
                    {
                        'parameters': r['parameters'],
                        'score': r['score']
                    }
                    for r in sorted_results[:20]
                ]
            }
            
            with open(output_file, 'w') as f:
                json.dump(json_results, f, indent=2)
            
            logger.info(f"Optimization results saved to {output_file}")
        
    except Exception as e:
        logger.error(f"Optimization failed: {str(e)}")
        raise


def main():
    """Main function to parse arguments and run appropriate command."""
    
    parser = argparse.ArgumentParser(
        description="Trading Strategy Backtesting Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run single backtest with config file
  python main.py run --config configs/mean_reversion.yaml
  
  # Run single backtest with command line args
  python main.py run --strategy mean_reversion --symbol AAPL --start 2020-01-01 --end 2023-01-01
  
  # Compare multiple strategies
  python main.py compare --strategies mean_reversion momentum breakout --symbol AAPL --start 2020-01-01 --end 2023-01-01
  
  # Optimize strategy parameters
  python main.py optimize --strategy mean_reversion --symbol AAPL --start 2020-01-01 --end 2023-01-01
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Run single backtest
    run_parser = subparsers.add_parser('run', help='Run a single backtest')
    run_parser.add_argument('--config', '-c', help='Configuration file path')
    run_parser.add_argument('--strategy', '-s', choices=list(STRATEGIES.keys()), help='Strategy name')
    run_parser.add_argument('--symbol', help='Stock symbol (e.g., AAPL)')
    run_parser.add_argument('--start', help='Start date (YYYY-MM-DD)')
    run_parser.add_argument('--end', help='End date (YYYY-MM-DD)')
    run_parser.add_argument('--cash', type=float, default=10000, help='Initial cash (default: 10000)')
    run_parser.add_argument('--commission', type=float, default=0.001, help='Commission rate (default: 0.001)')
    run_parser.add_argument('--output', '-o', help='Output file for results')
    run_parser.add_argument('--plot', action='store_true', help='Generate plots')
    
    # Compare strategies
    compare_parser = subparsers.add_parser('compare', help='Compare multiple strategies')
    compare_parser.add_argument('--strategies', nargs='+', choices=list(STRATEGIES.keys()), 
                               required=True, help='Strategies to compare')
    compare_parser.add_argument('--symbol', required=True, help='Stock symbol (e.g., AAPL)')
    compare_parser.add_argument('--start', required=True, help='Start date (YYYY-MM-DD)')
    compare_parser.add_argument('--end', required=True, help='End date (YYYY-MM-DD)')
    compare_parser.add_argument('--cash', type=float, default=10000, help='Initial cash (default: 10000)')
    compare_parser.add_argument('--commission', type=float, default=0.001, help='Commission rate (default: 0.001)')
    compare_parser.add_argument('--output', '-o', help='Output file for results')
    compare_parser.add_argument('--plot', action='store_true', help='Generate plots')
    
    # Optimize parameters
    optimize_parser = subparsers.add_parser('optimize', help='Optimize strategy parameters')
    optimize_parser.add_argument('--strategy', '-s', choices=list(STRATEGIES.keys()), 
                                required=True, help='Strategy to optimize')
    optimize_parser.add_argument('--symbol', required=True, help='Stock symbol (e.g., AAPL)')
    optimize_parser.add_argument('--start', required=True, help='Start date (YYYY-MM-DD)')
    optimize_parser.add_argument('--end', required=True, help='End date (YYYY-MM-DD)')
    optimize_parser.add_argument('--cash', type=float, default=10000, help='Initial cash (default: 10000)')
    optimize_parser.add_argument('--commission', type=float, default=0.001, help='Commission rate (default: 0.001)')
    optimize_parser.add_argument('--output', '-o', help='Output file for results')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    try:
        if args.command == 'run':
            run_single_backtest(args)
        elif args.command == 'compare':
            run_comparison(args)
        elif args.command == 'optimize':
            run_optimization(args)
        else:
            parser.print_help()
            
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user")
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
