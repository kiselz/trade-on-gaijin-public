import math
import random
import os
import json

def open_json(filename):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + '/..' + f'/{filename}'

    with open(file_path, 'r') as file:
        return json.load(file)

def save_json(object, filename):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + '/..' + f'/{filename}'

    with open(file_path, 'w') as file:
        json.dump(object, file)

def rand_min_max(min: int, max: int):
    min = math.ceil(min);
    max = math.floor(max);
    return math.floor(random.random() * (max - min + 1)) + min;

def get_local_mins_maxs(values: list):
    local_mins = []
    local_maxs = []
    for index in range(1, len(values)-1):
        left_value = values[index-1][0]
        curr_value = values[index][0]
        right_value = values[index+1][0]

        if curr_value > left_value and curr_value > right_value:
            local_maxs.append(values[index])
        elif curr_value < left_value and curr_value < right_value:
            local_mins.append(values[index])

    return {
        'local_mins': local_mins,
        'local_maxs': local_maxs
    }

def get_average(values: list[tuple[int, int]]):
    # values format: [(price, quantity), ...]
    
    total_price = 0
    total_quantity = 0
    for value in values:
        total_price += value[0] * value[1]
        total_quantity += value[1]
    
    return int(total_price / total_quantity)
