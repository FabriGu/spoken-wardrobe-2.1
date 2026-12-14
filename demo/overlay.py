"""Pure image math for the garment overlay (no ML imports, so the self-check is fast)."""
import cv2
import numpy as np

# Garment silhouettes (normalized 0..1 on the square canvas). sd-turbo can't lay out a whole garment on
# white by itself (it always zooms into fabric), so we draw the shape and let img2img dress it.
SILHOUETTE = {
    "top": [(.38, .12), (.62, .12), (.88, .30), (.80, .42), (.70, .36), (.70, .90),
            (.30, .90), (.30, .36), (.20, .42), (.12, .30)],
    "dress": [(.40, .08), (.60, .08), (.66, .20), (.62, .42), (.84, .94), (.16, .94),
              (.38, .42), (.34, .20)],
}
# Calibration knobs: [image-left shoulder, image-right shoulder, mid-hip] in the same coords.
ANCHORS = {
    "top": [(.33, .17), (.67, .17), (.50, .84)],
    "dress": [(.39, .12), (.61, .12), (.50, .50)],
}
# Sleeves: garment columns outside SPLIT are cut off and rotated about the shoulder anchor to follow the
# shoulder->elbow direction. CUFFS = middle of each sleeve end [image-left, image-right].
SLEEVES = {"top": {"split": (.30, .70), "cuffs": [(.16, .36), (.84, .36)]}}
REST_ELBOW = 0.5            # hidden elbow -> this fraction of the torso length below its shoulder
ARM_WIDTH = 0.25           # forearm capsule width, fraction of shoulder width (occlusion)
HAND = 0.35                # capsule reaches past the wrist by this fraction of the forearm (covers the hand)
PERSON = 0.5               # segmentation-mask threshold
SMOOTH = 0.5                # EMA weight for new landmarks (1 = no smoothing)
MIN_VIS = 0.5

DRESS_WORDS = ("dress", "gown", "robe", "kimono", "coat", "skirt")


def garment_kind(text):
    return "dress" if any(w in text.lower() for w in DRESS_WORDS) else "top"


def silhouette_mask(kind, size):
    m = np.zeros((size, size), np.uint8)
    cv2.fillPoly(m, [(np.float32(SILHOUETTE[kind]) * size).astype(np.int32)], 255)
    return m


def cutout(rgb, white=230):
    """RGB garment on white -> RGBA. Background = near-white regions touching the border."""
    near_white = np.all(rgb > white, axis=2).astype(np.uint8)
    n, labels = cv2.connectedComponents(near_white, connectivity=4)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    bg = np.isin(labels, border[border != 0]) & (near_white == 1)
    fg = (~bg).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if n < 2:
        raise ValueError("cutout: no garment found (image is all background)")
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    alpha = (labels == biggest).astype(np.uint8) * 255
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    return np.dstack([rgb, alpha])


def garment_anchors(kind, size):
    """3 anchor points in garment pixels: [image-left shoulder, image-right shoulder, mid-hip]."""
    return np.float32(ANCHORS[kind]) * size


def garment_rig(kind, size):
    """Everything the warp needs, in garment pixels (also saved to garment.json for the browser viewer)."""
    a = garment_anchors(kind, size)
    sl = SLEEVES.get(kind)
    if not sl:
        return {"anchors": a.tolist(), "torso": [0, size], "sleeves": []}
    x0, x1 = (round(v * size) for v in sl["split"])
    cuffs = (np.float32(sl["cuffs"]) * size).tolist()
    return {"anchors": a.tolist(), "torso": [x0, x1], "sleeves": [
        {"side": 0, "x": [0, x0], "shoulder": a[0].tolist(), "cuff": cuffs[0]},
        {"side": 1, "x": [x1, size], "shoulder": a[1].tolist(), "cuff": cuffs[1]}]}


