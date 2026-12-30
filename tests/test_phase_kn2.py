"""Development-only data-contract and arithmetic tests."""
import argparse
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'scripts'))
from phase_kn2_input import location,FILES,daily_prior,blocks
from phase_kn2_models import targets,histories
from phase_kn2_analysis import adjust,clustered
RESULT=Path(sys.argv.pop(1)) if __name__=='__main__' and len(sys.argv)>1 else None

class Contract(unittest.TestCase):
    def test_location_rejects_unapproved_and_links(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            with self.assertRaises(PermissionError):location(d,'final360')
            p=location(d,'seq')
            p.parent.mkdir(parents=True)
            p.symlink_to(d/'dummy_future')
            with self.assertRaises(PermissionError):location(d,'seq')

    def test_all_source_schemas_explicit(self):
        for version,table,sha,n,cols in FILES.values():
            self.assertEqual(len(sha),64)
            self.assertIn('game_pk',cols.split())
            self.assertFalse(any(x in cols.lower() for x in ('speed','velocity','future','until_next')))

    def test_no_same_day_ability(self):
        t=pd.DataFrame(dict(actor=[1,1,1,1,2],game_date=['1','1','2','2','2'],z=[1,1,0,1,1]))
        p=daily_prior(t,'actor','z')
        np.testing.assert_allclose(p,[.32,.32,11.6/32,11.6/32,.32])

    def test_clock_does_not_fill_gaps_or_cross_halves(self):
        f=pd.DataFrame(dict(half_id=[1,1,1,2],half_inning_pa_index=[1,2,4,1],at_bat_number=[1,2,4,5],y=[.5,1.,0.,1.]))
        y=targets(f,'y',1)
        self.assertEqual(y.iloc[0],1.)
        self.assertTrue(y.iloc[1:].isna().all())
        histories(f,['half_id'],'y',[1,2])
        self.assertEqual(f.y_mean2.iloc[1],.75)
        self.assertTrue(np.isnan(f.y_mean2.iloc[2]))
        self.assertTrue(np.isnan(f.y_mean2.iloc[3]))

    def test_hold_preserves_multiplicity(self):
        x=adjust([dict(p=.03),dict(status='hold')],'Holm',2)
        self.assertEqual(x[0]['q'],.06)

    def test_day_ties_never_split(self):
        f=pd.DataFrame(dict(game_date=[str(i) for i in range(1,10) for j in range(3)]))
        b=blocks(f)
        self.assertEqual(b.index.nunique(),9)
        self.assertTrue(set(b)<=set(range(1,6)))

@unittest.skipIf(RESULT is None,'pass new KN2 output path')
class Evidence(unittest.TestCase):
    def load(self,name):return pd.read_csv(RESULT/(name+'.csv'))
    def test_training_dates(self):
        a=self.load('training_timing_extended')
        self.assertTrue((a.latest_fit<a.earliest_eval).all())
        sub=a[a.latest_calibration.notna()]
        self.assertTrue(((sub.latest_fit<sub.latest_calibration)&(sub.latest_calibration<sub.earliest_eval)).all())
        self.assertEqual(self.load('folds').games.sum(),1705)

    def test_matched_denominators_and_splits(self):
        d=self.load('history_prediction_comparison')
        for _,g in d[d.scope.eq('matched')].groupby('block'):
            self.assertEqual(g.n.nunique(),1)
            self.assertEqual(set(g.model),{'M2','M3','M4','M5'})
        inputs=self.load('inputs')
        self.assertTrue(inputs.partition.eq('train').all())
        self.assertEqual(len(inputs),len(FILES))
        self.assertTrue(inputs.path.str.endswith('/train.csv').all())
    def test_io_and_discovery(self):
        a=self.load('frozen_conditions')
        self.assertLessEqual(len(a),3)
        self.assertTrue(a.source.eq('B3/B4 only').all())
        b=self.load('internal_evaluation')
        self.assertTrue(b.source.str.startswith('B5').all())
        o=self.load('observation_flow')
        self.assertTrue(o.observed.is_monotonic_decreasing)
        self.assertEqual(o.iloc[2].history_observed,47)

if __name__=='__main__':
    unittest.main(verbosity=2)
