"""
Main execution script for the 20-120 EMA trading strategy.
This script runs the complete backtest, generates reports, and creates visualizations.
"""

import sys
import os
import logging
from datetime import datetime

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from backtest_runner import EMA20120BacktestRunner
from visualization import EMA20120Visualizer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('ema_20_120_strategy.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def main():
    """
    Main function to run the 20-120 EMA strategy backtest.
    """
    print("=" * 60)
    print("20-120 EMA Trading Strategy Backtest")
    print("=" * 60)
    
    try:
        # Initialize backtest runner
        logger.info("Initializing backtest runner...")
        runner = EMA20120BacktestRunner()
        
        # Run backtest
        logger.info("Starting backtest execution...")
        results = runner.run_backtest()
        
        # Generate and print report
        logger.info("Generating performance report...")
        report = runner.generate_report()
        print(report)
        
        # Save results
        logger.info("Saving results...")
        runner.save_results()
        
        # Create visualizations
        logger.info("Creating visualizations...")
        visualizer = EMA20120Visualizer(results)
        visualizer.save_all_charts()
        
        # Display key metrics
        perf = results['performance_metrics']
        config = results['config']
        signal_symbol = config['data'].get('signal_symbol', 'QQQ')
        trading_symbol = config['data'].get('trading_symbol', 'TQQQ')
        
        print("\n" + "=" * 70)
        print("KEY PERFORMANCE METRICS (DUAL SYMBOL STRATEGY)")
        print("=" * 70)
        print(f"Signal Symbol: {signal_symbol} | Trading Symbol: {trading_symbol}")
        print("-" * 70)
        print(f"Strategy Total Return: {perf['total_return']:.2%}")
        print(f"{signal_symbol} Buy & Hold Return: {perf['benchmark_return']:.2%}")
        
        # Show TQQQ buy & hold if available
        if 'tqqq_buy_hold_return' in perf:
            print(f"{trading_symbol} Buy & Hold Return: {perf['tqqq_buy_hold_return']:.2%}")
            print(f"Excess Return vs {signal_symbol}: {perf['excess_return_vs_benchmark']:.2%}")
            print(f"Excess Return vs {trading_symbol} B&H: {perf['excess_return_vs_tqqq_buy_hold']:.2%}")
        else:
            print(f"Excess Return vs {signal_symbol}: {perf['excess_return_vs_benchmark']:.2%}")
        
        print(f"Annualized Return: {perf['annualized_return']:.2%}")
        print(f"Sharpe Ratio: {perf['sharpe_ratio']:.2f}")
        print(f"Maximum Drawdown: {perf['max_drawdown']:.2%}")
        print(f"Win Rate: {perf['win_rate']:.2%}")
        print(f"Total Trades: {perf['total_trades']}")
        
        logger.info("Backtest completed successfully!")
        
    except Exception as e:
        logger.error(f"Error during backtest execution: {str(e)}")
        raise


def run_custom_backtest(signal_symbol: str = None, trading_symbol: str = None, start_date: str = None, end_date: str = None):
    """
    Run backtest with custom parameters.
    
    Args:
        signal_symbol: Signal symbol to test (defaults to QQQ)
        trading_symbol: Trading symbol to test (defaults to TQQQ)
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
    """
    signal_sym = signal_symbol or 'QQQ'
    trading_sym = trading_symbol or 'TQQQ'
    print(f"Running custom backtest - Signals: {signal_sym}, Trading: {trading_sym}")
    print(f"Period: {start_date or '2020-01-01'} to {end_date or '2025-06-01'}")
    
    try:
        runner = EMA20120BacktestRunner()
        
        # Run backtest with custom parameters
        results = runner.run_backtest(
            signal_symbol=signal_symbol,
            trading_symbol=trading_symbol
        )
        
        # Generate report
        report = runner.generate_report()
        print(report)
        
        # Save results with custom name
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        custom_dir = f"results/custom_{signal_sym}_{trading_sym}_{timestamp}"
        runner.save_results(output_dir=custom_dir)
        
        # Create visualizations
        visualizer = EMA20120Visualizer(results)
        visualizer.save_all_charts(output_dir=os.path.join(custom_dir, 'charts'))
        
        return results
        
    except Exception as e:
        logger.error(f"Error during custom backtest: {str(e)}")
        raise


def run_parameter_sensitivity_analysis():
    """
    Run parameter sensitivity analysis to test different EMA periods.
    """
    print("Running parameter sensitivity analysis...")
    
    # Test different EMA combinations
    ema_combinations = [
        (10, 50),
        (20, 100),
        (20, 120),  # Default
        (30, 120),
        (20, 150)
    ]
    
    results_summary = []
    
    for short_ema, long_ema in ema_combinations:
        print(f"\nTesting EMA combination: {short_ema}-{long_ema}")
        
        try:
            # Create custom config
            runner = EMA20120BacktestRunner()
            runner.config['parameters']['ema_short'] = short_ema
            runner.config['parameters']['ema_long'] = long_ema
            
            # Run backtest
            results = runner.run_backtest()
            perf = results['performance_metrics']
            
            # Store results
            results_summary.append({
                'ema_short': short_ema,
                'ema_long': long_ema,
                'total_return': perf['total_return'],
                'sharpe_ratio': perf['sharpe_ratio'],
                'max_drawdown': perf['max_drawdown'],
                'total_trades': perf['total_trades']
            })
            
            print(f"Return: {perf['total_return']:.2%}, Sharpe: {perf['sharpe_ratio']:.2f}")
            
        except Exception as e:
            logger.error(f"Error testing {short_ema}-{long_ema}: {str(e)}")
            continue
    
    # Print summary
    print("\n" + "=" * 80)
    print("PARAMETER SENSITIVITY ANALYSIS RESULTS")
    print("=" * 80)
    print(f"{'EMA Pair':<12} {'Return':<10} {'Sharpe':<8} {'Max DD':<10} {'Trades':<8}")
    print("-" * 80)
    
    for result in results_summary:
        ema_pair = f"{result['ema_short']}-{result['ema_long']}"
        print(f"{ema_pair:<12} {result['total_return']:<10.2%} {result['sharpe_ratio']:<8.2f} "
              f"{result['max_drawdown']:<10.2%} {result['total_trades']:<8}")
    
    return results_summary


if __name__ == "__main__":
    # Check command line arguments
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "custom":
            # Custom backtest with optional parameters
            symbol = sys.argv[2] if len(sys.argv) > 2 else None
            start_date = sys.argv[3] if len(sys.argv) > 3 else None
            end_date = sys.argv[4] if len(sys.argv) > 4 else None
            run_custom_backtest(symbol, start_date, end_date)
            
        elif command == "sensitivity":
            # Parameter sensitivity analysis
            run_parameter_sensitivity_analysis()
            
        elif command == "help":
            print("Usage:")
            print("  python main.py                    - Run default backtest")
            print("  python main.py custom [SYMBOL] [START] [END] - Run custom backtest")
            print("  python main.py sensitivity        - Run parameter sensitivity analysis")
            print("  python main.py help              - Show this help message")
            print("\nExamples:")
            print("  python main.py custom AAPL 2020-01-01 2023-12-31")
            print("  python main.py custom QQQ")
            
        else:
            print(f"Unknown command: {command}")
            print("Use 'python main.py help' for usage information")
    else:
        # Run default backtest
        main()
