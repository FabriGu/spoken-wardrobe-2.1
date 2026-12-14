// Viewer overlay math (mirrors demo/overlay.py). Run: node --test demo/web/
import assert from "node:assert/strict";
import test from "node:test";
import { affine, apply, armCapsules, bodyPoints, maskAlpha, sleeveTransform } from "./overlay.js";

const close = (p, q, eps = 1e-3) => assert.ok(Math.hypot(p[0] - q[0], p[1] - q[1]) < eps, `${p} != ${q}`);

test("affine maps 3 src points onto 3 dst points", () => {
  const s = [[33, 17], [67, 17], [50, 84]], d = [[150, 100], [250, 100], [200, 250]];
  const m = affine(s, d);
  s.forEach((p, i) => close(apply(m, p), d[i]));
});

// same rig garment_rig("top", 100) writes to garment.json
const rig = {
  anchors: [[33, 17], [67, 17], [50, 84]], torso: [30, 70],
  sleeves: [{ side: 0, x: [0, 30], shoulder: [33, 17], cuff: [16, 36] },
            { side: 1, x: [70, 100], shoulder: [67, 17], cuff: [84, 36] }],
};
const torso = [[150, 100], [250, 100], [200, 250]];

test("raised arms rotate the sleeves horizontal, length at torso scale", () => {
  const dst = [...torso, [50, 100], [350, 100]];
  const len = Math.hypot(17, 19) * 100 / 34;
  close(apply(sleeveTransform(rig.sleeves[0], rig.anchors, dst), [16, 36]), [150 - len, 100]);
  close(apply(sleeveTransform(rig.sleeves[1], rig.anchors, dst), [84, 36]), [250 + len, 100]);
  close(apply(sleeveTransform(rig.sleeves[0], rig.anchors, dst), [33, 17]), [150, 100]);  // pivots at shoulder
});

test("bodyPoints: 5 points, hidden elbow hangs, hidden shoulder rejects", () => {
  const lm = Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.5, visibility: 1 }));
  Object.assign(lm[11], { x: 0.6, y: 0.3 }); Object.assign(lm[12], { x: 0.4, y: 0.3 });
  Object.assign(lm[23], { x: 0.6, y: 0.7 }); Object.assign(lm[24], { x: 0.4, y: 0.7 });
  Object.assign(lm[13], { x: 0.9, y: 0.3 }); Object.assign(lm[14], { x: 0.1, y: 0.3, visibility: 0 });
  const p = bodyPoints(lm, 100, 100);
  close(p[0], [40, 30]); close(p[2], [50, 70]); close(p[4], [90, 30]); close(p[3], [40, 50]);
  lm[12].visibility = 0.1;
  assert.equal(bodyPoints(lm, 100, 100), null);
});

test("bodyPoints: wrists, hidden wrist collapses onto elbow", () => {
  const lm = Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.5, visibility: 1 }));
  Object.assign(lm[11], { x: 0.6, y: 0.3 }); Object.assign(lm[12], { x: 0.4, y: 0.3 });
  Object.assign(lm[23], { x: 0.6, y: 0.7 }); Object.assign(lm[24], { x: 0.4, y: 0.7 });
  Object.assign(lm[13], { x: 0.7, y: 0.5 }); Object.assign(lm[14], { x: 0.3, y: 0.5 });
  Object.assign(lm[15], { x: 0.7, y: 0.7 }); Object.assign(lm[16], { x: 0.3, y: 0.7, visibility: 0 });
  const p = bodyPoints(lm, 100, 100);
  assert.equal(p.length, 7);
  close(p[6], [70, 70]); close(p[5], p[3]);
});

test("armCapsules: forearm + hand past the wrist, skipped when wrist hidden (same as Python)", () => {
  const pts = [[150, 100], [250, 100], [200, 250], [150, 220], [260, 220], [220, 178], [260, 300]];
  const caps = armCapsules(pts);
  assert.equal(caps.length, 2);
  const [a, b, r] = caps[0];
  close(a, [150, 220]); close(b, [220 + 0.35 * 70, 178 - 0.35 * 42]); assert.equal(r, 12.5);
  pts[5] = pts[3];
  assert.equal(armCapsules(pts).length, 1);
});

test("maskAlpha: segmentation floats -> RGBA alpha at the 0.5 threshold", () => {
  const px = maskAlpha(new Float32Array([0.2, 0.9]));
  assert.deepEqual([...px], [0, 0, 0, 0, 0, 0, 0, 255]);
});