def body_anchors(lm, w, h):
    """MediaPipe normalized landmarks (33 x [x, y, vis]) -> 7 frame-pixel points, or None:
    [image-left shoulder, image-right shoulder, mid-hip, image-left elbow, image-right elbow,
     image-left wrist, image-right wrist]. A hidden wrist collapses onto its elbow (= no occlusion).
    Facing the camera, the person's RIGHT side (12, 14) is on the image left."""
    pts = np.float32([[p[0] * w, p[1] * h] for p in lm])
    vis = [p[2] for p in lm]
    if min(vis[11], vis[12]) < MIN_VIS or max(vis[23], vis[24]) < MIN_VIS:
        return None
    hip = (pts[23] + pts[24]) / 2
    down = REST_ELBOW * (hip - (pts[11] + pts[12]) / 2)
    elbow = lambda e, s: pts[e] if vis[e] >= MIN_VIS else pts[s] + down  # noqa: E731
    el, er = elbow(14, 12), elbow(13, 11)
    wrist = lambda wi, e: pts[wi] if vis[wi] >= MIN_VIS else e  # noqa: E731
    return np.float32([pts[12], pts[11], hip, el, er, wrist(16, el), wrist(15, er)])


def arm_capsules(pts):
    """Forearm+hand capsules (start, end, radius) in frame pixels for arms whose wrist is visible."""
    r = ARM_WIDTH * np.linalg.norm(pts[1] - pts[0]) / 2
    caps = []
    for e, wr in ((pts[3], pts[5]), (pts[4], pts[6])):
        if np.linalg.norm(wr - e) > 1:
            caps.append((np.float32(e), np.float32(wr + HAND * (wr - e)), float(r)))
    return caps


def occlude(out_bgr, frame_bgr, person_mask, pts):
    """Put the person's forearms/hands back in front of the garment: capsule AND segmentation mask."""
    caps = arm_capsules(pts)
    if not caps:
        return out_bgr
    arm = np.zeros(out_bgr.shape[:2], np.uint8)
    for a, b, r in caps:
        cv2.line(arm, tuple(int(v) for v in a), tuple(int(v) for v in b), 255, max(1, round(2 * r)), cv2.LINE_AA)
    a = (arm.astype(np.float32) / 255 * (person_mask > PERSON))[..., None]
    return (out_bgr * (1 - a) + frame_bgr * a).astype(np.uint8)


def smooth(prev, new):
    return new if prev is None else SMOOTH * new + (1 - SMOOTH) * prev


def _perp(v):
    return np.float32([-v[1], v[0]])


def sleeve_transform(sleeve, anchors, dst):
    """Similarity (rotate + uniform scale) taking the sleeve's shoulder->cuff onto the body's
    shoulder->elbow direction, keeping the sleeve length at torso scale. Returns a 2x3 affine."""
    a, side = np.float32(anchors), sleeve["side"]
    s0, s1 = np.float32(sleeve["shoulder"]), np.float32(sleeve["cuff"])
    d0, elbow = dst[side], dst[3 + side]
    k = np.linalg.norm(dst[1] - dst[0]) / np.linalg.norm(a[1] - a[0])
    u = elbow - d0
    u = u / (np.linalg.norm(u) or 1)
    d1 = d0 + u * k * np.linalg.norm(s1 - s0)
    src = np.float32([s0, s1, s0 + _perp(s1 - s0)])
    return cv2.getAffineTransform(src, np.float32([d0, d1, d0 + _perp(d1 - d0)]))


def _blend(out, piece, M):
    h, w = out.shape[:2]
    warped = cv2.warpAffine(piece, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = warped[:, :, 3:4].astype(np.float32) / 255
    return out * (1 - a) + warped[:, :, 2::-1].astype(np.float32) * a


def _columns(rgba, x0, x1):
    piece = rgba.copy()
    piece[:, :x0, 3] = 0
    piece[:, x1:, 3] = 0
    return piece


def composite(frame_bgr, rgba, rig, dst):
    """Sleeves (rotated to follow the arms) first, then the torso (3-point affine) on top of the seams."""
    out = frame_bgr.astype(np.float32)
    for sl in rig["sleeves"]:
        out = _blend(out, _columns(rgba, *sl["x"]), sleeve_transform(sl, rig["anchors"], dst))
    M = cv2.getAffineTransform(np.float32(rig["anchors"]), np.float32(dst[:3]))
    return _blend(out, _columns(rgba, *rig["torso"]), M).astype(np.uint8)
