import yaml
import os

def get_config() -> dict:
    """
    Get yaml config as dict
    """
    
    dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.abspath(f'{dir}/../config.yaml')
    with open(path, 'r') as file:
        config = yaml.safe_load(file)
        return config
