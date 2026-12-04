"""Regression checks for strata, clustered uncertainty, units and held-out isolation."""
from pathlib import Path
import json,subprocess,sys,tempfile,unittest
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/exploration'))
from comparison import compare,bh_adjust
from dataset import Dataset

class ComparisonTests(unittest.TestCase):
    def make_confounded(self):
        rows=[]
        for stratum,group,n in [('low',1,2),('low',0,8),('high',1,8),('high',0,2)]:
            for _ in range(n):rows.append(dict(state=stratum,exposure=group,outcome=float(stratum=='high'),game_pk=len(rows)//2))
        return pd.DataFrame(rows)

    def test_state_standardization_removes_composition_difference(self):
        frame=self.make_confounded()
        raw,_,_=compare(frame,[])
        adjusted,weighted,_=compare(frame,['state'],'standardized')
        self.assertAlmostEqual(raw['effect'],.6)
        self.assertAlmostEqual(adjusted['effect'],0.)
        self.assertAlmostEqual(weighted.loc[weighted.exposure.eq(1),'_weight'].sum(),1.)
        self.assertAlmostEqual(weighted.loc[weighted.exposure.eq(0),'_weight'].sum(),1.)

    def test_no_overlap_retains_missing_estimate(self):
        frame=pd.DataFrame(dict(state=['a','a','b','b'],exposure=[1,1,0,0],outcome=[1,0,1,0],game_pk=[1,2,3,4]))
        result,_,_=compare(frame,['state'],'standardized')
        self.assertEqual(result['status'],'insufficient_overlap')
        self.assertTrue(np.isnan(result['effect']))

    def test_empty_data_is_a_recorded_failure(self):
        frame=pd.DataFrame(columns=['state','exposure','outcome','game_pk'])
        result,_,_=compare(frame,['state'],'standardized')
        self.assertEqual(result['status'],'insufficient_data')

    def test_missing_outcome_is_not_failure_or_zero(self):
        frame=self.make_confounded();frame.loc[0,'outcome']=np.nan
        result,_,_=compare(frame,[])
        self.assertEqual(result['n_A_before'],9)
        self.assertEqual(result['n_B_before'],10)

    def test_duplicate_rows_in_same_game_do_not_add_independent_precision(self):
        frame=self.make_confounded()
        raw,_,_=compare(frame,[])
        repeated=pd.concat([frame,frame],ignore_index=True)
        doubled,_,_=compare(repeated,[])
        self.assertAlmostEqual(raw['effect'],doubled['effect'])
        self.assertAlmostEqual(raw['se'],doubled['se'])

    def test_bh_with_missing_tests(self):
        adjusted=bh_adjust([.01,.04,.03,np.nan])
        np.testing.assert_allclose(adjusted[:3],[.03,.04,.04])
        self.assertTrue(np.isnan(adjusted[-1]))

class IsolationTests(unittest.TestCase):
    def test_test_Y_never_enters_analysis(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);stage=root/'research_pa_2026_build/metric_build_20261127';stage.mkdir(parents=True)
            pd.DataFrame(dict(game_pk=[1,2,3],dataset_split=['train','validation','test'])).to_csv(stage/'game_split_2026.csv',index=False)
            source=root/'y.csv';pd.DataFrame(dict(game_pk=[1,2,3],Y=[1,888,999])).to_csv(source,index=False)
            dataset=Dataset(root,root/'eda_hypothesis_build_test')
            actual=dataset.read(source,outcomes=True)
            self.assertEqual(actual.Y.tolist(),[1])
            self.assertEqual(dataset.loaded_outcome_games,{1})
            with self.assertRaises(ValueError):dataset.read(source,outcomes=True,partition='test')
            with self.assertRaises(ValueError):dataset.read(source,outcomes=True,partition='validation')

    def test_existing_stage_output_is_protected(self):
        with tempfile.TemporaryDirectory() as folder:
            settings=Path(folder)/'settings.json';settings.write_text(json.dumps({'data_root':folder}))
            for name in ['state_build_20261127','supplement_build_20261127']:
                command=[sys.executable,str(ROOT/'scripts/run_phase_f.py'),'--config',str(settings),'--output',str(Path(folder)/name)]
                result=subprocess.run(command,capture_output=True,text=True)
                self.assertEqual(result.returncode,2)
                self.assertFalse((Path(folder)/name).exists())

if __name__=='__main__':unittest.main()
