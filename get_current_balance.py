from src.auto_trader import AutoTrader


if __name__ == '__main__':
    trader = AutoTrader(False)

    balance = trader.get_total_balance()
    print(f'total balance: {balance} (1/100th GJN)')
