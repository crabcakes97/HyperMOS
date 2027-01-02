import tempfile, unittest
from pathlib import Path
import hyperdebloat_stock as h
class Fake:
    def __init__(self):
        self.states={p:0 for p in h.ALL}; self.states[h.CORE[0]]=1; self.states[h.CORE[1]]=2
        self.calls=[]; self.fail=None
    def packages(self):return set(self.states)
    def state(self,p):return self.states[p]
    def set(self,p,c):
        self.calls.append((p,c)); self.states[p]={"disable-user":3,"default-state":0,"enable":1}[c]
        if p==self.fail:raise h.Refuse("interrupted")
I={"device":"haotian","version":"OS4.0.4.0.XOBCNXM","sdk":"37","serial":"fixture","verified_boot":"green"}
class Tests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        self.path=Path(self.d.name)/"undo.json";self.adb=Fake()
    def test_plan_no_mutation(self):
        p=h.make_plan(self.adb,I,"bare");self.assertEqual(13,len(p["plan"]));self.assertFalse(self.adb.calls)
    def test_original_states_restore(self):
        before=self.adb.states.copy()
        h.apply(self.adb,I,"bare",self.path)
        self.assertEqual(12,len(self.adb.calls)); self.assertEqual(2,self.adb.states[h.CORE[1]])
        h.restore(self.adb,I,self.path)
        self.assertEqual(before,self.adb.states)
        h.restore(self.adb,I,self.path)
        self.assertEqual(before,self.adb.states)
    def test_core(self):
        h.apply(self.adb,I,"core",self.path)
        self.assertTrue(all(p in h.CORE for p,c in self.adb.calls))
    def test_existing_journal(self):
        h.apply(self.adb,I,"core",self.path)
        with self.assertRaises(h.Refuse):h.apply(self.adb,I,"core",self.path)
    def test_partial_failure(self):
        before=self.adb.states.copy();self.adb.fail=h.CORE[0]
        with self.assertRaises(h.Refuse): h.apply(self.adb,I,"bare",self.path)
        self.adb.fail=None;h.restore(self.adb,I,self.path)
        self.assertEqual(before,self.adb.states)
    def test_mismatched_serial(self):
        h.apply(self.adb,I,"core",self.path)
        with self.assertRaises(h.Refuse):h.restore(self.adb,{**I,"serial":"other"},self.path)
    def test_absent_package(self):
        del self.adb.states[h.CORE[0]]
        h.apply(self.adb,I,"core",self.path)
        self.assertFalse(any(p==h.CORE[0] for p,c in self.adb.calls))
if __name__=="__main__":unittest.main()
