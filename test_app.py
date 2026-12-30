import unittest
from app import indicators, run, date, timedelta

class Test(unittest.TestCase):
    def test_execution(self):
        start=date(2024,1,1)
        rows=[[str(start+timedelta(days=i)),10,10,11,9,100] for i in range(40)]
        data=indicators(rows)
        for i,b in enumerate(data):
            b.update(vr=50 if i<35 else 70,j=101)
        stats,logs,_=run(data,data[34]['t'],10000,'A')
        self.assertEqual([r[0] for r in logs],[rows[36][0],rows[37][0]])
        self.assertEqual(logs[0][2],900)
        self.assertLess(stats[1],10000)
        self.assertFalse(run(data,data[34]['t'],50,'A')[1])
        self.assertEqual(run(data[:36],data[34]['t'],10000,'A')[0][-1],'买')
    def test_order(self):
        with self.assertRaises(ValueError):
            indicators([['2026-01-01',1,1,1,1,1]]*2)

from harness import experiment, replay
from tempfile import TemporaryDirectory
from pathlib import Path

class HarnessTest(unittest.TestCase):
    def setUp(self):
        self.end=date(2025,12,31)
        days=[self.end-timedelta(days=n) for n in reversed(range(1300))]
        self.rows=[[str(t),10,10,11,9,500] for t in days if t.weekday()<5]

    def simulate(self, directory=None):
        return experiment('601360',100000,self.end,self.rows,directory=directory)

    def test_replay_and_tampering(self):
        with TemporaryDirectory() as folder:
            record=self.simulate(Path(folder))
            path=Path(folder)/(record['id']+'.json')
            self.assertEqual(replay(path),record['decision'])
            path.write_text(path.read_text(encoding='utf8').replace('100000','200000'),encoding='utf8')
            with self.assertRaises(ValueError): replay(path)

    def test_future_cannot_change_selection(self):
        a=self.simulate()
        self.rows[-1][2]=11
        b=self.simulate()
        self.assertEqual(a['train'],b['train'])
        self.assertEqual(a['candidate'],b['candidate'])
        self.assertNotEqual(a['id'],b['id'])

    def test_bad_coverage(self):
        self.rows=self.rows[:-40]
        with self.assertRaises(ValueError): self.simulate()

    def test_future_date(self):
        self.end=date(2099,1,1)
        with self.assertRaises(ValueError): self.simulate()
