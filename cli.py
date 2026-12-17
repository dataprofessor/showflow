import argparse
from . import credentials, stock_voice
from .api import Narration

def main():
    parser=argparse.ArgumentParser(prog='showflow', description='Manage Showflow narration voices and credentials.')
    from importlib.metadata import version
    parser.add_argument('--version', action='version', version='Showflow '+version('showflow'))
    parser.add_argument('action',choices=['configure','download','voices','clear-cache'])
    action=parser.parse_args().action
    if action=='configure':
        credentials.configure()
    elif action=='download':
        stock_voice.download()
    elif action=='voices':
        print(*Narration.voices(),sep='\n')
    else:
        Narration.clear_cache()
