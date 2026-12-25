"""Synthetic regression tests for the event-only redesign and planning math."""
from pathlib import Path
import sys
import unittest

import pandas as pd

local = Path(__file__).resolve().parent
for directory in (local, local.parent / "scripts"):
    sys.path.insert(0, str(directory))
import phase_k_n0_pre_11_16_audit as audit


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = pd.DataFrame({
            "s":[1,1,1,2,2,2,2,2,3,None],
            "group":["E","E","C","E","C","C","C","C","E","C"],
        })

    def test_structural_zero_is_excluded(self):
        full,matched,cells,counts=audit.stratify(self.fixture,["s"],1)
        self.assertEqual((len(full),len(matched),len(cells)),(9,8,2))
        self.assertEqual(dict(matched.group.value_counts()),{"E":3,"C":5})

    def test_demanding_two_in_each_arm_can_remove_all(self):
        _,matched,cells,_=audit.stratify(self.fixture,["s"],2)
        self.assertTrue(cells.empty and matched.empty)

    def test_pooled_weights_sum_and_ess_bounds(self):
        _,_,_,counts=audit.stratify(self.fixture,["s"],1)
        for group,sub in counts.groupby("group"):
            weights=sub.rename(columns={"pooled":"weight"})
            self.assertAlmostEqual((sub.n*sub.pooled).sum(),1.)
            self.assertLessEqual(audit.kish(weights),float(sub.n.sum()))
            self.assertGreater(audit.kish(weights),0.)

    def test_exact_matching_capacity_uses_smaller_cell_arm(self):
        _,_,cells,_=audit.stratify(self.fixture,["s"],1)
        self.assertEqual(cells[["E","C"]].min(axis=1).sum(),2)


class PlanningTests(unittest.TestCase):
    def test_old_rounded_mde_reproduces(self):
        for a,b,p,target in [(1051,268,.35,15.08),(15788,10344,.32,2.72),(3608,9979,.32,4.24)]:
            result=audit.bisect_target(lambda d:audit.legacy_power(a,b,p,d,.05/3,2),.35,.8)
            self.assertAlmostEqual(result*100,target,2)

    def test_unequal_n_is_more_costly(self):
        eq=audit.required_factor(1000,1000,.32,.03,.05,.8,2,2)
        split=audit.required_factor(1700,300,.32,.03,.05,.8,2,2)
        self.assertGreater(split,eq)

    def test_effect_direction_and_infeasible_boundary(self):
        for sign in (-1,1):
            self.assertLessEqual(audit.directional(1000,800,.32,.03,.05,1,2),
                                 audit.planned_power(1000,800,.32,sign*.03,.05,1,2))
        self.assertIsNone(audit.directional(12,10,.32,.35,.05,1,2))

    def test_required_factor_inverts_power(self):
        f=audit.required_factor(1000,800,.32,.03,.05/3,.8,2,2)
        self.assertAlmostEqual(audit.directional(1000*f,800*f,.32,.03,.05/3,2,2),.8,4)


if __name__=="__main__":
    unittest.main()
