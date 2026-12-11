import json
import os
import random
import subprocess
import sys
import unittest
from SRC.federal_web import calculate

DEFAULT = dict(ALP=25.77, LNP=23.05, GRN=13.65, ON=25.95, IND=5.5, OTH=6.08)


def cases(default=DEFAULT):
    rng = random.Random(20270313)
    yield {'targets': default}
    for _ in range(20):
        a = [v*rng.uniform(.55,1.45) for v in default.values()]
        yield {'targets': dict(zip(default, [100*x/sum(a) for x in a]))}


class Central(unittest.TestCase):
    def test_invalid(self):
        for x in [-1, float('inf'), float('nan'), 10]:
            with self.assertRaises(ValueError):
                calculate({'targets':dict(DEFAULT, ALP=x)})
        with self.assertRaises(ValueError):
            calculate({'targets':DEFAULT, 'draws':1})

    def test_seeds(self):
        code = """import json,sys
from SRC.federal_web import calculate
print(json.dumps([calculate(x) for x in json.load(sys.stdin)],allow_nan=False,sort_keys=True))"""
        results = [subprocess.check_output([sys.executable,'-c',code], input=json.dumps(list(cases())).encode(),
                    env=dict(os.environ,PYTHONHASHSEED=str(seed))) for seed in (0,1,42)]
        self.assertTrue(results[0] == results[1] == results[2])
        for run in json.loads(results[0]):
            self.assertEqual(len(run['central']),150)

class BrowserGate(unittest.TestCase):
    def test_order_and_units(self):
        from tools.federal_parity import compare
        self.assertLess(compare({'ALP':.5+1e-12},{'ALP':.5}),1e-9)
        for a,b in [(.5+2e-11,.5), (float('nan'),.5), (['a','b'],['b','a'])]:
            with self.assertRaises(ValueError):
                compare(a,b)
