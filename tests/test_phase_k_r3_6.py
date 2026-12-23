"""Tests of composite identities and historical safety."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_phase_k_r3_6 import composite,li_weight,normalize

O=Path('/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_6_composite_formula_design_20261224')

class FormulaTests(unittest.TestCase):
    def test_endpoint_and_sign(self):
        w=np.array([-2.,0.,1.]);r=np.array([-1.,0.,3.])
        np.testing.assert_allclose(composite(w,r,1),w)
        np.testing.assert_allclose(composite(w,r,0),r)
        np.testing.assert_allclose(composite(-w,-r),-composite(w,r))

    def test_li_zero(self):
        li=np.array([0.,1.,4.,np.nan])
        np.testing.assert_allclose(li_weight(li,0),[1,1,1,1])
        np.testing.assert_allclose(li_weight(li,.5),[0,1,2,np.nan],equal_nan=True)

    def test_li_anchor_and_missing(self):
        w=np.array([1.,-1.,np.nan]);r=np.array([2.,-2.,1.])
        np.testing.assert_allclose(composite(w,r,li=np.ones(3),gamma=.5),composite(w,r),equal_nan=True)
        self.assertTrue(np.isnan(composite(w,r)[-1]))

    def test_normalization(self):
        x=pd.Series([-2.,0.,4.]);ref=pd.Series([-1.,1.,2.,3.])
        for method in ['N01','N02','N04','N05','N06']:
            y,_=normalize(x,ref,method);np.testing.assert_array_equal(np.sign(y),np.sign(x))
        y,_=normalize(x,ref,'N03');self.assertNotEqual(y.iloc[1],0)

    def test_zero_scale(self):
        y,_=normalize(pd.Series([0.,2.]),pd.Series([0.,0.]),'N02')
        self.assertTrue(y.isna().all())

    def test_telescope(self):
        t=pd.read_csv(O/'telescope_audit.csv')
        for name in ['WPA','RE']:
            x=t.loc[t[f'{name}_contiguous'],f'{name}_error']
            self.assertGreater(len(x),0);self.assertLess(x.abs().max(),1e-10)

    def test_fixed_split(self):
        d=pd.read_csv(O/'allowed_games.csv')
        self.assertEqual(d.dataset_split.value_counts().to_dict(),{'train':1705,'validation':364})
        self.assertTrue(d.game_pk.is_unique)

    def test_prediction_loss_arithmetic(self):
        r=pd.read_csv(O/'prediction_comparisons.csv')
        np.testing.assert_allclose(r.difference,r.h_loss-r.s_loss,atol=1e-10)
        self.assertTrue(r.q_value.between(0,1).all())

    def test_paired_reference(self):
        d=pd.read_csv(O/'paired_predictions.csv.gz',usecols=['game_pk','at_bat_number','domain','family','model','Y','prediction','M_new'])
        self.assertFalse(d.duplicated(['game_pk','at_bat_number','domain','family','model']).any())
        key=['game_pk','at_bat_number','domain','family']
        b=d[d.model.eq('B0')][key+['prediction','Y']].rename(columns={'prediction':'baseline','Y':'baseY'})
        j=d.merge(b,on=key,validate='many_to_one')
        self.assertEqual(len(j),len(d))
        np.testing.assert_allclose(j.Y,j.baseY)
        np.testing.assert_allclose(j.M_new,j.prediction-j.baseline,atol=1e-10)

if __name__=='__main__':unittest.main()
