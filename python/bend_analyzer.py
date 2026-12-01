"""Measure bend angles of laser-formed strip coupons from flatbed-scanner TIFFs.

Pipeline per image
  1. load (huge) TIFF, grayscale, downscale for processing
  2. flatten the uneven scanner background and threshold the dark strips
  3. connected components -> one per test shape; contour via cv2.findContours
  4. skeletonise -> longest path = centre line, extended to the strip tips
  5. resample centre line by arc length, pick N_BENDS (default 8) bend vertices with a
     dynamic program (piecewise-linear fit + penalty keeping spacing roughly even)
  6. fit a line to every straight segment; bend angle = change of direction between
     neighbouring segments (signed, 0 = straight)

Outputs (in --out): <image>_annotated.png, <image>_angles.csv, <image>_angles.json

Usage:
    .venv\\Scripts\\python.exe bend_analyzer.py "..\\laser_forming\\baseline bend test 1mm SS.tif"
    .venv\\Scripts\\python.exe bend_analyzer.py --all
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from skimage.morphology import skeletonize
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

Image.MAX_IMAGE_PIXELS = None
N_BENDS = 8
EVEN_WEIGHT = 30.0  # higher = bend points forced more evenly along the length
HERE = Path(__file__).resolve().parent
DEFAULT_DIR = HERE.parent / "laser_forming"


# --------------------------------------------------------------------------- loading
def load_gray(path: Path, scale: float):
    im = Image.open(path)
    dpi = float(im.info.get("dpi", (1200, 1200))[0] or 1200)
    g = np.asarray(im.convert("L"))
    if scale != 1.0:
        g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    px_per_mm = dpi / 25.4 * scale
    return g, px_per_mm


# --------------------------------------------------------------------------- segmentation
def segment(gray: np.ndarray, px_per_mm: float, min_len_mm: float = 15.0):
    """Return (mask, list of component label ids) for dark strips on uneven background."""
    small_k = 8
    sm = cv2.resize(gray, None, fx=1 / small_k, fy=1 / small_k, interpolation=cv2.INTER_AREA)
    # background = grey closing (removes thin dark strips) then smooth
    r = max(3, int(round(4 * px_per_mm / small_k)) | 1)  # >> strip thickness
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))
    bg = cv2.morphologyEx(sm, cv2.MORPH_CLOSE, se)
    bg = cv2.GaussianBlur(bg, (0, 0), r / 2)
    bg = cv2.resize(bg, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_LINEAR)
    # darkness relative to local background, normalised so the gradient doesn't matter
    diff = (bg.astype(np.float32) - gray.astype(np.float32)) / np.maximum(bg.astype(np.float32), 1)
    diff = cv2.GaussianBlur(diff, (0, 0), 1.0)
    # edge detection on the flattened image: Canny, thresholds from the gradient distribution
    # (hysteresis keeps faint edge stretches that connect to strong ones)
    n8 = np.clip(diff * 255 * 3, 0, 255).astype(np.uint8)
    n8 = cv2.GaussianBlur(n8, (0, 0), max(0.8, 0.04 * px_per_mm))
    sub = n8[::4, ::4]
    mag = np.hypot(cv2.Sobel(sub, cv2.CV_32F, 1, 0), cv2.Sobel(sub, cv2.CV_32F, 0, 1))
    hi = float(max(np.percentile(mag, 99.0) * 0.5, 40))
    edges = cv2.Canny(n8, hi * 0.4, hi)
    # strip outline = two parallel edges ~1 mm apart + end caps: close the gaps, fill inside
    k = int(round(2.5 * px_per_mm)) | 1
    ell = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, ell)
    mask = ndi.binary_fill_holes(closed > 0)
    # closing pads the strip outward; keep only filled pixels bounded by real edges:
    # a pixel stays if it lies between edge pixels (fill of the *unpadded* edge outline)
    thin = ndi.binary_fill_holes(cv2.dilate(edges, np.ones((3, 3), np.uint8)) > 0)
    mask = (mask & thin) if thin.sum() > 0.3 * mask.sum() else mask
    mask = mask.astype(np.uint8)
    # Shadows beside the strip make faint edges that the closing/fill leaks across. The metal
    # itself is far darker than any shadow, so gate the filled region on darkness: keep pixels
    # darker than half the strip's own typical darkness (a half-max edge ~ the true edge).
    vals = np.clip(diff[mask > 0] * 255 * 3, 0, 255).astype(np.uint8)
    if vals.size > 100:
        t_o, _ = cv2.threshold(vals.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        strip_level = float(np.median(vals[vals > t_o])) if np.any(vals > t_o) else float(vals.max())
        dark = diff * 255 * 3 > 0.5 * strip_level
        mask = (mask & dark).astype(np.uint8)
    # remove thin remnants (shadow streaks are much narrower than the 1 mm strip)
    ko = max(3, int(round(0.35 * px_per_mm)) | 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ko, ko)))

    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = []
    for i in range(1, n):
        w, h = stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
        if max(w, h) < min_len_mm * px_per_mm:  # strips are long; dust/specks are not
            continue
        # strip-likeness: area / (perimeter/2) ~ thickness; rejects fat blobs and hairlines
        x, y = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP]
        sub = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        cs, _ = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        per = max(cv2.arcLength(c, True) for c in cs)
        t_mm = stats[i, cv2.CC_STAT_AREA] / (per / 2) / px_per_mm
        if 0.4 <= t_mm <= 3.0:
            keep.append(i)
    # order top-to-bottom, then left-to-right
    keep.sort(key=lambda i: (stats[i, cv2.CC_STAT_TOP] + stats[i, cv2.CC_STAT_HEIGHT] / 2))
    return lab, keep, stats


# --------------------------------------------------------------------------- centre line
def skeleton_longest_path(comp: np.ndarray):
    """Longest geodesic path through the skeleton of a binary component (spurs dropped)."""
    sk = skeletonize(comp > 0)
    ys, xs = np.nonzero(sk)
    idx = -np.ones(sk.shape, np.int32)
    idx[ys, xs] = np.arange(len(ys))
    rows, cols, w = [], [], []
    for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]:
        y2, x2 = ys + dy, xs + dx
        ok = (y2 >= 0) & (y2 < sk.shape[0]) & (x2 >= 0) & (x2 < sk.shape[1])
        j = np.full(len(ys), -1)
        j[ok] = idx[y2[ok], x2[ok]]
        m = j >= 0
        rows += list(np.nonzero(m)[0])
        cols += list(j[m])
        w += [np.hypot(dy, dx)] * int(m.sum())
    n = len(ys)
    g = csr_matrix((w + w, (rows + cols, cols + rows)), shape=(n, n))
    # double sweep: farthest from arbitrary node, then farthest from that
    d0 = dijkstra(g, indices=0)
    d0[np.isinf(d0)] = -1
    a = int(np.argmax(d0))
    da, pred = dijkstra(g, indices=a, return_predecessors=True)
    da[np.isinf(da)] = -1
    b = int(np.argmax(da))
    path = [b]
    while path[-1] != a:
        path.append(pred[path[-1]])
    pts = np.stack([xs[path], ys[path]], 1).astype(np.float64)
    return pts


def smooth_and_resample(pts: np.ndarray, n: int, sigma_px: float):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    # smooth along the path (reflect-free: use 'nearest' so ends stay put)
    s = ndi.gaussian_filter1d(pts, sigma_px, axis=0, mode="nearest")
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(s, axis=0).T))]
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, s[:, 0]), np.interp(t, d, s[:, 1])], 1), d[-1]


def extend_ends(c: np.ndarray, amount: float, look: int):
    """Skeleton stops ~half a thickness short of the tips; extrapolate along end tangent."""
    def ext(p_end, p_ref):
        v = p_end - p_ref
        return p_end + v / (np.linalg.norm(v) + 1e-9) * amount
    return np.vstack([ext(c[0], c[look]), c, ext(c[-1], c[-1 - look])])


# --------------------------------------------------------------------------- bend fit
def dp_bends(c: np.ndarray, n_bends: int, even_weight: float, ppm: float):
    """Pick n_bends interior vertices of a piecewise-linear fit of polyline c.

    cost = sum squared perpendicular deviation of points from their chord
         + even_weight * sum (segment_arclen / ideal - 1)^2   (keeps spacing roughly even)
    """
    N = len(c)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    L = s[-1]
    nseg = n_bends + 1
    ideal = L / nseg
    min_gap = max(2, int(0.5 * ideal / (L / (N - 1))))
    max_gap = int(1.6 * ideal / (L / (N - 1)))

    def seg_cost(i, j):
        p, q = c[i], c[j]
        v = q - p
        ln = np.hypot(*v) + 1e-12
        seg = c[i:j + 1] - p
        dev = (seg[:, 0] * v[1] - seg[:, 1] * v[0]) / ln
        fit = float(np.sum(dev ** 2)) / ppm ** 2  # summed squared deviation, mm^2
        pen = even_weight * ((s[j] - s[i]) / ideal - 1.0) ** 2
        return fit + pen

    INF = 1e18
    cost = np.full((nseg + 1, N), INF)
    back = np.zeros((nseg + 1, N), np.int32)
    cost[0, 0] = 0
    for k in range(1, nseg + 1):
        for j in range(1, N):
            lo = max(0, j - max_gap)
            hi = j - min_gap
            if k == nseg and j != N - 1:
                continue
            best, bi = INF, -1
            for i in range(lo, hi + 1):
                if cost[k - 1, i] >= INF:
                    continue
                v = cost[k - 1, i] + seg_cost(i, j)
                if v < best:
                    best, bi = v, i
            cost[k, j], back[k, j] = best, bi
    idx = [N - 1]
    for k in range(nseg, 0, -1):
        idx.append(back[k, idx[-1]])
    return idx[::-1]  # includes both end indices


def fit_line(pts: np.ndarray):
    m = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - m)
    return m, vt[0]


def bend_angles(c: np.ndarray, idx: list[int], trim: float = 0.2):
    """Fit a line to each segment (middle part only); return vertices, signed bend angles."""
    dirs, cents = [], []
    ref = c[-1] - c[0]
    for a, b in zip(idx[:-1], idx[1:]):
        n = b - a
        seg = c[a + int(n * trim): b - int(n * trim) + 1]
        if len(seg) < 3:
            seg = c[a:b + 1]
        m, v = fit_line(seg)
        if np.dot(v, c[b] - c[a]) < 0:
            v = -v
        dirs.append(v)
        cents.append(m)
    verts, angs = [], []
    for k in range(1, len(idx) - 1):
        v1, v2 = dirs[k - 1], dirs[k]
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        ang = np.degrees(np.arctan2(cross, np.dot(v1, v2)))  # + = clockwise on screen (y down)
        # vertex = intersection of neighbouring fitted lines, if sane, else DP vertex
        p = c[idx[k]]
        A = np.array([v1, -v2]).T
        if abs(np.linalg.det(A)) > 0.05:
            t = np.linalg.solve(A, cents[k] - cents[k - 1])
            q = cents[k - 1] + t[0] * v1
            if np.hypot(*(q - p)) < 0.25 * np.hypot(*(c[idx[k + 1]] - c[idx[k - 1]])):
                p = q
        verts.append(p)
        angs.append(ang)
    return np.array(verts), np.array(angs), dirs


# --------------------------------------------------------------------------- per shape
def analyse_shape(comp_mask: np.ndarray, px_per_mm: float, n_bends: int):
    cnts, _ = cv2.findContours(comp_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(cnts, key=cv2.contourArea)
    raw = skeleton_longest_path(comp_mask)
    dt = cv2.distanceTransform(comp_mask, cv2.DIST_L2, 3)
    thickness = 2 * float(np.median(dt[skeletonize(comp_mask > 0)]))
    sm, _ = smooth_and_resample(raw, max(len(raw), 50), sigma_px=max(2.0, thickness * 0.3))
    sm = extend_ends(sm, thickness / 2, look=min(len(sm) - 1, max(5, int(thickness))))
    c, length = smooth_and_resample(sm, 240, sigma_px=1.0)
    # left end first, so angle sign / numbering is consistent between shapes
    if c[0, 0] > c[-1, 0]:
        c = c[::-1]
    idx = dp_bends(c, n_bends, even_weight=EVEN_WEIGHT, ppm=px_per_mm)
    verts, angs, dirs = bend_angles(c, idx)
    return dict(contour=contour, centerline=c, idx=idx, verts=verts, angles=angs,
                length_mm=length / px_per_mm, thickness_mm=thickness / px_per_mm)


# --------------------------------------------------------------------------- drawing
def annotate(gray, shapes, labs, scale_out=0.5, line=2):
    vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    for i, sh in enumerate(shapes, 1):
        cv2.drawContours(vis, [sh["contour"]], -1, (0, 200, 0), line)
        pts = sh["centerline"].astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(vis, [pts], False, (0, 0, 255), line)
        for k, (p, a) in enumerate(zip(sh["verts"], sh["angles"]), 1):
            cv2.circle(vis, tuple(int(v) for v in p), 6 * line, (255, 128, 0), -1)
            cv2.putText(vis, f"{k}:{a:+.1f}", (int(p[0]) + 12, int(p[1]) - 14 - 22 * (k % 2)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7 * line, (200, 0, 200), line)
        x, y = sh["centerline"][0]
        cv2.putText(vis, f"#{i}", (int(x) - 60, int(y) - 20), cv2.FONT_HERSHEY_SIMPLEX,
                    1.2 * line, (0, 0, 0), line + 1)
    if scale_out != 1:
        vis = cv2.resize(vis, None, fx=scale_out, fy=scale_out, interpolation=cv2.INTER_AREA)
    return vis


def process(path: Path, out: Path, scale: float, n_bends: int):
    gray, ppm = load_gray(path, scale)
    lab, keep, stats = segment(gray, ppm)
    print(f"{path.name}: {gray.shape[1]}x{gray.shape[0]} px @ {ppm:.2f} px/mm, "
          f"{len(keep)} shapes detected")
    shapes = []
    for i in keep:
        x, y, w, h = (stats[i, k] for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP,
                                            cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
        pad = 10
        x0, y0 = max(0, x - pad), max(0, y - pad)
        crop = (lab[y0:y + h + pad, x0:x + w + pad] == i).astype(np.uint8)
        sh = analyse_shape(crop, ppm, n_bends)
        off = np.array([x0, y0], np.float64)
        sh["contour"] = (sh["contour"] + off.astype(np.int32)).astype(np.int32)
        sh["centerline"] += off
        sh["verts"] = sh["verts"] + off
        shapes.append(sh)

    stem = path.stem.replace(" ", "_")
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / f"{stem}_annotated.png"), annotate(gray, shapes, lab, scale_out=scale))
    with open(out / f"{stem}_angles.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["shape", "length_mm", "thickness_mm"] + [f"bend{k}_deg" for k in range(1, n_bends + 1)]
                    + ["total_deg"])
        for i, sh in enumerate(shapes, 1):
            wr.writerow([i, f"{sh['length_mm']:.1f}", f"{sh['thickness_mm']:.2f}"]
                        + [f"{a:.2f}" for a in sh["angles"]] + [f"{sh['angles'].sum():.2f}"])
    with open(out / f"{stem}_angles.json", "w") as f:
        json.dump([dict(shape=i, length_mm=sh["length_mm"], thickness_mm=sh["thickness_mm"],
                        bend_angles_deg=sh["angles"].round(3).tolist(),
                        bend_points_px=(sh["verts"] / scale).round(1).tolist())
                   for i, sh in enumerate(shapes, 1)], f, indent=1)
    for i, sh in enumerate(shapes, 1):
        print(f"  #{i}: len {sh['length_mm']:.1f} mm  t {sh['thickness_mm']:.2f} mm  angles",
              " ".join(f"{a:+6.1f}" for a in sh["angles"]))
    return shapes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="*", type=Path)
    ap.add_argument("--all", action="store_true", help="process every .tif in ../laser_forming")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--scale", type=float, default=0.25, help="processing downscale (1 = full 1200 dpi)")
    ap.add_argument("--bends", type=int, default=N_BENDS)
    a = ap.parse_args()
    files = list(a.images) + (sorted(DEFAULT_DIR.glob("*.tif")) if a.all else [])
    if not files:
        ap.error("give image paths or --all")
    for f in files:
        process(f, a.out, a.scale, a.bends)


if __name__ == "__main__":
    process(DEFAULT_DIR / "5s cooldown bend test 1mm SS.tif", HERE / "out", 1.0, N_BENDS)
    
