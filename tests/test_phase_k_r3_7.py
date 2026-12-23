"""Independent tests for temporal features and frozen paired comparisons."""
import sys,unittest,json
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_phase_k_r3_7 import recur,half_life
from supplement_phase_k_r3_7 import classify
O=Path('/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_7_temporal_momentum_design_20261224')

class TemporalTests(unittest.TestCase):
    def test_endpoints(self):
        x=np.array([1.,-2,3])
        np.testing.assert_allclose(recur(x,0)[1],x)
        np.testing.assert_allclose(recur(x,1)[1],np.cumsum(x))

    def test_impulse(self):
        np.testing.assert_allclose(recur([1,0,0,0],.8)[1],.8**np.arange(4))
        self.assertAlmostEqual(.8**half_life(.8),.5)
        self.assertTrue(np.isinf(half_life(1)))

    def test_unknown(self):
        pre,post,weight=recur([1,np.nan,2,3],.8)
        self.assertTrue(np.isnan(post[1]) and np.isnan(pre[2]))
        self.assertEqual(post[2],2)

    def test_runner_only_clock(self):
        np.testing.assert_allclose(recur([1,2,3],.5,[1,0,1])[1],[1,3,4.5])

    def test_linearity(self):
        w=np.array([1.,2,-1]);r=np.array([2.,-3,1])
        np.testing.assert_allclose(recur((w+r)/2,.8)[1],(recur(w,.8)[1]+recur(r,.8)[1])/2)

    def test_reset(self):
        np.testing.assert_allclose(recur([1,2,3],.8,reset=[False,False,True])[1],[1,2.8,3])

    def test_online_confirmation(self):
        np.testing.assert_allclose(classify([2,2,2,0,-2,-2,-2],1,.5,3),[0,0,1,0,0,0,-1])

    def test_hysteresis(self):
        np.testing.assert_allclose(classify([0,2,.7,.4,-2,np.nan,2],1,.5),[0,1,1,0,-1,np.nan,1],equal_nan=True)

    def test_five_lags(self):
        d=pd.read_csv(O/'temporal_features.csv.gz',usecols=['fixed_5']+[f'lag_{k}' for k in range(1,6)])
        d=d[d.fixed_5.notna()];np.testing.assert_allclose(d.fixed_5,d[[f'lag_{k}' for k in range(1,6)]].sum(axis=1,min_count=5),atol=1e-10)

    def test_fixed_split(self):
        v=pd.read_csv(O/'allowed_games.csv')
        self.assertEqual(v.dataset_split.value_counts().to_dict(),{'train':1705,'validation':364})
        self.assertTrue(v.game_pk.is_unique)

    def test_paired_comparisons(self):
        d=pd.read_csv(O/'prediction_comparisons.csv')
        np.testing.assert_allclose(d.difference,d.h_loss-d.s_loss,atol=1e-10)
        self.assertTrue(d.q_value.between(0,1).all())

    def test_fixed_origin_m_formula(self):
        d=pd.read_csv(O/'fixed_origin_predictions.csv.gz')
        self.assertFalse(d.duplicated(['game_pk','at_bat_number','domain','h']).any())
        np.testing.assert_allclose(d.M_new,d.p_SF-d.p_S,atol=1e-10)
        np.testing.assert_allclose(d.M_old,d.p_SH-d.p_S,atol=1e-10)
        np.testing.assert_allclose(d.M_incremental,d.p_SHF-d.p_SH,atol=1e-10)
if __name__=='__main__':unittest.main()
