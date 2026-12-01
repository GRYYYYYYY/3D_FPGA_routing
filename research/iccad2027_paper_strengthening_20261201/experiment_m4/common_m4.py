from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
HELD = PROJECT.parent / 'dac2027_heldout_mechanism_validation_20261201'
sys.path.insert(0, str(HELD))
from shared import *
from study import E1, load_pool, inputs
CASES = E1 + ['tpu_like.small.os_s190027', 'tpu_like.small.os_s190029']


def case(tag):
    if tag in E1:
        ctx, file, route = inputs(tag)
        entry = INDEX[tag]
        pool = dict(original=entry['original_pool'], augmented=entry['augmented_pool'], native=entry['native_trees'])
    else:
        ctx = context_for(tag)
        historical = historical_arm(tag)
        entry = read(HELD/'candidate_pool_manifest.json')[tag]
        pool = entry['pool']
        route = Path(read(historical/'last_failure.json')['route'])
        assert sha(route) == entry['native_sha']
        file = None
    return ctx, pool, file, route
