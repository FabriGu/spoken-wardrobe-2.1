"""Live server (run.py --serve): models stay loaded, POST /generate returns a new garment for the viewer.
Loads the real models. Run via demo/test.sh."""
import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run  # noqa: E402


def post(port, body, ctype):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/generate", body, {"Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


class LiveServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = run.make_server(0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_warm_generate_text_then_speech(self):
        cold = post(self.port, json.dumps({"text": "a blue denim jacket"}).encode(), "application/json")
        self.assertTrue((run.ROOT / cold["garment"].lstrip("/")).exists())
        meta = json.loads((run.ROOT / cold["garment"].lstrip("/")).with_name("garment.json").read_text())
        self.assertEqual(meta["kind"], "top")
        self.assertTrue(meta["sleeves"], "rig for the viewer is in garment.json")

        warm = post(self.port, (run.ROOT / "fixtures/speech.wav").read_bytes(), "audio/wav")
        self.assertIn("jacket", warm["transcript"].lower())
        t = warm["timings"]
        print("\ncold:", cold["timings"], "\nwarm:", t)
        self.assertLess(t["garment_sd_turbo_total"], cold["timings"]["garment_sd_turbo_total"], "sd-turbo stays loaded")
        self.assertLess(t["total"], 15, "speech -> garment under 15 s with warm models")

    def test_bad_request(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            post(self.port, b"{}", "application/json")
        self.assertEqual(e.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
