from .trade_gaijin import TradeGaijin
from datetime import datetime, timedelta
from .utils import get_local_mins_maxs, get_average, open_json, save_json
import time


class AutoTrader:
    # 10 cents
    MIN_TRADE_PROFIT = 1000
    # 5 cents
    MIN_SELL_PROFIT = 500

    MAX_ITEM_SEARCH_COUNT = 700

    ITEMS_BLACK_LIST = ['ugcitem_1001491', 'id20238_emblem_of_the_11th_parachute_brigade__france',
                        'ugcitem_1001236', 'ugcitem_1001627', 'Soccer Ball of Tunisia',
                        'AU-1 Corsair: Experimental black', 'id217013_profile_icon_prince_of_the_house_of_hawk',
                        'ugcitem_1001732', 'id50195_sms_ostfriesland_germany', 'ugcitem_1001246', 'ugcitem_1001480',
                        'ugcitem_1001557', 'ugcitem_1001323', 'id20350_321_tank_number', 'id20276_trees_dont_move_decal', 
                        'id20335_battle_of_the_chinese_farm', 'id20376_for_excellent_artillery_training_decal', 
                        'id217044_profile_icon_call_sign_snow_maiden', 'id50347_mig_25pd_ussr', 'ugcitem_1001151',
                        'ugcitem_1000869', 'ugcitem_1002257', 'Soccer Ball of Iceland', 'ugcitem_1000792', 'ugcitem_1000298',
                        'id20316_house_of_the_hawk', 'ugcitem_1002361']
    ITEMS_NOT_FOR_SELLING = ['id217044_profile_icon_call_sign_snow_maiden', 'id50347_mig_25pd_ussr']

    # 40 gajin coins
    MAX_USABLE_BALANCE = 250000

    # 10 gajin coins
    MAX_ITEM_PRICE = 100000

    def __init__(self, save_sale_stats: bool = True):
        self.gaijin = TradeGaijin()
        # market hash name -> info
        self.item_expected_prices = {}
        # item name -> profit info
        self.item_sale_profit = {}
        # order id -> info
        self.setted_orders = {}
        self.new_bought_items = []
        self._last_ex_sell_order_dt: datetime | None = None

        self.save_sale_stats = save_sale_stats

        self.item_names = open_json('item_names.json')

    def __del__(self):
        if not self.save_sale_stats:
            return

        sorted_item_sales_profit = []

        for hash_name, info in self.item_sale_profit.items():
            sorted_item_sales_profit.append(info)
            sorted_item_sales_profit[-1]['hash_name'] = hash_name

        sorted_item_sales_profit.sort(key=lambda info: info['overall_profit'], reverse=True)
        save_json(sorted_item_sales_profit, 'sale_stats.json')
        print(f'saved sale stats to "sale_stats.json"')

    def clear(self):
        self.item_expected_prices.clear()
        self.item_sale_profit.clear()
        self.setted_orders.clear()
        self.new_bought_items.clear()
        self._last_ex_sell_order_dt = None

    def get_item_expected_prices(self):
        return self.item_expected_prices
    
    def get_balance_spent_on_buy_orders(self) -> int:
        balance = 0 
        for _, order in self.setted_orders.items():
            amount = int(order['amount'])
            setted_order_price = int(order['localPrice'])
            type_ = order['type']
            if type_ == 'SELL':
                continue
            balance += amount * setted_order_price
        return balance

    def set_new_buy_orders(self):
        current_balance = min(self.gaijin.get_balance(), AutoTrader.MAX_USABLE_BALANCE)
        current_balance -= self.get_balance_spent_on_buy_orders()

        # print(f'curr balance: {current_balance}')
        # """
        if current_balance < 10000:
            print('Current balance is less than 1 coin')
            return

        items = []
        for skip in range(0, AutoTrader.MAX_ITEM_SEARCH_COUNT, 25):
            items.extend(self.gaijin.search_market(TradeGaijin.WAR_THUNDER_APP_ID, skip))
        
        my_assets = self.gaijin.get_my_assets(TradeGaijin.WAR_THUNDER_APP_ID)
        my_assets_hash_names = list(map(lambda entry: entry['market_hash_name'], my_assets))

        setted_order_infos = list(self.setted_orders.values())
        profits = []
        for hash_name in self.get_item_expected_prices():

            if hash_name in AutoTrader.ITEMS_BLACK_LIST:
                continue

            # i dont wanna buy any keys
            if 'key' in hash_name:
                continue

            # i don't want to buy again an item as it can lead to the situation 
            # where i have a lot of amount of the same item 
            if hash_name in self.new_bought_items:
                continue

            # if i have already this item, dont set a new buy order
            if hash_name in my_assets_hash_names:
                continue

            # if i already set the sell order for that item, skip it
            item_setted_orders = list(filter(lambda entry: entry['market'] == hash_name, setted_order_infos))
            if len(item_setted_orders) > 0:
                continue
            
            item_curr_orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, hash_name)
            if len(item_curr_orders['BUY']) == 0:
                print(f'{hash_name}: wtf no buy orders, can\'t get the price of the highest buy order')
                continue
            if len(item_curr_orders['SELL']) == 0:
                print(f'{hash_name}: wtf no sell orders, can\'t get the price of the lowest sell order')
                continue
            max_buy_order_price = item_curr_orders['BUY'][0][0]
            min_sell_order_price = item_curr_orders['SELL'][0][0]
            new_buy_order_price = max_buy_order_price + 100

            if new_buy_order_price > current_balance:
                continue
            
            # i dont wanna buy item that cost more than 10 gajin coins
            if new_buy_order_price >= AutoTrader.MAX_ITEM_PRICE:
                continue

            expected_sale_price = max(
                TradeGaijin.get_seller_receive_price(self.item_expected_prices[hash_name]['sell_order_price']),
                TradeGaijin.get_seller_receive_price(min_sell_order_price)
            )
            expected_profit = expected_sale_price - new_buy_order_price

            if current_balance < new_buy_order_price:
                continue

            if expected_profit >= AutoTrader.MIN_TRADE_PROFIT:
                profits.append({
                    'market_hash_name': hash_name,
                    'new_buy_order_price': new_buy_order_price,
                    'expected_sale_price': expected_sale_price,
                    'profit': expected_profit,
                    'sale_volume': expected_profit * self.item_expected_prices[hash_name]['local_maxs_count'],
                    'sales_count_24h': self.item_expected_prices[hash_name]['sales_count_24h'],
                })

        profits.sort(key=lambda entry: entry['sales_count_24h'], reverse=True)
        new_hash_names = {}
        for item in profits:
            hash_name = item['market_hash_name']
            new_buy_order_price = item['new_buy_order_price']
            expected_sale_price = item['expected_sale_price']
            if current_balance >= new_buy_order_price:
                self.gaijin.create_buy_order(TradeGaijin.WAR_THUNDER_APP_ID, hash_name, 1, new_buy_order_price)
                print(f'Created new buy order for {hash_name} 1x: {new_buy_order_price / 100} - {expected_sale_price / 100}')
                current_balance -= new_buy_order_price
                new_hash_names[hash_name] = 1
        
        new_orders = self.gaijin.get_my_orders()
        new_orders = list(filter(lambda item: item['market'] in new_hash_names, new_orders))
        for new_order in new_orders:
            order_id = new_order['id']
            self.setted_orders[order_id] = new_order
        # """

    def set_new_sell_orders(self):
        assets = self.gaijin.get_my_assets(TradeGaijin.WAR_THUNDER_APP_ID)

        print(f'new bought items: {self.new_bought_items}')

        listed_bought_items = []

        for item_hash_name in self.new_bought_items:
            item_assets = list(filter(lambda entry: entry['market_hash_name'] == item_hash_name, assets))[:1]
            item_curr_orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, item_hash_name)
            min_sell_order_price = item_curr_orders['SELL'][0][0]
            new_sell_order_price = TradeGaijin.get_seller_receive_price(min_sell_order_price - 100)
            avg_buy_price = self.gaijin.get_avg_buy_price(item_hash_name, len(item_assets))
            profit = new_sell_order_price - avg_buy_price

            if profit >= AutoTrader.MIN_SELL_PROFIT:
                for item_asset in item_assets:
                    print(f'Created a new sell order for {item_hash_name}: 1x - {new_sell_order_price / 100}')
                    self.gaijin.create_sell_order(TradeGaijin.WAR_THUNDER_APP_ID, item_asset['asset_id'], 1, min_sell_order_price-100)
                    listed_bought_items.append(item_hash_name)
        
        # put all order ids and their info to self.setted_orders
        orders = self.gaijin.get_my_orders()
        for item_hash_name in self.new_bought_items:
            item_new_orders = list(filter(lambda entry: entry['market'] == item_hash_name, orders))
            for new_order in item_new_orders:
                order_id = new_order['id']
                self.setted_orders[order_id] = new_order

        for item in listed_bought_items:
            self.new_bought_items.remove(item)
    
    def refresh_orders(self):
        orders = self.gaijin.get_my_orders()

        # remove orders that were executed
        closed_order_ids = []
        for order_id in self.setted_orders:
            current_order = list(filter(lambda entry: entry['id'] == order_id, orders))
            if len(current_order) == 0:
                closed_order_ids.append(order_id)
            else:
                self.setted_orders[order_id].update(current_order[0])
        
        for order_id in closed_order_ids:
            market_hash_name = self.setted_orders[order_id]['market']
            item_name = self.item_names.get(market_hash_name, market_hash_name)
            amount = int(self.setted_orders[order_id]['amount'])
            setted_order_price = int(self.setted_orders[order_id]['localPrice'])

            if self.setted_orders[order_id]['type'] == 'BUY':
                self.new_bought_items.append(self.setted_orders[order_id]['market'])
            elif self.setted_orders[order_id]['type'] == 'SELL':
                self._last_ex_sell_order_dt = datetime.now()

                avg_buy_price = self.gaijin.get_avg_buy_price(market_hash_name, amount)
                profit = self.gaijin.get_seller_receive_price(setted_order_price) - avg_buy_price
                # i want prices to be shown in cents not in the 1/100th of cents
                profit /= 100

                if not self.item_sale_profit.get(item_name):
                    self.item_sale_profit[item_name] = {
                            'amount': amount,
                            'overall_profit': profit,
                    }
                else:
                    self.item_sale_profit[item_name]['amount'] += amount
                    self.item_sale_profit[item_name]['overall_profit'] += profit

            del self.setted_orders[order_id]


        cached_current_sell_buy_orders = {}
        deleted_order_ids = []
        new_created_orders_amount = 0
        new_created_hash_names = {}
        # update order's prices
        for order_id, order_info in self.setted_orders.items():
            market_hash_name = order_info['market']
            pair_id = order_info['pairId']
            amount = int(order_info['amount'])
            setted_order_price = int(order_info['localPrice'])

            if market_hash_name not in cached_current_sell_buy_orders:
                item_curr_orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, market_hash_name)
                cached_current_sell_buy_orders[market_hash_name] = item_curr_orders
            
            item_curr_orders = cached_current_sell_buy_orders[market_hash_name]
            if len(item_curr_orders['SELL']) == 0:
                print(f'no sell orders was obtained for {market_hash_name}, skipping it')
                continue
            if len(item_curr_orders['BUY']) == 0:
                print(f'no buy orders was obtained for {market_hash_name}, skipping it')
                continue

            min_sell_order_price = item_curr_orders['SELL'][0][0]
            max_buy_order_price = item_curr_orders['BUY'][0][0]

            if order_info['type'] == 'SELL':
                if min_sell_order_price == setted_order_price:
                    print(f'Do nothing with {market_hash_name}, it\'s good')
                elif min_sell_order_price < setted_order_price:
                    new_sell_order_price = TradeGaijin.get_seller_receive_price(min_sell_order_price - 100)
                    avg_buy_price = self.gaijin.get_avg_buy_price(market_hash_name, amount)
                    if avg_buy_price == 0:
                        print(f'No buy price was found for {market_hash_name}')
                        continue
                    new_profit = new_sell_order_price - avg_buy_price

                    if new_profit >= AutoTrader.MIN_SELL_PROFIT:
                        print(f'Relisting {market_hash_name} {amount}x, new sell order price: {min_sell_order_price - 100}')
                        self.gaijin.relist_sell_order(TradeGaijin.WAR_THUNDER_APP_ID, pair_id, order_id,
                                                      market_hash_name, min_sell_order_price-100, amount)
                        deleted_order_ids.append(order_id)
                        new_created_orders_amount += 1
                        new_created_hash_names[market_hash_name] = 1
                    else:
                        print(f'Can\'t relist {market_hash_name}: current min sell price = {min_sell_order_price}, my sell price = {setted_order_price}')
                        self.gaijin.cancel_order(pair_id, order_id)

                        deleted_order_ids.append(order_id)
                        self.new_bought_items.append(market_hash_name)

                else:
                    print(f'WTF {market_hash_name}: min sell order price is more than my setted order price')
            elif order_info['type'] == 'BUY':
                if setted_order_price == max_buy_order_price:
                    print(f'Do nothing with {market_hash_name}, it\'s good')
                elif max_buy_order_price > setted_order_price:
                    new_buy_order_price = max_buy_order_price + 100
                    expected_sale_price = max(
                        TradeGaijin.get_seller_receive_price(self.item_expected_prices[market_hash_name]['sell_order_price']),
                        TradeGaijin.get_seller_receive_price(min_sell_order_price)
                    )
                    expected_profit = expected_sale_price - new_buy_order_price

                    if expected_profit >= AutoTrader.MIN_TRADE_PROFIT:
                        print(f'Relisting {market_hash_name} {amount}x, new buy order price: {new_buy_order_price}')
                        self.gaijin.relist_buy_order(TradeGaijin.WAR_THUNDER_APP_ID, 
                                                     pair_id, order_id, market_hash_name, 
                                                     new_buy_order_price, amount)
                        deleted_order_ids.append(order_id)
                        new_created_orders_amount += 1
                        new_created_hash_names[market_hash_name] = 1
                    else:
                        print(f'Can\'t relist {market_hash_name}: current max buy price = {max_buy_order_price}, expected profit = {expected_profit}')
                        self.gaijin.cancel_order(pair_id, order_id)
                        deleted_order_ids.append(order_id)

                else:
                    print(f'WTF {market_hash_name}: max buy order price is less than my setted order price')

        for deleted_order_id in deleted_order_ids:
            del self.setted_orders[deleted_order_id]

        new_orders = self.gaijin.get_my_orders()
        new_orders = list(filter(lambda item: item['market'] in new_created_hash_names, new_orders))
        for new_order in new_orders:
            order_id = new_order['id']
            self.setted_orders[order_id] = new_order

    def set_item_expected_prices(self, item_count: int, items: list | None = None):
        if items is None:
            items = []
            for skip in range(0, item_count+1, 25):
                items.extend(self.gaijin.search_market(TradeGaijin.WAR_THUNDER_APP_ID, skip))

        for item in items:
            hash_name = item['hash_name']
            sale_history = self.gaijin.get_item_sale_stat(TradeGaijin.WAR_THUNDER_APP_ID, hash_name)

            sale_history_hours = sale_history['1h']

            now_dt = datetime.now()
            day_ago_dt = now_dt - timedelta(days=1)
            # get sales happened in last 24 hours
            last_day_sale_history = list(filter(lambda entry: entry[0] >= day_ago_dt.timestamp(), sale_history_hours))
            sales_count_24h = len(last_day_sale_history)
            # [(price1, quantity1), (price2, quantity2), ...]
            last_day_sale_history_prices = list(map(lambda entry: (entry[1], entry[2]), last_day_sale_history))
            local_mins_maxs = get_local_mins_maxs(last_day_sale_history_prices)


            # i assume that local maxs are prices at which i'll be able to sell an item
            # and local mins are prices at which i'll be able to buy an item
            avg_sell_order_price = get_average(local_mins_maxs['local_maxs']) if len(local_mins_maxs['local_maxs']) > 0 else 0
            avg_buy_order_price = get_average(local_mins_maxs['local_mins']) if len(local_mins_maxs['local_mins']) > 0 else 0

            prices = {
                hash_name: {
                    'buy_order_price': avg_buy_order_price,
                    'local_mins_count': sum([value[1] for value in local_mins_maxs['local_mins']]),
                    'sell_order_price': avg_sell_order_price,
                    'local_maxs_count': sum([value[1] for value in local_mins_maxs['local_maxs']]),
                    'sales_count_24h': sales_count_24h,
                }
            }
            self.item_expected_prices.update(prices)


    def get_total_balance(self) -> int:
        total_balance = self.gaijin.get_balance()

        opened_orders = self.gaijin.get_my_orders()
        buy_orders = filter(lambda order: order['type'] == 'BUY', opened_orders)
        sell_orders = filter(lambda order: order['type'] == 'SELL', opened_orders)

        sum_buy_orders = sum(map(lambda order: int(order['localPrice']), buy_orders))
        sum_sell_orders = sum(map(lambda order: int(order['localPrice']), sell_orders))
        sum_sell_orders = TradeGaijin.get_seller_receive_price(sum_sell_orders)

        total_balance += sum_buy_orders + sum_sell_orders
        
        my_assets = self.gaijin.get_my_assets(TradeGaijin.WAR_THUNDER_APP_ID)
        # cost of the asset is the curret minimuim price
        assets_cost = 0
        for asset in my_assets:
            hash_name = asset['market_hash_name']
            orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, hash_name)
            if 'decal' in hash_name:
                continue

            if len(orders['SELL']) == 0:
                continue
            curr_min_price = orders['SELL'][0][0] - 100
            curr_min_price_with_fees = TradeGaijin.get_seller_receive_price(curr_min_price)
            assets_cost += curr_min_price_with_fees

        total_balance += assets_cost

        # balance is measured at this point in 1/100th of a cent
        # i want it to be in cents
        total_balance /= 100
        total_balance = int(total_balance)
        return total_balance

    def cancel_all_buy_orders(self):
        opened_orders = self.gaijin.get_my_orders()
        buy_orders = filter(lambda order: order['type'] == 'BUY', opened_orders)
        for buy_order in buy_orders:
            pair_id = buy_order['pairId']
            order_id = buy_order['id']
            hash_name = buy_order['market']

            self.gaijin.cancel_order(pair_id, order_id)

            print(f'canceled buy order for {hash_name}')


    def put_all_items_on_sale(self):
        items = self.gaijin.get_my_assets(TradeGaijin.WAR_THUNDER_APP_ID)
        for item in items:
            hash_name = item['market_hash_name']
            market_name = item['market_name']
            asset_id = item['asset_id']

            # if 'trophy' in hash_name:
            #    continue
            if 'decal' in hash_name:
                continue
            
            if hash_name in AutoTrader.ITEMS_NOT_FOR_SELLING:
                continue

            item_orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, hash_name)

            # no sell orders, probably the item cant be sold
            if len(item_orders['SELL']) == 0:
                continue

            min_price = item_orders['SELL'][0][0]
            my_price = min_price - 100
            self.gaijin.create_sell_order(TradeGaijin.WAR_THUNDER_APP_ID, asset_id, 1, my_price)
            print(f'Put {hash_name} on sale for {my_price / 100}')
            
    def refresh_sell_orders(self):
        """
        constantly refresh only sell orders (without checking buy price)
        """
        self.cancel_all_buy_orders()
        self.put_all_items_on_sale()

        while True:
            orders = self.gaijin.get_my_orders()
            sell_orders = list(filter(lambda order: order['type'] == 'SELL', orders))

            if len(sell_orders) == 0:
                print('No more sell orders left')
                break

            for sell_order in sell_orders:
                market_hash_name = sell_order['market']
                order_id = sell_order['id']
                pair_id = sell_order['pairId']
                amount = int(sell_order['amount'])
                setted_order_price = int(sell_order['localPrice'])
                
                item_curr_orders = self.gaijin.get_item_orders(TradeGaijin.WAR_THUNDER_APP_ID, market_hash_name)
                min_sell_order_price = item_curr_orders['SELL'][0][0]
                # if len(item_curr_orders['BUY'][0]) == 0:
                #     max_buy_order_price = 0
                # else:
                #     max_buy_order_price = item_curr_orders['BUY'][0][0]

                if min_sell_order_price == setted_order_price:
                        print(f'Do nothing with {market_hash_name}, it\'s good')
                elif min_sell_order_price < setted_order_price:
                        new_sell_order_price = TradeGaijin.get_seller_receive_price(min_sell_order_price - 100)
                        print(f'Relisting {market_hash_name} {amount}x, new sell order price: {min_sell_order_price - 100}')
                        self.gaijin.relist_sell_order(TradeGaijin.WAR_THUNDER_APP_ID, pair_id, order_id,
                                                        market_hash_name, min_sell_order_price-100, amount)
            
            time.sleep(180)

    def start_auto_trading(self, *items):
        POLLING_INTERVAL_SECONDS = 180
        REFRESHING_PRICES_INTERVAL_SECONDS = 3 * 60 * 60 # 3 hours in seconds
        set_expected_prices = False

        count = 0

        while True:
            if count >= REFRESHING_PRICES_INTERVAL_SECONDS / POLLING_INTERVAL_SECONDS or not set_expected_prices:
                if len(items) != 0:
                    self.set_item_expected_prices(AutoTrader.MAX_ITEM_SEARCH_COUNT, items=list(items))
                else:
                    self.set_item_expected_prices(AutoTrader.MAX_ITEM_SEARCH_COUNT)

                count = 0
                set_expected_prices = True


            # if last sale has happened more than 2 hours ago or there are too many newly bought items, 
            # sell the whole inventory and start again
            # now = datetime.now()
            # if (self._last_ex_sell_order_dt is not None and now - self._last_ex_sell_order_dt >= timedelta(hours=2)) or \
            #         len(self.new_bought_items) > 5:
            #     self.clear()
            #     self.refresh_sell_orders()
            #     count = 0
            #     set_expected_prices = False
            #     continue

            self.refresh_orders()
            self.set_new_sell_orders()
            self.set_new_buy_orders()

            count += 1
            time.sleep(POLLING_INTERVAL_SECONDS)

    
    def start_auto_trading_specific_items(self, items_to_trade: list):
        items = []
        for item in items_to_trade:
            items.append({
                'hash_name': item
            })
        
        self.set_item_expected_prices(AutoTrader.MAX_ITEM_SEARCH_COUNT, items=items)
        self.start_auto_trading(*items)
