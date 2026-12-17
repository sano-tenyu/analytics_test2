"""Synthetic estimators and temporal/denominator invariants for K-R2."""
import sys,unittest
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from phase_k_r2.core import OffsetCorrection,sign,pair_frame
from phase_k_r2.workflow import choose,ensemble
from phase_k_r2.evaluation import stability,symmetric_lookup,validate_pair,calibration_stats
class KR2Tests(unittest.TestCase):
 def frame(self):return pd.DataFrame(dict(game_pk=[1,1,2,2],at_bat_number=[1,2,1,2],pitch_number=[0]*4,game_date=['2026-04-01']*4,y_true=[0,1,0,1],den=[1]*4,target_at_bat_number=[1,2,1,2]))
 def test_offset_binary_expectation_scale(self):
  x=pd.DataFrame({'x':np.linspace(-1,1,100)});y=(x.x>0).astype(float);base=np.repeat(.2,len(x));model=OffsetCorrection(ColumnTransformer([('x',StandardScaler(),['x'])]),'binary').fit(x,y,np.ones(len(x)),base);p=model.predict(x,base);self.assertTrue(np.all((p>0)&(p<1)));self.assertGreater(p[-1],p[0])
 def test_offset_poisson_nonnegative(self):
  x=pd.DataFrame({'x':np.linspace(-1,1,80)});base=np.repeat(.5,len(x));y=np.where(x.x>0,2.,0.);model=OffsetCorrection(ColumnTransformer([('x',StandardScaler(),['x'])]),'count').fit(x,y,np.ones(len(x)),base);self.assertTrue((model.predict(x,base)>0).all())
 def test_offset_does_not_hide_boundary_with_clipping(self):
  x=pd.DataFrame({'x':[0.,1.,2.]})
  with self.assertRaises(ValueError):OffsetCorrection(ColumnTransformer([('x',StandardScaler(),['x'])]),'binary').fit(x,[0,1,1],[1,1,1],[0.,.5,.9])
 def test_continuous_residual_shift_equivariance(self):
  x=pd.DataFrame({'x':np.linspace(-1,1,30)});y=5+2*x.x;model=OffsetCorrection(ColumnTransformer([('x',StandardScaler(),['x'])]),'continuous').fit(x,y,np.ones(30),np.repeat(5.,30));self.assertLess(np.mean(abs(model.predict(x,np.repeat(5.,30))-y)),.1)
 def test_future_hyperparameter_score_not_used(self):
  d=pd.DataFrame([dict(specification='s',family='linear',side='s',fold=f,variant=v,loss=l) for f,v,l in [(1,'base',2),(1,'strong',1),(2,'base',0),(2,'strong',100)]]);self.assertEqual(choose(d,{'id':'s'},'linear','s',[1]),'strong');self.assertEqual(choose(d,{'id':'s'},'linear','s',[]),'base')
 def test_pair_is_exact_prediction_difference(self):
  q=pair_frame(self.frame(),np.array([.1,.2,.3,.4]),np.array([.2,.4,.6,.8]));self.assertTrue(np.array_equal(q.M,q.p_h-q.p_s))
 def test_denominator_mismatch_rejected(self):
  a=pair_frame(self.frame(),np.repeat(.2,4),np.repeat(.3,4));b=a.copy();b.loc[0,'den']=2
  with self.assertRaises(ValueError):validate_pair(a,b)
 def test_future_missing_not_zero(self):
  a=pair_frame(self.frame(),np.repeat(.2,4),np.repeat(.3,4))
  with self.assertRaises(ValueError):validate_pair(a,a.iloc[:3])
 def test_symmetric_lookup(self):
  t=pd.DataFrame([dict(reference='A',comparison='B',sign_agreement=.7,spearman=.6)]);a=symmetric_lookup(t,'A','B');b=symmetric_lookup(t,'B','A');self.assertEqual(a.sign_agreement,b.sign_agreement)
 def test_stability_direction_is_symmetric(self):
  a=pair_frame(self.frame(),np.repeat(.3,4),np.array([.4,.2,.35,.5]));b=pair_frame(self.frame(),np.repeat(.3,4),np.array([.42,.22,.33,.45]));x=stability(a,b);y=stability(b,a)
  for c in ['sign_agreement','pearson','spearman','mean_absolute_difference','rms_difference','abs_top10_jaccard']:self.assertAlmostEqual(x[c],y[c])
 def test_ensemble_uses_shared_half_weights(self):
  a=pair_frame(self.frame(),np.repeat(.2,4),np.repeat(.4,4));b=pair_frame(self.frame(),np.repeat(.6,4),np.repeat(.5,4));d=ensemble(a,b);np.testing.assert_allclose(d.p_s,.4);np.testing.assert_allclose(d.p_h,.45);np.testing.assert_allclose(d.M,.05)
 def test_constant_calibration_not_zero_slope_success(self):
  a=pair_frame(self.frame(),np.repeat(.3,4),np.repeat(.3,4));r=calibration_stats(a,'p_s','binary');self.assertTrue(np.isnan(r['slope']));self.assertIn('計算不能',r['calibration_status'])
 def test_numerical_zero_distinct_from_sign(self):np.testing.assert_array_equal(sign(np.array([0.,1e-13,-1e-13,1e-3,-1e-3])),[0,0,0,1,-1])
