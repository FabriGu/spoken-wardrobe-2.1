"""End-to-end: fixtures/speech.wav -> whisper -> prompt -> sd-turbo garment -> overlay on fixtures/body.mp4.
Loads the real models (~1 min on an idle M5). Run via demo/test.sh."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class EndToEnd(unittest.TestCase):
    def test_speech_to_overlay_video(self):
        out = Path(tempfile.mkdtemp(prefix="e2e_", dir=ROOT / "output"))
        r = subprocess.run([sys.executable, str(ROOT / "demo/run.py"), "--out", str(out),
                            "--max-frames", "45"], capture_output=True, text=True, timeout=900)
        print(r.stdout[-1500:], r.stderr[-1500:])
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        for f in ("garment.png", "garment.json", "overlay.mp4", "screenshot.jpg", "timings.json"):
            self.assertTrue((out / f).stat().st_size > 0, f)
        t = json.loads((out / "timings.json").read_text())
        for stage in ("asr_whisper_base", "prompt", "garment_sd_turbo_total", "overlay_video", "total"):
            self.assertIn(stage, t)
        self.assertEqual(t["frames"], 45)
        self.assertGreater(t["frames_with_pose"], 0)
        self.assertIn("frames_occluded", t)       # segmentation-mask arm occlusion ran
        self.assertEqual(t["pose_model"], "full")  # lighter than heavy for rendering
        self.assertIn("jacket", json.loads((out / "garment.json").read_text())["transcript"].lower())


if __name__ == "__main__":
    unittest.main()
