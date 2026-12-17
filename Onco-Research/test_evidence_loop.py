"""Offline contract test. Simulated model and external service, real project files."""
import json
import unittest
from unittest.mock import patch
import evidence_loop as loop

class LoopTest(unittest.TestCase):
    def test_round_trip(self):
        calls=[]
        def model(system,prompt):
            calls.append(prompt)
            if len(calls)==1:
                return {"tools":["geometry","rna","literature","cohorts","binding","chemistry"],"topic":"Paclitaxel"}
            rows=json.loads(prompt)["evidence"]
            self.assertIn("12.5", rows["E1"]["text"])
            self.assertNotIn("auc",rows["E2"]["text"])
            self.assertTrue(any(r["source"].endswith("6WVR") for r in rows.values()))
            return {"points":[{"id":"E1","text":"another number"},{"id":"absent","text":"unsupported"},
                              {"id":"E3","text":"100 mg"}]}
        with patch.object(loop,"urlopen",side_effect=OSError("offline")):
            out=loop.run("test",{"geometry":{"volume_ml":12.5},"rna":{"cell_line":0,"auc_sn38":0.4}},model)
        self.assertEqual(len(calls),2)
        self.assertEqual(len(out["answer"]),1)
        self.assertIn("12.5",out["answer"][0]["text"])
        self.assertIn("erişilemedi",out["status"])

if __name__=="__main__":
    unittest.main()
