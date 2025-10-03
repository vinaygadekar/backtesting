"""
Main script to run the 5-20-120 EMA Strategy with 2x Leveraged Products
"""

import sys
import os

# Add parent directory to path to import strategy
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from strategy import EMALeveragedStrategy


def main():
    """Main execution function"""
    print("=" * 70)
    print("5-20-120 EMA Strategy with 2x Leveraged Products")
    print("=" * 70)
    print("\nInitializing strategy...")
    
    # Initialize strategy
    strategy = EMALeveragedStrategy(config_path='stocks-3x-strategy/config.yaml')
    
    # Load market data
    print("\nStep 1: Loading market data...")
    strategy.load_data()
    
    # Run backtest
    print("\nStep 2: Running backtest...")
    strategy.run_backtest()
    
    # Display results
    print("\nStep 3: Calculating performance metrics...")
    metrics = strategy.print_results()
    
    # Save results
    print("\nStep 4: Saving results...")
    strategy.save_results()
    
    print("\n" + "=" * 70)
    print("Backtest complete!")
    print("=" * 70)
    

if __name__ == "__main__":
    main()
