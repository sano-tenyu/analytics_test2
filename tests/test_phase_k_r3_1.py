import importlib.util, unittest, json
from pathlib import Path
import pandas as pd
p=Path(__file__).resolve().parents[1]/'scripts/build_phase_k_r3_1.py'
s=importlib.util.spec_from_file_location('kr31',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class AppearanceTests(unittest.TestCase):
    def test_id_reproducible(self):self.assertEqual(m.aid(1,2,3),'1/2/3');self.assertNotEqual(m.aid(1,2,3),m.aid(1,3,3))
    def test_starter_ineligible(self):self.assertEqual(m.safe_opp(True,1,{},True),'ineligible')
    def test_tied_relief_ineligible(self):self.assertEqual(m.safe_opp(False,0,{},True),'ineligible')
    def test_unknown_state(self):self.assertEqual(m.safe_opp(False,2,{},False),'unknown')
    def test_three_run_lead_proxy(self):self.assertEqual(m.safe_opp(False,3,{},True),'eligible')
    def test_tying_runner_on_deck(self):self.assertEqual(m.safe_opp(False,5,{1:11,2:12,3:13},True),'eligible')
    def test_large_margin_proxy(self):self.assertEqual(m.safe_opp(False,6,{1:11,2:12,3:13},True),'ineligible')
    def test_elapsed_missing(self):self.assertIsNone(m.elapsed(None,'2026-01-01'))
    def test_elapsed_negative(self):self.assertIsNone(m.elapsed('2026-01-02','2026-01-01'))
    def test_event_streak(self):self.assertEqual(m.streak([True,True,False,True]),2)
