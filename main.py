from src.auto_trader import AutoTrader
from src.utils import save_json, open_json


if __name__ == "__main__":
    trader = AutoTrader()

    # trader.start_auto_trading()

    trader.refresh_sell_orders()

    # trader.gaijin.scrape_item_names()
    # try:
    #     items_to_trade = open_json('items_to_trade.json')
    # except FileNotFoundError:
    #     print('Please create items_to_trade.json file in the project folder')
    #     exit()
    #
    # trader.start_auto_trading_specific_items(items_to_trade)
