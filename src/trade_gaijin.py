import requests
from requests.packages.urllib3.exceptions import InsecureRequestWarning
import time
import copy
import jwt
from .utils import rand_min_max, save_json
from .config import get_config
from typing import Literal
from datetime import datetime



requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class TradeGaijin:
    MARKET_BASE_URL = 'https://market-proxy.gaijin.net/'
    WALLET_BASE_URL = 'https://wallet.gaijin.net/'

    APP_ID = 1165
    WAR_THUNDER_APP_ID = 1067
    CRSED_APP_ID = 1133

    FEE = 0.15

    
    def __init__(self):
        config = get_config()
        self.auth_token = config['auth_token']
        self.session = requests.session()
        self.session.headers['user-agent'] = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36'

    def make_request(self, put_auth_token_to_body: bool = True, **kwargs):
        debug_enabled = {
            'proxies': {
                "http": "http://127.0.0.1:8080/",
                "https": "https://127.0.0.1:8080/",
            },
            'verify': False,
        }
        # kwargs.update(debug_enabled)


        if put_auth_token_to_body:
            payload = jwt.decode(self.auth_token, algorithms='EdDSA', options={"verify_signature": False})
            exp_ts = payload['exp']
            exp_dateteime = datetime.fromtimestamp(exp_ts)
            curr_dateteime = datetime.now()

            # print(f'jwt payload: {payload}')
            # print(f'exp datetime = {exp_dateteime}')

            if exp_dateteime <= curr_dateteime:
                raise Exception('Auth token is expired! Please refresh it')

            if kwargs.get('data') is not None:
                kwargs['data'].update({
                    'token': self.auth_token
                })
            else:
                kwargs['data'] = {
                    'token': self.auth_token
                }
        
        while True:
            try:
                r = self.session.request(**kwargs)
                return r.json()
            except (requests.exceptions.JSONDecodeError, requests.exceptions.ConnectionError):
                time.sleep(3)
    
    @staticmethod
    def get_url(base_url: Literal['market', 'wallet'], endpoint: str):
        if base_url == 'market':
            return TradeGaijin.MARKET_BASE_URL + endpoint
        elif base_url == 'wallet':
            return TradeGaijin.WALLET_BASE_URL + endpoint

    @staticmethod
    def generate_transactid():
        return rand_min_max(1000000, 1000000000000000)
    
    @staticmethod
    def get_seller_receive_price(price: int):
        receive_price = price * (1 - TradeGaijin.FEE)
        receive_price -= receive_price % 100
        return int(receive_price)


    def get_my_orders(self):
        url = TradeGaijin.get_url('market', 'web')

        data = {
            'action': 'cln_get_user_open_orders',
            'appid': TradeGaijin.APP_ID,
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['response']

    def get_item_orders(self, app_id: int, market_name: str):
        url = TradeGaijin.get_url('market', 'web')

        data = {
            'action': 'cln_books_brief',
            'appid': app_id,
            'market_name': market_name,
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['response']
    
    def get_item_sale_stat(self, app_id: int, market_hash_name: str):
        url = TradeGaijin.get_url('market', 'web')

        data = {
            'action': 'cln_get_pair_stat',
            'appid': app_id,
            'market_name': market_hash_name,
            'currencyid': 'gjn'
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['response']
    
    def get_balance(self):
        url = TradeGaijin.get_url('wallet', 'GetBalance')

        additional_header = {
            'Authorization': f'BEARER {self.auth_token}'
        }

        while True:
            r = self.make_request(method='get', url=url, 
                                  headers=additional_header, 
                                  put_auth_token_to_body=False)
            if r.get('balance') is not None:
                return r['balance']
        
            time.sleep(3)

    def search_market(self, app_id: int, skip: int, count: int = 26, text: str = ''):
        url = TradeGaijin.get_url('market', 'web')

        data = {
            'action': 'cln_market_search',
            'appid': TradeGaijin.APP_ID,
            'skip': skip,
            'count': count,
            'text': text,
            'language': 'en_US',
            'options': 'any_sell_orders;include_marketpairs',
            'appid_filter': app_id,
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['response']['assets']

    def create_buy_order(self, app_id: int, market_name: str, amount: int, price: int):
        url = TradeGaijin.get_url('market', 'web')

        transactid = TradeGaijin.generate_transactid()
        req_ts = int(time.time() * 1000)
        agree_ts = req_ts - 1000

        data = {
            'action': 'cln_market_buy',
            'transactid': transactid,
            'reqstamp': req_ts,
            'appid': app_id,
            'market_name': market_name,
            'amount': amount,
            'currencyid': 'gjn',
            'price': price,
            'agree_stamp': agree_ts,
            'privateMode': True,
        }
        r = self.make_request(method='post', url=url, data=data)

    def relist_buy_order(self, app_id: int, pair_id: int, order_id: int, market_hash_name: str, 
                         new_price: int, new_amount: int):
        self.cancel_order(pair_id, order_id)
        self.create_buy_order(app_id, market_hash_name, new_amount, new_price)

    def create_sell_order(self, app_id: int, asset_id: int, amount: int, price: int):
        url = TradeGaijin.get_url('market', 'web')

        transactid = TradeGaijin.generate_transactid()
        req_ts = int(time.time() * 1000)
        agree_ts = req_ts - 1000
        seller_should_get = TradeGaijin.get_seller_receive_price(price)

        data = {
            'action': 'cln_market_sell',
            'transactid': transactid,
            'reqstamp': req_ts,
            'appid': app_id,
            'assetid': asset_id,
            'contextid': 1,
            'amount': amount,
            'currencyid': 'gjn',
            'price': price,
            'seller_should_get': seller_should_get,
            'agree_stamp': agree_ts,
            'privateMode': True,
        }
        r = self.make_request(method='post', url=url, data=data)

    def relist_sell_order(self, app_id: int, pair_id: int, order_id: int, market_hash_name: int, 
                         new_price: int, new_amount: int):
        self.cancel_order(pair_id, order_id)

        assets = self.get_my_assets(app_id)
        item_assets = list(filter(lambda entry: entry['market_hash_name'] == market_hash_name, assets))
        item_assets = item_assets[:new_amount]
        for item_asset in item_assets:
            self.create_sell_order(app_id, item_asset['asset_id'], new_amount, new_price)

    def cancel_order(self, pair_id: int, order_id: int):
        url = TradeGaijin.get_url('market', 'market')

        transactid = TradeGaijin.generate_transactid()
        req_ts = int(time.time() * 1000)

        data = {
            'action': 'cancel_order',
            'appid': TradeGaijin.APP_ID,
            'transactid': transactid,
            'reqstamp': req_ts,
            'pairId': pair_id,
            'orderId': order_id,
        }
        r = self.make_request(method='post', url=url, data=data)

    def get_trade_history(self):
        url = TradeGaijin.get_url('market', 'web')

        data = {
            'action': 'cln_get_user_trade_history',
            'appid': TradeGaijin.APP_ID,
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['response']

    def get_avg_buy_price(self, market_name: str, amount: int):
        trade_history = self.get_trade_history()[::-1]

        market_name_trade_history = list(filter(
            lambda entry: entry['market'] == market_name and entry['type'] == 'BUY', 
            trade_history))
        if len(market_name_trade_history) == 0:
            return 0
        
        market_name_trade_history_copy = copy.copy(market_name_trade_history)
        count_added = 0
        for index, entry in enumerate(market_name_trade_history):
            done_amount = int(entry['doneAmount'])
            if done_amount > 1:
                market_name_trade_history_copy.pop(index)
                for _ in range(done_amount):
                    market_name_trade_history_copy.insert(count_added + index, entry)
                    market_name_trade_history_copy[count_added + index]['doneAmount'] = 1
                count_added += done_amount - 1

        market_name_trade_history_copy = market_name_trade_history_copy[:amount]
        buy_prices = list(map(lambda entry: entry['normalPrice'] / 10000, market_name_trade_history_copy))

        avg_buy_price = int(sum(buy_prices) / amount)
        avg_buy_price -= avg_buy_price % 100
        return avg_buy_price


    def get_my_assets(self, app_id: int):
        assets = []
        item_def_ids = self.get_context_contents(app_id)
        for item_def_id in item_def_ids:
            asset_id = item_def_id['id']
            asset_info = self.get_asset_class_info(app_id, item_def_id['class'][0]['value'])
            market_name = asset_info['market_name']
            market_hash_name = asset_info['market_hash_name']

            assets.append({
                'asset_id': asset_id,
                'market_name': market_name,
                'market_hash_name': market_hash_name
            })
        return assets

    def get_context_contents(self, app_id: int):
        url = TradeGaijin.get_url('market', 'assetAPI')

        data = {
            'action': 'GetContextContents',
            'appid': app_id,
            'contextid': 1,
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['result']['assets']
    
    def get_asset_class_info(self, app_id: int, class_value: int, class_name: str = '__itemdefid'):
        url = TradeGaijin.get_url('market', 'assetAPI')

        data = {
            'action': 'GetAssetClassInfo',
            'appid': app_id,
            'language': 'en_US',
            'class_name0': class_name,
            'class_value0': class_value,
            'class_count': 1
        }

        r = self.make_request(method='post', url=url, data=data)
        return r['result']['asset']

    def scrape_item_names(self):
        """
        Scrape item names and save them in json as an dictionary with market_hash_name as a key
        """
        print('scrapping item names')
        items_count = 0
        assets = self.search_market(TradeGaijin.WAR_THUNDER_APP_ID, items_count)
        item_names = {}
        while len(assets) != 0:
            for asset in assets:
                hash_name = asset['hash_name']
                name = asset['name']
                item_names[hash_name] = name
                print(f'hash name = {hash_name}, name = {name}')
            items_count += 25
            assets = self.search_market(TradeGaijin.WAR_THUNDER_APP_ID, items_count)

        print('done with scraping, saving data to item_names.json')
        save_json(item_names, 'item_names.json')
