// Overlay math for the browser viewer — mirrors demo/overlay.py (keep knobs in sync). Tested by overlay.test.mjs.
export const SMOOTH = 0.5, MIN_VIS = 0.5, REST_ELBOW = 0.5, ARM_WIDTH = 0.25, HAND = 0.35, PERSON = 0.5;

// affine mapping 3 src points to 3 dst points -> canvas setTransform order [a, b, c, d, e, f]
export function affine(s, d) {
  const [[x0, y0], [x1, y1], [x2, y2]] = s;
  const det = x0 * (y1 - y2) - x1 * (y0 - y2) + x2 * (y0 - y1);
  const inv = [  // inverse of [[x0 x1 x2],[y0 y1 y2],[1 1 1]]
    [(y1 - y2) / det, (x2 - x1) / det, (x1 * y2 - x2 * y1) / det],
    [(y2 - y0) / det, (x0 - x2) / det, (x2 * y0 - x0 * y2) / det],
    [(y0 - y1) / det, (x1 - x0) / det, (x0 * y1 - x1 * y0) / det],
  ];
  const row = k => [0, 1, 2].map(j => d[0][k] * inv[0][j] + d[1][k] * inv[1][j] + d[2][k] * inv[2][j]);
  const [a, c, e] = row(0), [b, dd, f] = row(1);
  return [a, b, c, dd, e, f];
}

export const apply = ([a, b, c, d, e, f], [x, y]) => [a * x + c * y + e, b * x + d * y + f];

const sub = (p, q) => [p[0] - q[0], p[1] - q[1]], add = (p, q) => [p[0] + q[0], p[1] + q[1]];
const mul = (p, k) => [p[0] * k, p[1] * k], perp = p => [-p[1], p[0]], norm = p => Math.hypot(p[0], p[1]);

// MediaPipe landmarks -> [image-left shoulder, image-right shoulder, mid-hip, image-left elbow, image-right elbow,
//   image-left wrist, image-right wrist]; a hidden wrist collapses onto its elbow (no occlusion that side)
export function bodyPoints(lm, w, h) {
  const v = i => lm[i].visibility, P = i => [lm[i].x * w, lm[i].y * h];
  if (Math.min(v(11), v(12)) < MIN_VIS || Math.max(v(23), v(24)) < MIN_VIS) return null;
  const hip = mul(add(P(23), P(24)), 0.5);
  const down = mul(sub(hip, mul(add(P(11), P(12)), 0.5)), REST_ELBOW);
  const elbow = (e, s) => v(e) >= MIN_VIS ? P(e) : add(P(s), down);
  const el = elbow(14, 12), er = elbow(13, 11), wrist = (i, e) => v(i) >= MIN_VIS ? P(i) : e;
  return [P(12), P(11), hip, el, er, wrist(16, el), wrist(15, er)];   // person's right side is on the image left
}

// forearm + hand capsules [start, end, radius] for arms with a visible wrist
export function armCapsules(pts) {
  const r = ARM_WIDTH * norm(sub(pts[1], pts[0])) / 2;
  return [[pts[3], pts[5]], [pts[4], pts[6]]].filter(([e, w]) => norm(sub(w, e)) > 1)
    .map(([e, w]) => [e, add(w, mul(sub(w, e), HAND)), r]);
}

// segmentation mask (Float32Array, 0..1) -> RGBA bytes whose alpha marks the person
export function maskAlpha(f) {
  const px = new Uint8ClampedArray(f.length * 4);
  for (let i = 0; i < f.length; i++) px[i * 4 + 3] = f[i] > PERSON ? 255 : 0;
  return px;
}

// redraw the person's forearms/hands (capsule AND mask) from the video on top of the garment
let off;
export function drawArms(ctx, video, mask, pts, w, h) {
  const caps = armCapsules(pts);
  if (!caps.length || !mask) return;
  off ??= new OffscreenCanvas(w, h);
  if (off.width !== w) { off.width = w; off.height = h; }
  const o = off.getContext("2d");
  o.globalCompositeOperation = "source-over";
  o.putImageData(new ImageData(maskAlpha(mask), w, h), 0, 0);
  o.globalCompositeOperation = "destination-in";
  o.lineCap = "round";
  o.lineWidth = 2 * caps[0][2];   // same radius for both arms
  o.beginPath();
  for (const [a, b] of caps) { o.moveTo(...a); o.lineTo(...b); }
  o.stroke();
  o.globalCompositeOperation = "source-in";
  o.drawImage(video, 0, 0, w, h);
  ctx.drawImage(off, 0, 0);
}

// rotate + uniform scale the sleeve about its shoulder so shoulder->cuff follows shoulder->elbow
export function sleeveTransform(sl, anchors, dst) {
  const s0 = sl.shoulder, s1 = sl.cuff, d0 = dst[sl.side], u = sub(dst[3 + sl.side], d0);
  const k = norm(sub(dst[1], dst[0])) / norm(sub(anchors[1], anchors[0]));
  const d1 = add(d0, mul(u, k * norm(sub(s1, s0)) / (norm(u) || 1)));
  return affine([s0, s1, add(s0, perp(sub(s1, s0)))], [d0, d1, add(d0, perp(sub(d1, d0)))]);
}

export const smooth = (prev, next) => prev ? prev.map((p, i) => p.map((x, k) => SMOOTH * next[i][k] + (1 - SMOOTH) * x)) : next;

// draw garment columns [x0, x1) under transform m
function piece(ctx, img, [x0, x1], m) {
  if (x1 <= x0) return;
  ctx.setTransform(...m);
  ctx.drawImage(img, x0, 0, x1 - x0, img.height, x0, 0, x1 - x0, img.height);
}

// sleeves first, torso on top (same order as demo/overlay.py composite)
export function drawGarment(ctx, img, rig, dst) {
  for (const sl of rig.sleeves || []) piece(ctx, img, sl.x, sleeveTransform(sl, rig.anchors, dst));
  piece(ctx, img, rig.torso || [0, img.width], affine(rig.anchors, dst.slice(0, 3)));
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}
