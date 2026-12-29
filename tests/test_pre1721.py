import sys, unittest
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,'scripts')
import pre1721_design as des
import pre1721_sim as sim
root=Path(sys.argv.pop(1)) if __name__=='__main__' else Path('output/phase_k_n0_pre_17_21_20261225')
def table(name):
    return pd.read_csv(root/'tables'/(name+'.csv'))

class Check(unittest.TestCase):
    def test_guard(self):
        for path,name in [(Path('/fake/final360'),'labels'),(des.P,'../hold'),(des.B,'release_speed')]:
            with self.assertRaises(PermissionError): des.read(path,name)
    def test_features(self):
        for name in ('support','covariate_balance_audit'):
            a=table(name)
            self.assertFalse(a.get('cond',a.get('field')).str.contains('speed|velo|球速').any())
    def test_registry(self):
        a=table('registry39')
        self.assertEqual((len(a),a.id.nunique(),table('links73').previous_id.dropna().loc[lambda x:~x.str.startswith(('K-R1-Q','K-R2-Q','該当する同一仕様なし'))].nunique()),(39,39,73))
        self.assertEqual(set(a[a.shared.duplicated(False)].id),{'A01','D01'})
    def test_power(self):
        self.assertEqual(table('legacy').new.round(2).tolist(),[15.08,2.72,4.24])
        a=table('years').query('games==1705').set_index('design')
        self.assertEqual(a.loc[['A01-03','A05-03','A06-04'],'mde'].round(2).tolist(),[20.85,6.66,6.29])
    def test_ess(self):
        a=table('support')
        self.assertTrue((a.kish_ess.dropna()<=a.loc[a.kish_ess.notna(),'n']+1e-7).all())
        w=np.array([1,2,3])
        self.assertAlmostEqual(w.sum()**2/(w@w),36/14)
    def test_support(self):
        c,x,k,m,y=sim.generate(np.random.default_rng(4),'A05')
        self.assertIsNone(sim.estimate(c,x,k,m,*y['reach'],'full','A05'))
    def test_exit(self):
        c,x,k,m,y=sim.generate(np.random.default_rng(4),'A06')
        self.assertTrue(k.any() and (~k).any())
        v,d=y['reach']
        before=sim.estimate(c,x,k,m,v,d,'exact','A06')
        v[~k]=999
        np.testing.assert_equal(before[0],sim.estimate(c,x,k,m,v,d,'exact','A06')[0])
    def test_time_truth(self):
        a,b=[sim.generate(np.random.default_rng(6),'immediate') for i in range(2)]
        np.testing.assert_equal(a[-1]['reach'][0],b[-1]['reach'][0])
        np.testing.assert_equal(a[-1]['reach'][1][0],[.1,0,0])
        self.assertTrue(np.all(a[-1]['reach'][1][:,1:]==0))
    def test_summary(self):
        raw=pd.read_csv(root/'verified/replications.csv.gz',keep_default_na=False,low_memory=False)
        z=pd.read_csv(root/'verified/simulation.csv',keep_default_na=False)
        for r in z.query("h=='1'").itertuples():
            g=raw[(raw.case==r.case)&(raw.method==r.method)&(raw.outcome==r.outcome)&(raw.h=='1')]
            self.assertEqual(len(g)+round(500*float(r.fail_rate)),500)
            for col in ['cover','reject','any_false','persistent']:
                self.assertAlmostEqual(g[col].isin([True,"True"]).sum()/len(g),float(getattr(r,col)))
    def test_markdown(self):
        text=Path('docs/phase_k_n0_pre_17_21_results.md').read_text()
        for i in ['A01-01','A05-03','A06-04']:
            r=table('years').query('design==@i and games==2430').iloc[0]
            self.assertIn(f'{r.mde:.2f}',text)
            g=table('need').query("design==@i and scenario=='base' and delta==3").iloc[0]
            self.assertIn(f'{g.shortfall:,}',text)
if __name__=='__main__': unittest.main()
