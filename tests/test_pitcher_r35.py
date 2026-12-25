"""K-R3-5 chronological and mathematical regression checks."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from pitcher_r35_prepare import add_lags, components
from pitcher_r35_evaluate import pitcher_strata_boot


class PitcherHistoryTests(unittest.TestCase):
    def test_no_cross_appearance(self):
        x=pd.DataFrame({"app":["a","a","b","b"],"value":[1,2,3,4]})
        got=add_lags(x,"app",["value"],1).value_L1.to_numpy()
        np.testing.assert_equal(got,[np.nan,1,np.nan,3])

    def test_weighting_uses_most_recent_first(self):
        x=pd.DataFrame({f"{a}_L{i}":[float(i) if a=="W" else -float(i)]
                        for a in ["W","R"] for i in range(1,6)})
        got=components(x)
        self.assertAlmostEqual(got.W5.iat[0],sum(i*.7**(i-1) for i in range(1,6)))
        self.assertEqual(got.F.iat[0],0)
        self.assertAlmostEqual(got.Rneg.iat[0],got.Wpos.iat[0])

    def test_missing_history_stays_missing(self):
        x=pd.DataFrame({f"{a}_L{i}":[0 if i<5 else np.nan]
                        for a in ["W","R"] for i in range(1,6)})
        self.assertTrue(components(x).F.isna().all())

    def test_pitcher_bootstrap_has_between_pitcher_variation(self):
        x=pd.DataFrame([(pid,str(pid),label,(pid%2) if label else 0)
                        for pid in range(30) for label in [0,1]],
                       columns=["pitcher_id","stratum","exposure","Y"])
        got=pitcher_strata_boot(x,"exposure","Y")
        self.assertAlmostEqual(got["effect"],.5)
        self.assertLess(got["ci_low"],.5)
        self.assertGreater(got["ci_high"],.5)

    def test_no_inference_for_sparse_matched_groups(self):
        x=pd.DataFrame({"pitcher_id":[1,1],"stratum":["a","a"],"exposure":[0,1],"Y":[0,1]})
        self.assertIsNone(pitcher_strata_boot(x,"exposure","Y"))
