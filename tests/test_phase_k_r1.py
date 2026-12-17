"""Pure aggregation tests: no model fitting or prediction."""
from pathlib import Path
import importlib.util, unittest, ast
import pandas as pd
p=Path(__file__).resolve().parents[1]/'scripts/run_phase_k_r1.py'
s=importlib.util.spec_from_file_location('kr1',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class DiagnosticTests(unittest.TestCase):
    def test_primary_metric_one_per_spec(self):
        r=pd.DataFrame([dict(series_id='a',primary_metric='log_loss')]);f=pd.DataFrame([dict(series_id='a',metric='brier'),dict(series_id='a',metric='log_loss')]);self.assertEqual(m.primary_rows(r,f).metric.tolist(),['log_loss'])
    def test_missing_metric_rejected(self):
        with self.assertRaises(ValueError):m.primary_rows(pd.DataFrame([dict(series_id='a',primary_metric='log_loss')]),pd.DataFrame([dict(series_id='a',metric='brier')]))
    def test_duplicate_primary_rejected(self):
        with self.assertRaises(ValueError):m.primary_rows(pd.DataFrame([dict(series_id='a',primary_metric='log_loss')]),pd.DataFrame([dict(series_id='a',metric='log_loss')]*2))
    def test_missing_stability_is_unrun(self):self.assertEqual(m.status_period(pd.DataFrame()),'未実施')
    def test_stability_failed(self):self.assertEqual(m.status_period(pd.DataFrame(dict(sign_agreement=[.9,.7,.9],spearman=[.6,.6,.6]))),'基準未達')
    def test_stability_passed(self):self.assertEqual(m.status_period(pd.DataFrame(dict(sign_agreement=[.8]*3,spearman=[.5]*3))),'基準内')
    def test_stability_incomplete(self):self.assertEqual(m.status_period(pd.DataFrame(dict(sign_agreement=[.9],spearman=[.6]))),'不完全')
    def test_weighted_loss(self):
        d=pd.DataFrame(dict(y_true=[0.,1.],p=[.2,.8],den=[1,3]));self.assertAlmostEqual(m.primary_loss(d,'p','log_loss'),-.25*__import__('math').log(.8)-.75*__import__('math').log(.8))
    def test_rmse_not_row_rmse(self):self.assertAlmostEqual(m.primary_loss(pd.DataFrame(dict(y_true=[0.,4.],p=[0.,0.],den=[1.,1.])),'p','rmse'),8**.5)
    def test_unlike_Y_rejected(self):
        a=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],pitch_number=[0],y_true=[0],den=[1]));b=a.assign(y_true=1)
        with self.assertRaises(ValueError):m.same_target(a,b)
    def test_unlike_denominator_rejected(self):
        a=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],pitch_number=[0],y_true=[0],den=[1]));b=a.assign(den=2)
        with self.assertRaises(ValueError):m.same_target(a,b)
    def test_no_training_or_inference_calls(self):
        tree=ast.parse(p.read_text());bad=[n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in {'fit','fit_transform','partial_fit','predict','predict_proba'}];self.assertEqual(bad,[])

    def test_reporter_has_no_training_or_inference_calls(self):
        reporter=Path(__file__).resolve().parents[1]/'scripts/report_phase_k_r1.py'
        tree=ast.parse(reporter.read_text());bad=[n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in {'fit','fit_transform','partial_fit','predict','predict_proba'}];self.assertEqual(bad,[])
