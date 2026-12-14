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


def body_anchors(lm, w, h):
    """MediaPipe normalized landmarks (33 x [x, y, vis]) -> same 3 points in frame pixels, or None.
    Facing the camera, the person's RIGHT shoulder (12) is on the image left."""
    pts = np.float32([[p[0] * w, p[1] * h] for p in lm])
    vis = [p[2] for p in lm]
    if min(vis[11], vis[12]) < MIN_VIS or max(vis[23], vis[24]) < MIN_VIS:
        return None
    return np.float32([pts[12], pts[11], (pts[23] + pts[24]) / 2])


def smooth(prev, new):
    return new if prev is None else SMOOTH * new + (1 - SMOOTH) * prev


def composite(frame_bgr, rgba, src_pts, dst_pts):
    h, w = frame_bgr.shape[:2]
    M = cv2.getAffineTransform(src_pts, dst_pts)
    warped = cv2.warpAffine(rgba, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = warped[:, :, 3:4].astype(np.float32) / 255
    garment_bgr = warped[:, :, 2::-1].astype(np.float32)
    return (frame_bgr * (1 - a) + garment_bgr * a).astype(np.uint8)
