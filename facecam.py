"""
Automatic facecam locator.
1) Finds the streamer's face with OpenCV across several frames (the face that stays
   in the same place = the facecam, not faces inside the game).
2) Finds the facecam box borders: edges that stay still while the game moves.
"""
from __future__ import annotations

import subprocess

import engine as E

try:
    import cv2
    import numpy as np
    HAVE_CV = True
except Exception:  # noqa
    HAVE_CV = False


def _grab_frames(src: str, info: E.MediaInfo, n: int = 14, long_side: int = 640):
    if info.width >= info.height:
        w = long_side
        h = int(round(info.height * long_side / info.width / 2)) * 2
    else:
        h = long_side
        w = int(round(info.width * long_side / info.height / 2)) * 2
    dur = max(0.5, info.duration or 1.0)
    rate = n / dur
    cmd = [E.FFMPEG, "-v", "error", "-i", src, "-vf",
           f"fps={rate:.5f},scale={w}:{h}:flags=area", "-frames:v", str(n),
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    r = subprocess.run(cmd, capture_output=True, creationflags=E.NO_WINDOW, timeout=120)
    data = r.stdout
    count = len(data) // (w * h)
    if count == 0:
        return None
    return np.frombuffer(data[:count * w * h], dtype=np.uint8).reshape(count, h, w)


def _find_face(frames):
    path = cv2.data.haarcascades
    cascades = [cv2.CascadeClassifier(path + "haarcascade_frontalface_default.xml"),
                cv2.CascadeClassifier(path + "haarcascade_frontalface_alt2.xml"),
                cv2.CascadeClassifier(path + "haarcascade_profileface.xml")]
    dets = []  # (frame_idx, x, y, w, h)
    for i, f in enumerate(frames):
        eq = cv2.equalizeHist(f)
        for c in cascades:
            if c.empty():
                continue
            for (x, y, w, h) in c.detectMultiScale(eq, 1.1, 5, minSize=(18, 18)):
                dets.append((i, x, y, w, h))
            flipped = cv2.flip(eq, 1)  # profile cascade only sees one side
            if c is cascades[2]:
                W = f.shape[1]
                for (x, y, w, h) in c.detectMultiScale(flipped, 1.1, 5, minSize=(18, 18)):
                    dets.append((i, W - x - w, y, w, h))
    if not dets:
        return None
    # choose the face that appears in the same place in the most frames
    best, best_score = None, -1
    for d in dets:
        cx, cy, s = d[1] + d[3] / 2, d[2] + d[4] / 2, max(d[3], d[4])
        frames_hit = {e[0] for e in dets
                      if abs(e[1] + e[3] / 2 - cx) < 0.5 * s and abs(e[2] + e[4] / 2 - cy) < 0.5 * s}
        if len(frames_hit) > best_score:
            best_score, best = len(frames_hit), d
    if best_score < max(2, len(frames) // 4):
        return None
    cx, cy, s = best[1] + best[3] / 2, best[2] + best[4] / 2, max(best[3], best[4])
    group = [e for e in dets
             if abs(e[1] + e[3] / 2 - cx) < 0.5 * s and abs(e[2] + e[4] / 2 - cy) < 0.5 * s]
    arr = np.array([[e[1], e[2], e[3], e[4]] for e in group], dtype=float)
    return tuple(int(v) for v in np.median(arr, axis=0))


def find_rect(frames, face):
    """Return (x1, y1, x2, y2) in pixels of the small frames, plus how many sides were found.
    Idea: the webcam room is (mostly) still while the game keeps moving, so we walk out
    from the face until pixels stop being still, then snap to a fixed border line if any."""
    n, H, W = frames.shape
    fx, fy, fw, fh = face
    f = frames.astype(np.int16)

    def static_edges(d):
        med = np.median(d, axis=0)
        sd = d.std(axis=0)
        return (np.abs(med) > 8) & (np.abs(med) / (sd + 3.0) > 1.2)

    ex = static_edges(np.diff(f, axis=2))          # (H, W-1) fixed vertical lines
    ey = static_edges(np.diff(f, axis=1))          # (H-1, W) fixed horizontal lines
    still = f.std(axis=0) < 7                      # (H, W) pixels that barely change

    def walk(scores, start, step, limit):
        """walk from start in direction step; stop after 6 low columns/rows."""
        low = 0
        pos = start
        last_good = start
        while 0 <= pos < limit:
            if scores[pos] < 0.25:
                low += 1
                if low >= 6:
                    return last_good, True
            else:
                low = 0
                last_good = pos
            pos += step
        return (0 if step < 0 else limit - 1), False

    def snap(lines_score, pos, lo, hi):
        best, bestv = pos, 0.0
        for p in range(max(lo, pos - 6), min(hi, pos + 7)):
            if lines_score[p] > bestv:
                best, bestv = p, lines_score[p]
        return best if bestv >= 0.7 else pos

    r0, r1 = fy, min(H, fy + fh)
    col_still = still[r0:r1].mean(axis=0)
    col_line = ex[r0:r1].mean(axis=0)
    left, lf = walk(col_still, fx - 1, -1, W)
    right, rf = walk(col_still, fx + fw, 1, W)
    x1 = snap(col_line, left - 1, 0, W - 1) + 1 if lf else 0
    x2 = snap(col_line, right, 0, W - 1) + 1 if rf else W

    c0, c1 = max(x1, fx - fw // 2), min(x2, fx + fw + fw // 2)
    row_still = still[:, c0:c1].mean(axis=1)
    row_line = ey[:, c0:c1].mean(axis=1)
    top, tf = walk(row_still, fy - 1, -1, H)
    bot, bf = walk(row_still, fy + fh, 1, H)
    y1 = snap(row_line, top - 1, 0, H - 2) + 1 if tf else 0
    y2 = snap(row_line, bot, 0, H - 2) + 1 if bf else H
    return (x1, y1, x2, y2), sum((lf, rf, tf, bf))


def detect(src: str, info: E.MediaInfo):
    """-> (rect [x,y,w,h] normalized or None, message)"""
    if not HAVE_CV:
        return None, "مكتبة OpenCV مو مثبتة — شغّل Run.bat مرة ثانية."
    frames = _grab_frames(src, info)
    if frames is None or len(frames) < 2:
        return None, "ما قدرت أقرأ المقطع."
    H, W = frames.shape[1:]
    face = _find_face(frames)
    if face is None:
        return None, "ما لقيت وجه ثابت في المقطع. حدد مكان الكاميرا يدويًا."
    fx, fy, fw, fh = face
    (x1, y1, x2, y2), found = find_rect(frames, face)
    area = (x2 - x1) * (y2 - y1) / (W * H)
    if found < 1 or area > 0.6:
        # no clear borders: take a generous box around the face
        bw, bh = fw * 2.6, fh * 3.0
        cx, cy = fx + fw / 2, fy + fh * 0.75
        x1, x2 = max(0, cx - bw / 2), min(W, cx + bw / 2)
        y1, y2 = max(0, cy - bh / 2), min(H, cy + bh / 2)
        msg = "لقيت وجهك ✓ (حدود الكاميرا مو واضحة، فأخذت مربع حوله — عدّله لو تبي)"
    else:
        # include the border line itself
        pad = max(2, int(0.012 * max(W, H)))
        x1, y1 = max(0, x1 - pad), max(0, y1 - pad)
        x2, y2 = min(W, x2 + pad), min(H, y2 + pad)
        msg = "تم تحديد الفيس كام تلقائيًا ✓"
    return [round(float(x1) / W, 4), round(float(y1) / H, 4), round(float(x2 - x1) / W, 4),
            round(float(y2 - y1) / H, 4)], msg


def overlay_info(path: str):
    """For a PNG frame: -> ([w, h], hole [x,y,w,h] normalized or [0,0,1,1]).
    The hole is the transparent window where the camera should show."""
    if not HAVE_CV:
        return None, [0, 0, 1, 1]
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None, [0, 0, 1, 1]
    h, w = img.shape[:2]
    if img.ndim < 3 or img.shape[2] < 4:
        return [int(w), int(h)], [0, 0, 1, 1]
    transp = (img[:, :, 3] < 40).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(transp, connectivity=4)
    best = None
    cy, cx = h // 2, w // 2
    if transp[cy, cx]:
        best = labels[cy, cx]
    else:
        area = 0
        for i in range(1, n):
            x, y, bw, bh, a = stats[i]
            touches = x == 0 or y == 0 or x + bw >= w or y + bh >= h
            if not touches and a > area:
                best, area = i, a
    if best is None or best == 0:
        return [int(w), int(h)], [0, 0, 1, 1]
    x, y, bw, bh, a = stats[best]
    if a < 0.05 * w * h:
        return [int(w), int(h)], [0, 0, 1, 1]
    # grow a little so the camera tucks under the frame edges
    gx, gy = max(2, int(bw * 0.01)), max(2, int(bh * 0.01))
    x, y = max(0, x - gx), max(0, y - gy)
    bw, bh = min(w - x, bw + 2 * gx), min(h - y, bh + 2 * gy)
    return [int(w), int(h)], [round(float(x) / w, 4), round(float(y) / h, 4),
                              round(float(bw) / w, 4), round(float(bh) / h, 4)]
