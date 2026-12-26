"""Finds strings, bar lines, fret numbers, stems, beams, dots, curves and slides in a clean picture of one tab line."""
import numpy as np


def runs(mask):
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]])); return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


def staff(v):
    """Heights of the six strings and the space between them. A string may lie between two rows of pixels and look faint."""
    rows = [(a + b - 1) / 2 for a, b in runs((v < 215).mean(1) > .6) if b - a < 4]
    for i in range(len(rows) - 5):
        s = rows[i:i + 6]; g = np.diff(s)
        if g.max() - g.min() <= 2: return s, (s[5] - s[0]) / 5
    raise ValueError("no six-line tab staff found")


def parts(ink):
    """Connected pieces: [x0, y0, x1, y1]."""
    boxes, parent, prev = [], [], []
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for y in range(ink.shape[0]):
        cur = []
        for a, b in runs(ink[y]):
            i = len(parent); parent.append(i); boxes.append([a, y, b, y + 1])
            for c, d, j in prev:
                if c <= b and d >= a: parent[find(j)] = find(i)
            cur.append((a, b, i))
        prev = cur
    out = {}
    for i, b in enumerate(boxes):
        r = find(i); o = out.get(r)
        out[r] = b[:] if o is None else [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
    return list(out.values())


def shape(v, box, H=24, W=16):
    x0, y0, x1, y1 = box; a = (255 - v[y0:y1, x0:x1].astype(float)) / 255
    ys, xs = np.linspace(0, a.shape[0] - 1, H), np.linspace(0, a.shape[1] - 1, W); yi, xi = ys.astype(int), xs.astype(int)
    y2, x2 = np.minimum(yi + 1, a.shape[0] - 1), np.minimum(xi + 1, a.shape[1] - 1); fy, fx = (ys - yi)[:, None], (xs - xi)[None]
    s = (a[yi][:, xi] * (1 - fy) + a[y2][:, xi] * fy) * (1 - fx) + (a[yi][:, x2] * (1 - fy) + a[y2][:, x2] * fy) * fx
    return np.append(s.ravel(), 6 * (x1 - x0) / (y1 - y0))      # the last value: how wide it is


def pieces(v):
    """What lies on or near the staff: fret-sized glyphs [(string, box)], and the other small pieces by kind."""
    ys, g = staff(v); ink = v < 128; glyphs, dots, other = [], [], []
    for b in parts(ink):
        x0, y0, x1, y1 = b; h, w, c = y1 - y0, x1 - x0, (y0 + y1 - 1) / 2; s = int(round((c - ys[0]) / g))
        if .5 * g < h < .95 * g and .2 * g < w < .9 * g and 0 <= s <= 5 and abs(c - ys[s]) < .17 * g and (y0 < ys[s] < y1): glyphs.append((s + 1, b))
        elif .1 * g < h < .35 * g and .1 * g < w < .35 * g and abs(h - w) <= 2: dots.append(b)
        elif ys[0] - 1.5 * g < c < ys[5] + 1.5 * g and w < 25 * g and h < 7 * g: other.append(b)
    # curves and slides are joined to the strings they cross: look again with the strings rubbed out
    clean = ink.copy()
    for y in ys:
        for r in range(int(y), int(np.ceil(y)) + 1):
            keep = ink[r - 2] & ink[min(r + 2, len(ink) - 1)] | ink[r - 1] & ink[r + 1] if abs(y - r) < 1 else ink[r]
            clean[r] = ink[r] & keep
    for _, (x0, y0, x1, y1) in glyphs: clean[y0:y1, x0:x1] = False      # a 2 or 7 has a slope like a slide
    return sorted(glyphs, key=lambda t: (t[1][0], t[0])), dots, other, clean, ys, g


def bars(ink, ys, g):
    out = []
    for a, b in runs(ink[int(ys[0]):int(ys[5]) + 1].mean(0) > .97):
        if out and a - out[-1][1] < .6 * g: out[-1][1] = b
        else: out.append([a, b])
    return out


def stems(ink, ys, g):
    """(x, beams left, beams right, starts low) of every stem under the staff. A half note's stem starts low."""
    y0, y1 = int(ys[5] + 1.8 * g), int(ys[5] + 2.2 * g); out = []
    for a, b in runs(ink[y0:y1].all(0)):
        if b - a > .3 * g: continue
        def beams(x):
            return sum(d - c >= .15 * g for c, d in runs(ink[int(ys[5] + g):int(ys[5] + 3.2 * g), x])) if 0 <= x < ink.shape[1] else 0
        k = int(.25 * g); low = not ink[int(ys[5] + .9 * g):y0, a:b].any(1).all(); out.append(((a + b - 1) / 2, beams(a - k), beams(b + k), low))
    return out


def lines_between(v, xa, xb, y0, y1):
    """Pieces in a small window between two numbers: [x0, y0, x1, y1] in the picture's own places."""
    xa, xb, y0, y1 = int(xa), int(xb), max(0, int(y0)), int(y1)
    return [[b[0] + xa, b[1] + y0, b[2] + xa, b[3] + y0] for b in parts(v[y0:y1, xa:xb])]


def curve(v, glyphs, xa, xb, y, g):
    """Is there a curve from the number at xa to the one at xb, on the string at height y? Its ends lie low, its middle at or over the string above."""
    ink = v < 128; d = xb - xa; row = lambda t: max(0, int(round(y - t * g)))
    for _, (x0, y0, x1, y1) in glyphs: ink[y0:y1, x0:x1] = False
    low = ink[row(.97):row(.74)]; high = ink[row(1.75):row(1.05)]; at = lambda f: int(xa + f * d)
    return bool(low[:, at(0):at(.3)].any() and low[:, at(.7):at(1) + 1].any() and not low[:, at(.35):at(.65)].any() and high[:, at(.35):at(.65)].any(0).mean() > .9)


def arrow(ink, n, ys, g):
    """A chord played string by string has a tall arrow just before it: "up" is from the lowest string to the highest."""
    y = [ys[s - 1] for s in n["frets"]]; a, b = int(min(y)), int(max(y)); x0, x1 = max(0, int(n["x0"] - 1.3 * g)), int(n["x0"] - .1 * g)
    for l, r in runs(ink[a:b, x0:x1].all(0)):
        if r - l > .2 * g or x1 - x0 < g / 2 or ink[int(ys[0]):int(ys[5]) + 1, x0 + l:x0 + r].all(0).any(): continue      # a bar line
        x = x0 + (l + r) // 2; k = int(.35 * g); box = ink[max(0, int(a - .8 * g)):int(b + .8 * g), max(0, x - k):x + k]; rows = [int(t.sum()) for t in box]
        head = lambda part: sum(.2 * g < t < 1.9 * k for t in part); third = len(rows) // 4; up, down = head(rows[:third]), head(rows[-third:])
        if max(up, down) >= .15 * g and up != down: return "up" if up > down else "down"
    return None
