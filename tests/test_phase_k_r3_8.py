import unittest,sys,json
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_phase_k_r3_8 import boot,selected_feature
from run_phase_k_r3_7 import recur
from bootstrap_phase_k_r3_8 import fit_offset
O=Path('/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_8_full_formula_validation_20261224')
class FormulaValidation(unittest.TestCase):
    def test_alpha_endpoints(self):
        d=pd.DataFrame({'W_rho0.7':[1.,-2.],'R_rho0.7':[3.,4.]})
        np.testing.assert_allclose(selected_feature(d,.7,1),d['W_rho0.7'])
        np.testing.assert_allclose(selected_feature(d,.7,0),d['R_rho0.7'])
    def test_same_rho_linear(self):
        w=np.array([2.,1.,-3]);r=np.array([-.5,4,1.])
        np.testing.assert_allclose(recur(.5*w+.5*r,.7)[1],.5*(recur(w,.7)[1]+recur(r,.7)[1]))
    def test_paired_bootstrap(self):
        y=np.array([0,1,0,1,0,1]);s=np.repeat(.5,6);h=np.where(y==1,.7,.3);z=boot(y,s,h,[1,1,2,2,3,3],'binary')
        self.assertEqual(z['bootstrap'],1000);self.assertLess(z['difference'],0);self.assertAlmostEqual(z['difference'],z['h_loss']-z['s_loss'])
    def test_offset_constant(self):
        self.assertEqual(fit_offset(np.zeros(4),np.ones(4),np.array([0,1,0,1]))[0],0)
    def test_fold_time(self):
        d=pd.read_csv(O/'fold_scales.csv');self.assertTrue(d.fit_through.lt(d.validation_from).all())
    def test_fixed_split(self):
        d=pd.read_csv(O/'allowed_games.csv');self.assertEqual(d.dataset_split.value_counts().to_dict(),{'train':1705,'validation':364})
    def test_all_bootstrap(self):
        d=pd.read_csv(O/'full_pipeline_bootstrap.csv');self.assertEqual(len(d),100);self.assertTrue(d.status.eq('complete').all())
        self.assertTrue(d.alpha.between(0,1).all() and d.rho.between(0,1).all())
    def test_comparisons(self):
        d=pd.read_csv(O/'prediction_comparisons.csv');self.assertTrue(d.bootstrap.eq(1000).all());np.testing.assert_allclose(d.difference,d.h_loss-d.s_loss)
    def test_fixed_m(self):
        d=pd.read_csv(O/'fixed_origin_predictions.csv.gz',usecols=['M_new','p_S','p_SF','M_incremental','p_SH','p_SHF'])
        np.testing.assert_allclose(d.M_new,d.p_SF-d.p_S,atol=1e-10);np.testing.assert_allclose(d.M_incremental,d.p_SHF-d.p_SH,atol=1e-10)
if __name__=='__main__':unittest.main()
