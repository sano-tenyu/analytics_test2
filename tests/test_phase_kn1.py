"""Checks licensed inputs, only published design/QA tables, and synthetic test fixtures."""
import io
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from phase_kn1_acquire import acquire,validate
from phase_kn1_build import construct,ess,pitch_tokens,support_table
from phase_kn1_power import calculation
from phase_kn1_sim import once
from phase_kn1_substitutions import parse

ROOT=Path(sys.argv.pop(1)) if __name__=='__main__' and len(sys.argv)>1 else None
class Contract(unittest.TestCase):
    def test_scope_and_dummy_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer=Path(tmp)
            (outer/'raw').mkdir()
            (outer/'raw/2022csvs.zip').symlink_to(outer/'fake_final360')
            for f in (acquire,construct):
                with self.assertRaises(ValueError):f(outer,2026)
            with self.assertRaises(ValueError):construct(outer,2022)

    def test_pitch(self):
        self.assertEqual(pitch_tokens('BC.1A*FSN',2),['F','S'])
        self.assertEqual(pitch_tokens('AVN',0),[])
        self.assertIsNone(pitch_tokens('B?',1))
        self.assertIsNone(pitch_tokens('BC',1))

    def test_explicit_substitution(self):
        s=io.StringIO('id,g\nplay,1,0,bat,00,C,NP\nsub,replace,Name,0,3,11\nplay,1,0,bat,00,X,S7\nsub,runner,Name2,1,1,12\n')
        out=list(parse(s,{'g'}))
        self.assertEqual([(r[2],r[-1]) for r in out],[(0,'pinch_hitter'),(1,'pinch_runner')])

    def test_ess_and_support(self):
        self.assertAlmostEqual(ess(pd.Series([1,2,3])),36/14)
        one=dict(hypothesis='A',inning=1,top_bot=0,gap=0,outs_post=2,base=0,starter=True,pitch_band=1,bf_band=1,
            gid='g',pitcher='p',h1=True,h3=False,h5=False,common=False)
        table=support_table(pd.DataFrame([dict(one,arm='E'),dict(one,arm='C')]))
        self.assertEqual(table.supported.sum(),0)

    def test_power_monotone(self):
        self.assertLess(calculation(1000,1000,.32,.02)[0],calculation(1000,1000,.32,.03)[0])
        self.assertLess(calculation(1000,1000,.32,.03)[1],calculation(1000,1000,.32,.03,goal=.9)[1])

    def test_synthetic_reproducible(self):
        config=dict(hypothesis='A06_proxy',exposed=.30,E=[.9,.8,.7],C=[.9,.8,.7])
        a=once(np.random.default_rng(40),config,'null')
        self.assertEqual(a,once(np.random.default_rng(40),config,'null'))
        self.assertIsNotNone(a)

@unittest.skipIf(ROOT is None,'pass an approved K-N1 output directory')
class Artifacts(unittest.TestCase):
    def test_annual_keys_and_crc(self):
        for y in range(2022,2026):
            validate(ROOT/'raw'/f'{y}csvs.zip')
            validate(ROOT/'raw'/f'{y}eve.zip','eve')
            df=pd.read_csv(ROOT/'qa'/f'game_ledger_{y}.csv')
            self.assertTrue(df.gid.is_unique)
            self.assertTrue(df.gametype.eq('regular').all())

    def test_outcome_separation_and_speed(self):
        file=ROOT/'design/support_and_ess.csv'
        df=pd.read_csv(file)
        self.assertTrue(set(df)<=set('year hypothesis endpoint arm origin observable supported cells games people both_arms_people ess max_weight player_max_share game_max_share'.split()))
        self.assertTrue((df.supported<=df.observable).all())
        self.assertTrue((df.ess.dropna()<=df.loc[df.ess.notna(),'supported']+1e-8).all())
        self.assertFalse((ROOT/'future_y').exists())

    def test_quality_and_md_consistency(self):
        table=pd.read_csv(ROOT/'qa/annual_joined.csv')
        self.assertEqual(int(table.retrosheet_regular.sum()),9719)
        self.assertEqual(int(table.score_mismatch.sum()),0)
        self.assertEqual(int(table.missing_regular_games.sum()),0)
        for row in table.itertuples():
            expected='|'+str(row.year)+'|'+ '|'.join(format(getattr(row,field),',') for field in ['retrosheet_regular','played_rows','completed_pa','decoded_pitch_rows','appearances','total'])+'|'
            self.assertIn(expected,(Path(__file__).resolve().parents[1]/'docs/phase_k_n1_annual.md').read_text())

    def test_39(self):
        x=pd.read_csv(ROOT/'design/feasibility39_by_year.csv')
        self.assertEqual(len(x),39*4)
        self.assertEqual(x.id.nunique(),39)
        self.assertFalse(x.duplicated(['id','year']).any())

if __name__=='__main__':
    unittest.main(verbosity=2)
