import sys, tempfile, pathlib, unittest, os
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import engine
from vision_worker import estimate_kmh
class TestEngine(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();engine.DB=pathlib.Path(self.tmp.name)/"test.sqlite";engine.init();self.cam={"id":"C1","region":"test","corridor":"road","label":"camera","lat":1,"lon":2,"limit":100,"authorized":True};engine.register_camera(self.cam)
    def tearDown(self):self.tmp.cleanup()
    def test_camera_requires_authorization(self):
        with self.assertRaises(ValueError):engine.register_camera(dict(self.cam,authorized=False))
    def test_calibration_required(self):
        with self.assertRaises(ValueError):engine.observation({"cameraId":"C1","kmh":120})
    def test_threshold(self):
        self.assertTrue(engine.observation({"cameraId":"C1","kmh":101,"calibrated":True})["over"])
        self.assertFalse(engine.observation({"cameraId":"C1","kmh":100,"calibrated":True})["over"])
        self.assertEqual(len(engine.snapshot()["readings"]),2)
    def test_approval_gate(self):
        e=engine.create_incident({"cameraId":"C1","type":"candidate","severity":"high"})
        with self.assertRaises(ValueError):engine.action(e["id"],"Emergency coordination")
        engine.action(e["id"],"confirm")
        e=engine.action(e["id"],"Emergency coordination")
        self.assertIn("internal draft only",e["timeline"][-1]["text"])
        with self.assertRaises(ValueError):engine.action(e["id"],"Emergency coordination")
        self.assertEqual(engine.action(e["id"],"close")["status"],"closed")
    def test_unknown_camera(self):
        with self.assertRaises(ValueError):engine.create_incident({"cameraId":"unknown","type":"candidate"})
    def test_speed_math(self):self.assertAlmostEqual(estimate_kmh((0,0),(25,0),1),90)
    def test_audit(self):self.assertGreaterEqual(len(engine.snapshot()["audit"]),1)
if __name__=="__main__":unittest.main()
