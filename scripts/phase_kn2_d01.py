"""Exploratory D01 follow-up, separate from the original comparison families."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from phase_kn2_analysis import act, adjust, csv
from phase_kn2_input import KEY, build, load
from phase_kn2_models import histories, targets


def followup(base, out):
    # Reuse the physical train gate and the already-fitted baseline predictions.
    with TemporaryDirectory() as temporary:
        staging = Path(temporary)
        train, inputs = load(base, staging)
        data = build(train, inputs, staging)
    predictions = pd.read_csv(out / 'forward_predictions.csv.gz', usecols=KEY + ['p_start'])
    data = data.merge(predictions, on=KEY, validate='one_to_one')
    histories(data, ['half_id'], 'reach', [1, 2])
    data['last_reach'] = data.reach_l1
    # Exact half-inning continuation holds for both the outcome and the actor IDs.
    actor = data.copy()
    actor['batter_start'] = targets(data, 'batter_start', 1)
    actor['pitcher_start'] = targets(data, 'pitcher_start', 1)
    same_ids = actor.batter_start.notna() & actor.pitcher_start.notna()
    success = data.reach.eq(1) & data.p_start.notna()
    unexpected = (success & data.p_start.lt(.25), success & data.p_start.ge(.25))
    rows = []
    for design, groups in [('unexpected_success', unexpected), ('repeat_reach_future_ids', None)]:
        for endpoint in ('first_swing','reach'):
            y = targets(data, endpoint, 1).where(data.eligible & data.block.ge(3) & same_ids)
            estimate, _ = act(actor, y, f'D01-{design}-{endpoint}', groups)
            estimate.update(contrast=design, endpoint=endpoint,
                            dependence='game clusters plus next-PA batter and pitcher clusters')
            rows.append(estimate)
    csv(out, 'd01_followup', adjust(rows, 'BH', planned=4))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('base', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    followup(args.base, args.out)
