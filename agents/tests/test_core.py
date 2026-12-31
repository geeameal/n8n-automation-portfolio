import unittest,tempfile,json,math
from pathlib import Path
from personal_agents.geometry import bearing,traverse
from personal_agents.store import Store
from personal_agents.registry import interpret,validate

class GeometryTests(unittest.TestCase):
    def test_independent_rectangle(self):
        r=traverse([(500000,700000),(500100,700000),(500100,700010),(500000,700010),(500000,700000)],[(500000,700005),(500100,700005)],(499990,699990))
        self.assertEqual(r["area_m2"],1000);self.assertEqual(r["perimeter_m"],220);self.assertEqual(r["centerline_length_m"],100);self.assertEqual(r["effective_width_m"],10)
        self.assertEqual(r["closure_residual_m"],0);self.assertEqual(r["tie"]["grid_azimuth_deg"],45);self.assertAlmostEqual(r["tie"]["distance_m"],math.sqrt(200))
        self.assertEqual([s["grid_azimuth_deg"] for s in r["segments"]],[90,0,270,180]);self.assertEqual(r["segments"][-1]["to_corner"],1)
    def test_quadrants_pythagoras(self):
        for point,az in [((3,4),36.86989764584402),((3,-4),143.13010235415598),((-3,-4),216.86989764584402),((-3,4),323.130102354156)]:
            b=bearing((0,0),point);self.assertEqual(b["distance_m"],5);self.assertAlmostEqual(b["grid_azimuth_deg"],az)
    def test_rotated_start(self):
        r=traverse([(0,0),(100,0),(100,10),(0,10),(0,0)],[(0,5),(100,5)],(-5,-5),3)
        self.assertEqual(r["corners"][0],(100,10));self.assertEqual(r["area_m2"],1000);self.assertEqual(r["orientation"],"CCW")
    def test_invalid_unclosed_duplicate_and_zero(self):
        with self.assertRaises(ValueError):traverse([(0,0),(1,0),(0,1)],[(0,0),(1,1)],(-1,-1))
        with self.assertRaises(ValueError):traverse([(0,0),(1,0),(1,0),(0,1),(0,0)],[(0,0),(1,1)],(-1,-1))
        with self.assertRaises(ValueError):bearing((0,0),(0,0))
    def test_592_vertices_unsimplified(self):
        # Independent 148 subdivisions per side = 592 distinct corners.
        r=[(i/148*100,0) for i in range(148)]+[(100,i/148*10) for i in range(148)]+[(100-i/148*100,10) for i in range(148)]+[(0,10-i/148*10) for i in range(148)]
        a=traverse(r+[r[0]],[(0,5),(100,5)],(-1,-1))
        self.assertEqual(len(a["segments"]),592);self.assertAlmostEqual(a["area_m2"],1000);self.assertAlmostEqual(a["perimeter_m"],220);self.assertLess(a["closure_residual_m"],1e-9)
class QueueTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name))
    def tearDown(self):self.tmp.cleanup()
    def test_route_draft_not_execute(self):
        tool,title=interpret("Generate technical description and map layout for San Roque FMR");self.assertEqual(tool,"technical_description")
        i=self.s.create(tool,title,draft=True);self.assertEqual(self.s.get(i)["status"],"awaiting_input");self.assertIsNone(self.s.claim())
        with self.assertRaises(ValueError):self.s.submit(i,{})
    def test_priority_due_recovery(self):
        low=self.s.create("reminder","Low",{"message":"low"},3);high=self.s.create("reminder","High",{"message":"high"},1)
        self.s.create("reminder","Future",{"message":"future"},1,due="2099-01-01T00:00:00Z")
        self.assertEqual(self.s.claim()["id"],high)
        self.s.recover();self.assertEqual(self.s.get(high)["status"],"failed");self.assertEqual(self.s.claim()["id"],low);self.s.finish(low,"completed")
        self.assertEqual(self.s.get(low)["status"],"completed");self.assertIsNone(self.s.claim())
    def test_recurring_and_deadline(self):
        i=self.s.create("reminder","Recurring",{"message":"a"},deadline="2020-01-01T00:00:00Z",repeat_seconds=60)
        self.assertEqual(self.s.overdue(),[i]);self.assertEqual(self.s.overdue(),[])
        self.assertEqual(self.s.claim()["id"],i);self.s.finish(i,"completed");self.assertEqual(len(self.s.list()),2);self.assertIsNone(self.s.claim())
    def test_no_arbitrary_tool(self):
        with self.assertRaises(ValueError):self.s.create("shell","run",{"message":"dir"})
        with self.assertRaises(ValueError):validate("technical_description",{}, {})
    def test_manual_todo(self):
        i=self.s.create("todo","Review",{"message":"Review"});self.assertIsNone(self.s.claim());self.s.complete_todo(i);self.assertEqual(self.s.get(i)["status"],"completed")
if __name__=="__main__":unittest.main()
