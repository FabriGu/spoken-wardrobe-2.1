"""Overlay math self-check, no models (<1 s). Run: demo/test.sh (or venv/bin/python demo/test_overlay.py)"""
import unittest

import numpy as np
from overlay import body_anchors, composite, cutout, garment_anchors, garment_kind, silhouette_mask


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
        assert np.allclose(dst, [[80, 30], [120, 30], [100, 60]]), dst
        lm[11] = [0.6, 0.3, 0.1]
        assert body_anchors(lm, 200, 100) is None, "low-visibility shoulder must be rejected"

        frame = np.zeros((100, 200, 3), np.uint8)
        out = composite(frame, rgba, anch, dst)
        assert out[45, 100].tolist() != [0, 0, 0], "garment should land on the torso"
        assert out[5, 5].tolist() == [0, 0, 0], "outside the garment stays untouched"


if __name__ == "__main__":
    unittest.main()
