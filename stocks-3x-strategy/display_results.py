import pandas as pd

# Display Trades
print('='*120)
print('TRADES DETAIL')
print('='*120)
df_trades = pd.read_csv('stocks-3x-strategy/trades.csv')

# Format numeric columns to 2 decimals
df_trades['entry_price'] = df_trades['entry_price'].round(2)
df_trades['exit_price'] = df_trades['exit_price'].round(2)
df_trades['shares'] = df_trades['shares'].round(2)
df_trades['profit'] = df_trades['profit'].round(2)
df_trades['profit_pct'] = df_trades['profit_pct'].round(2)

print(df_trades.to_string(index=False))
print('\n')

# Display Performance Metrics
print('='*120)
print('PERFORMANCE METRICS')
print('='*120)
df_metrics = pd.read_csv('stocks-3x-strategy/performance_metrics.csv')

# Format numeric columns to 2 decimals
df_metrics['initial_capital'] = df_metrics['initial_capital'].round(2)
df_metrics['final_value'] = df_metrics['final_value'].round(2)
df_metrics['total_return'] = df_metrics['total_return'].round(2)
df_metrics['cagr'] = df_metrics['cagr'].round(2)
df_metrics['win_rate'] = df_metrics['win_rate'].round(2)
df_metrics['avg_profit'] = df_metrics['avg_profit'].round(2)
df_metrics['avg_profit_pct'] = df_metrics['avg_profit_pct'].round(2)
df_metrics['spy_final_value'] = df_metrics['spy_final_value'].round(2)
df_metrics['spy_total_return'] = df_metrics['spy_total_return'].round(2)
df_metrics['spy_cagr'] = df_metrics['spy_cagr'].round(2)
df_metrics['outperformance'] = df_metrics['outperformance'].round(2)

print(df_metrics.to_string(index=False))
print('\n')

# Display Portfolio Statistics
print('='*120)
print('PORTFOLIO VALUE STATISTICS')
print('='*120)
df_portfolio = pd.read_csv('stocks-3x-strategy/portfolio_values.csv')
print(f'Total Days: {len(df_portfolio)}')
print(f'Days In Position: {df_portfolio["in_position"].sum()}')
print(f'Days Out of Market: {(~df_portfolio["in_position"]).sum()}')
print(f'Min Portfolio Value: ${df_portfolio["value"].min():,.2f}')
print(f'Max Portfolio Value: ${df_portfolio["value"].max():,.2f}')
print(f'Average Portfolio Value: ${df_portfolio["value"].mean():,.2f}')
print(f'Final Portfolio Value: ${df_portfolio["value"].iloc[-1]:,.2f}')
