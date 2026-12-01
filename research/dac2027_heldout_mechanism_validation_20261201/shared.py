from pathlib import Path
import sys

HOME_DIR=Path(__file__).resolve().parent
CORE=HOME_DIR.parent/'dac2027_core_mechanism_validation_20261201'
sys.path.insert(0,str(CORE))
from study import *
from experiment1.participant_methods import features, participants
from experiment2.tree_decomposition import select_counted
from worker import observed
from online import native
from density_repair import generate

def historical_arm(tag):
    return ARCHIVE/'runs/confirmation'/tag/'R'

def context_for(tag):
    return read(historical_arm(tag)/'run.json')['ctx']

def native_adapter():
    return Path(str(DATA)+'_core_20261201')/'research'/CORE.name/'local/native_adapter/src/run_serial_seed_resource_state_analysis_stream_v1.py'
