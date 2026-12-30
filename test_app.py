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
