"""Overlay math self-check, no models (<1 s). Run: demo/test.sh (or venv/bin/python demo/test_overlay.py)"""
import unittest

import numpy as np
from overlay import (arm_capsules, body_anchors, composite, cutout, garment_anchors, garment_kind, garment_rig,
                     occlude, silhouette_mask)


class Overlay(unittest.TestCase):
    def test_cutout_anchors_composite(self):
        # white canvas with a red square "garment" containing a white logo (must stay opaque)
        img = np.full((100, 100, 3), 255, np.uint8)
        img[20:80, 30:70] = (200, 0, 0)
        img[45:55, 45:55] = 255
        rgba = cutout(img)
        assert rgba[0, 0, 3] == 0, "border background should be transparent"
        assert rgba[50, 50, 3] == 255, "white inside the garment should stay opaque"
        assert rgba[50, 35, 3] == 255

        anch = garment_anchors("top", 100)
        assert anch[0][0] < anch[1][0] and anch[2][1] > anch[0][1]
        for kind in ("top", "dress"):
            m = silhouette_mask(kind, 100)
            for x, y in garment_anchors(kind, 100):   # every anchor must sit on the garment
                assert m[int(y), int(x)] == 255, (kind, x, y)

        assert garment_kind("A long blue Dress") == "dress" and garment_kind("red hoodie") == "top"

        lm = [[0.5, 0.5, 1.0]] * 33
        lm[11], lm[12], lm[23], lm[24] = [0.6, 0.3, 1], [0.4, 0.3, 1], [0.58, 0.6, 1], [0.42, 0.6, 1]
        dst = body_anchors(lm, 200, 100)
        assert np.allclose(dst[:3], [[80, 30], [120, 30], [100, 60]]), dst
        lm[11] = [0.6, 0.3, 0.1]
        assert body_anchors(lm, 200, 100) is None, "low-visibility shoulder must be rejected"

        frame = np.zeros((100, 200, 3), np.uint8)
        out = composite(frame, rgba, garment_rig("top", 100), dst)
        assert out[45, 100].tolist() != [0, 0, 0], "garment should land on the torso"
        assert out[5, 5].tolist() == [0, 0, 0], "outside the garment stays untouched"


    def test_sleeves_follow_arms(self):
        size = 100
        rgba = np.dstack([np.full((size, size, 3), 200, np.uint8), silhouette_mask("top", size)])
        rig = garment_rig("top", size)
        frame = np.zeros((400, 400, 3), np.uint8)
        torso = [[150, 100], [250, 100], [200, 250]]          # image-left/right shoulder, mid-hip
        garment = lambda out, x, y: out[y, x].any()           # noqa: E731

        raised = np.float32(torso + [[50, 100], [350, 100]])   # elbows straight out at shoulder height
        out = composite(frame, rgba, rig, raised)
        self.assertTrue(garment(out, 95, 100) and garment(out, 305, 100), "sleeves lie along raised arms")
        self.assertFalse(garment(out, 110, 145), "no sleeve where the rigid (rest-pose) sleeve would be")
        self.assertTrue(garment(out, 200, 180), "torso still drawn")

        down = np.float32(torso + [[140, 220], [260, 220]])    # arms hanging
        out = composite(frame, rgba, rig, down)
        self.assertTrue(garment(out, 143, 150) and garment(out, 257, 150), "sleeves hang along the arms")
        self.assertFalse(garment(out, 95, 100))

        dress = garment_rig("dress", size)
        self.assertEqual(dress["sleeves"], [], "dress has no sleeves -> single torso piece")
        self.assertEqual(dress["torso"], [0, size])

    def test_elbow_fallback_when_not_visible(self):
        lm = [[0.5, 0.5, 1.0]] * 33
        lm[11], lm[12], lm[23], lm[24] = [0.6, 0.3, 1], [0.4, 0.3, 1], [0.6, 0.7, 1], [0.4, 0.7, 1]
        lm[13], lm[14] = [0.9, 0.3, 1], [0.1, 0.3, 0.0]       # image-right elbow visible, image-left hidden
        p = body_anchors(lm, 100, 100)
        self.assertTrue(np.allclose(p[4], [90, 30]), p[4])
        self.assertTrue(np.allclose(p[3], [40, 50]), "hidden elbow hangs half a torso below the shoulder")


    def test_forearm_in_front_of_garment(self):
        size = 100
        rgba = np.dstack([np.full((size, size, 3), 200, np.uint8), silhouette_mask("top", size)])
        frame = np.zeros((400, 400, 3), np.uint8)
        frame[170:186, 150:260] = (0, 255, 0)                  # the person's forearm across the chest
        person = np.zeros((400, 400), np.float32)
        person[170:186, 150:260] = 1
        person[100:300, 150:250] = 1                           # torso is "person" too: must NOT punch through
        # image-left elbow (150,220) -> wrist (220,178): forearm raised across the chest
        pts = np.float32([[150, 100], [250, 100], [200, 250], [150, 220], [260, 220], [220, 178], [260, 300]])
        caps = arm_capsules(pts)
        self.assertEqual(len(caps), 2)
        (a, b, r), _ = caps
        self.assertTrue(np.allclose(a, [150, 220]) and r > 0)
        self.assertGreater(np.linalg.norm(b - a), np.linalg.norm(pts[5] - pts[3]), "capsule reaches past the wrist (hand)")

        dressed = composite(frame, rgba, garment_rig("top", size), pts)
        self.assertEqual(dressed[178, 200].tolist(), [200, 200, 200], "garment covers the arm before occlusion")
        out = occlude(dressed, frame, person, pts)
        self.assertEqual(out[178, 200].tolist(), [0, 255, 0], "forearm drawn in front of the garment")
        self.assertEqual(out[240, 220].tolist(), [200, 200, 200], "torso outside the forearm stays dressed")
        self.assertEqual(out[130, 240].tolist(), [200, 200, 200], "person pixels far from the arm stay dressed")

        hidden = pts.copy()
        hidden[5] = hidden[3]                                   # wrist not visible -> no capsule that side
        self.assertEqual(len(arm_capsules(hidden)), 1)
        self.assertEqual(occlude(dressed, frame, person, hidden)[178, 200].tolist(), [200, 200, 200])

    def test_wrists_hidden_collapse_to_elbow(self):
        lm = [[0.5, 0.5, 1.0]] * 33
        lm[11], lm[12], lm[23], lm[24] = [0.6, 0.3, 1], [0.4, 0.3, 1], [0.6, 0.7, 1], [0.4, 0.7, 1]
        lm[13], lm[14], lm[15], lm[16] = [0.7, 0.5, 1], [0.3, 0.5, 1], [0.7, 0.7, 1], [0.3, 0.7, 0.0]
        p = body_anchors(lm, 100, 100)
        self.assertEqual(len(p), 7)
        self.assertTrue(np.allclose(p[6], [70, 70]), "visible image-right wrist (15)")
        self.assertTrue(np.allclose(p[5], p[3]), "hidden wrist collapses onto its elbow")


if __name__ == "__main__":
    unittest.main()
