import sys
from pathlib import Path
from unittest.mock import patch
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import marker_forward

class UnitsTests(unittest.TestCase):
    def test_default_and_explicit_units(self):
        cases=[([], 'speed_mps:=0.5'),(['--speed','0.05'],'speed_mps:=0.05'),
               (['--speed-mm-s','0.5'],'speed_mps:=0.0005')]
        for options,expected in cases:
            with self.subTest(options=options),patch.object(sys,'argv',['marker_forward.py',*options]),patch.object(marker_forward,'execute') as execute:
                marker_forward.main()
                self.assertIn(expected,execute.call_args.args[0])
                self.assertIn('dry_run:=true',execute.call_args.args[0])
    def test_cannot_mix_speed_units(self):
        with patch.object(sys,'argv',['marker_forward.py','--speed','.5','--speed-mm-s','.5']):
            with self.assertRaises(SystemExit): marker_forward.main()

if __name__=='__main__': unittest.main()
