"""Reads printed words: finds rows of letters in a picture and compares each letter with the ones in letters.json."""
import base64, json, os, re, zlib
import numpy as np
from find import parts, shape
HERE = os.path.dirname(os.path.realpath(__file__))


def known():
    """{font: ([label], array of features)}. A label can be two letters that touch."""
    out = {}
    if os.path.exists(HERE + "/letters.json"):
        for font, L in json.load(open(HERE + "/letters.json")).items():
            out[font] = [l[0] for l in L], np.array([np.append(np.frombuffer(base64.b64decode(l[4]), np.uint8) / 255, l[1:4]) for l in L])
    return out


def rows(v, dark, tall, gap):
    """Rows of letters as lists of boxes, top to bottom. Pieces taller than `tall` are not letters. `gap`: the space that parts two rows."""
    P = sorted((b for b in parts(v < dark) if b[3] - b[1] <= tall and b[2] - b[0] <= 3 * tall and (b[2] - b[0]) * (b[3] - b[1]) > 5), key=lambda b: b[1]); out = []
    ink = np.zeros(v.shape[0] + 1, bool)
    for b in P: ink[b[1]:b[3]] = True
    end = None
    for b in P:
        if end is None or b[1] > end + gap: out.append([])
        out[-1].append(b); end = max(end or 0, b[3])
    return [joined(r) for r in out]


def joined(row):
    """Pieces above each other are one letter: i, j, !, ?, =, :"""
    out = []
    for b in sorted(row):
        o = out[-1] if out else None
        if o and min(o[2], b[2]) - b[0] > .5 * min(o[2] - o[0], b[2] - b[0]): out[-1] = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
        else: out.append(list(b))
    return out


def base(row):
    """The height most letters stand on."""
    ends = [b[3] for b in row]; return max(ends, key=lambda e: (sum(abs(e - f) <= 1 for f in ends), e))


def feature(v, b, line, size):
    f = shape(v, b)[:-1]; return np.append(f / max(f.max(), .1), [(b[2] - b[0]) / size, (b[3] - b[1]) / size, (b[3] - line) / size])


def letter(f, K, font):
    """(label, how far off) of one letter: its own font first, another one only if that fits much better."""
    best = ("?", 9)
    for name, (labels, A) in K.items():
        d = np.abs(A[:, :-3] - f[:-3]).mean(1) + .5 * np.abs(A[:, -3:] - f[-3:]).sum(1) + (0 if name == font else .06); i = int(d.argmin())
        if d[i] < best[1]: best = labels[i], float(d[i])
    return best


def words(v, row, K, font, size, space, line=None):
    """[(text, x0, x1, worst distance)]: a gap wider than `space` parts two words."""
    line = base(row) if line is None else line; out = []
    for b in row:
        l, d = letter(feature(v, b, line, size), K, font)
        if out and b[0] - out[-1][2] <= space: o = out[-1]; out[-1] = (o[0] + l, o[1], b[2], max(o[3], d))
        else: out.append((l, b[0], b[2], d))
    return out


def page_text(raw, most=20_000_000):
    """Lines of real text in the PDF, as Firefox prints them: [(size, text)], first page first."""
    raw = raw[:most * 5]; objs = {int(m[1]): (m[2], m.end()) for m in re.finditer(rb"(?:^|\n)(\d+) 0 obj\s*(.*?)(?:stream\r?\n|endobj)", raw, re.S)}
    def stream(n):
        try: return zlib.decompressobj().decompress(raw[objs[n][1]:], most)
        except (KeyError, zlib.error): return b""
    fonts, out = {}, []
    for n, (h, _) in objs.items():
        for name, ref in re.findall(rb"/(F\d+) (\d+) 0 R", h):
            m = re.search(rb"/ToUnicode (\d+) 0 R", objs.get(int(ref), (b"",))[0])
            if not m or name in fonts: continue
            t = {}; hexa = lambda x: bytes.fromhex(x.decode()).decode("utf-16-be", "replace"); s = stream(int(m[1]))
            for part in re.findall(rb"beginbfchar(.*?)endbfchar", s, re.S):
                for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", part): t[int(a, 16)] = hexa(b); t["wide"] = len(a)
            for part in re.findall(rb"beginbfrange(.*?)endbfrange", s, re.S):
                for a, b, c in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", part):
                    for i in range(min(int(b, 16) - int(a, 16) + 1, 999)): t[int(a, 16) + i] = chr(ord(hexa(c)[-1]) + i)
            fonts[name] = t
    for m in re.finditer(rb"/Contents (\d+) 0 R", raw):
        s = stream(int(m[1])); font = {}; size = 0; y = None
        for t in re.finditer(rb"/(F\d+) ([\d.]+) Tf|([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) Tm|[-\d.]+ ([-\d.]+) Td|(\[[^\]]*\]|<[0-9A-Fa-f]+>)\s*TJ?j?", s):
            if t[1]: font, size = fonts.get(t[1], {}), float(t[2])
            elif t[3]: y = float(t[8])
            elif t[9]: y = round((y or 0) + float(t[9]), 1)
            elif t[10]:
                k = font.get("wide", 4); h = b"".join(re.findall(rb"<([0-9A-Fa-f]+)>", t[10])); w = "".join(font.get(int(h[i:i + k], 16), "?") for i in range(0, len(h) - k + 1, k))
                if out and out[-1][2] == (m[1], y): out[-1][1] += w
                else: out.append([size, w, (m[1], y)])
    return [(a, " ".join(b.split())) for a, b, _ in out if b.strip()]
