from src.auto_trader import AutoTrader
from src.trade_gaijin import TradeGaijin
from src.utils import save_json, open_json
from argparse import ArgumentParser


if __name__ == "__main__":
    parser = ArgumentParser(description='War Thunder Market Auto Trader')
    parser.add_argument('mode', type=int, choices=[1, 2, 3, 4],
                        help='1 - start auto trading (auto find items), '
                             '2 - start auto trading only the specified items, '
                             '3 - cancel all buy orders, sell everything for the lowest ask price (and watch it), '
                             '4 - scrape item names from the market to item_names.json')

    args = parser.parse_args()

    trader = AutoTrader()

    if args.mode == 1:
        trader.start_auto_trading()
    elif args.mode == 2:
        try:
            items_to_trade = open_json('items_to_trade.json')
        except FileNotFoundError:
            print('Please create items_to_trade.json file in the project folder')
            exit()
        trader.start_auto_trading_specific_items(items_to_trade)
    elif args.mode == 3:
        trader.refresh_sell_orders()
    elif args.mode == 4:
        trader.gaijin.scrape_item_names()
