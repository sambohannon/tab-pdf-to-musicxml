"""Pictures in a PDF, and what is printed around a tab line: section, tempo, lyrics, let ring."""
import re, subprocess, zlib
import numpy as np
import find, letters
DARK = 190      # chord sheets have grey words


def pictures(raw, most=60_000_000):
    """The page or line pictures of a PDF, in grey."""
    out = []
    for m in re.finditer(rb"<<[^<>]*/Subtype\s*/Image\b(?:[^<>]|<<[^<>]*>>)*>>\s*stream\r?\n", raw):
        head = m[0]; num = lambda k: int((re.search(rb"/" + k + rb" (\d+)(?! \d+ R)", head) or [0, 0])[1]); w, h = num(b"Width"), num(b"Height")
        if not 0 < w * h * 3 <= most or w < 600: continue
        if b"/DCTDecode" in head:      # a photo (JPEG)
            d = subprocess.run(["ffmpeg", "-v", "error", "-f", "mjpeg", "-i", "-", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], input=raw[m.end():m.end() + (num(b"Length") or most)], capture_output=True).stdout
            if len(d) == w * h: out.append(np.frombuffer(d, np.uint8).reshape(h, w))
        elif b"/FlateDecode" in head and b"/DeviceRGB" in head and num(b"BitsPerComponent") == 8:
            d = zlib.decompressobj().decompress(raw[m.end():], w * h * 3)
            if len(d) == w * h * 3: out.append(np.frombuffer(d, np.uint8).reshape(h, w, 3).min(2))
    return out


def size(v, row, font):
    """What the letters of a row are measured by: a capital's height."""
    return 19 * v.shape[1] / 1588 if font == "mono" else max(1, letters.base(row) - min(b[1] for b in row))


def sheet_rows(v):
    """Rows of letters on a chord sheet, without a logo or anything else far to the right of its first line."""
    out = letters.rows(v, DARK, 60, 3)
    if out and max(b[3] - b[1] for b in out[0]) > 40: out[0] = next(out[0][:i + 1] for i in range(len(out[0])) if i + 1 == len(out[0]) or out[0][i + 1][0] - out[0][i][2] > 100)
    return [r for r in out if r]


def tab_rows(v):
    """Rows of letters above and below the tab: [(kind, boxes, line)], and the space between two strings."""
    ys, g = find.staff(v); out = []; low = int(ys[5] + 2.95 * g); high = int(ys[0] - .3 * g)
    move = lambda r, a: [[b[0], b[1] + a, b[2], b[3] + a] for b in r]
    above = [b for r in letters.rows(v[:high], 128, 1.6 * g, .05 * g) for b in r]; groups = []
    for b in sorted(above, key=lambda b: b[3]):
        if groups and b[3] - groups[-1][-1][3] <= .2 * g: groups[-1].append(b)
        else: groups.append([b])
    for r in groups:
        r.sort(); line = letters.base(r); tall = max(b[3] - b[1] for b in r)
        if line < ys[0] - 1.4 * g and tall > .7 * g: out.append(("title", r, line))
        elif ys[0] - 1.4 * g <= line < ys[0] - .6 * g and tall > .7 * g: out.append(("bold", r, line))
    for r in letters.rows(v[low:], 128, 1.6 * g, .05 * g):
        r = move(r, low); cut = max(b[3] for b in r) >= v.shape[0]
        if len(r) > 1: out.append(("cut" if cut else "lyric", r, letters.base(r)))
    return out, g


def tab_row(v, kind):
    R, g = tab_rows(v); R = [r for r in R if r[0] == kind]; return R[-1][1], R[-1][2], g


SECTIONS = "Intro Verse Chorus Pre-Chorus Post-Chorus Bridge Solo Outro Interlude Instrumental Refrain Hook Breakdown Break Coda Ending Riff Tag".split()
DASH = "–"


def section(text):
    """A section name with letters never seen before is still known if it is near a usual one."""
    m = re.fullmatch(r"(.*?)(\d*)", text); near = lambda s: sum(a != b for a, b in zip(s, m[1])) if len(s) == len(m[1]) else 9
    best = min(SECTIONS, key=near); return ((best if near(best) <= len(best) // 3 else m[1]) + " " + m[2]).strip()


def around(v, K):
    """What is printed around one tab line: {"title": (x, name), "tempo": n, "words": [(text, x, goes on from before, goes on after)], "ring": [(x0, x1)], "unsure": [(x, why)], "cut"}."""
    R, g = tab_rows(v); out = {"title": [], "tempo": None, "words": [], "ring": [], "unsure": [], "cut": False}
    for kind, r, line in R:
        if kind == "cut" and max(b[3] - b[1] for b in r) < .6 * g: out["cut"] = True; continue
        L = [(*letters.letter(letters.feature(v, b, line, g), K, "bold" if kind in ("title", "bold") else "lyric"), b) for b in r]
        if kind == "title":
            part = [[L[0]]]
            for a, b in zip(L, L[1:]): part.append([b]) if b[2][0] - a[2][2] > 1.5 * g else part[-1].append(b)
            out["title"] += [((p[0][2][0] + p[-1][2][2]) / 2, section("".join(l for l, _, _ in p))) for p in part if len(p) > 1]
        elif kind == "bold":
            m = re.search(r"=(\d{2,3})$", "".join(l for l, _, _ in L)); worst = max(d for _, d, _ in L[-4:])
            if m and 20 <= int(m[1]) <= 400:
                out["tempo"] = int(m[1])
                if worst > .12: out["unsure"].append((L[0][2][0], f"tempo {m[1]}"))
        else: lyric(L, g, out)
    return out


def lyric(L, g, out):
    i, token, linked = 0, None, False
    def end(after):
        nonlocal token
        if token:
            t = re.sub(r"^(['‘“\"]*)l(?=$|['’,.!?])", r"\1I", token[0].replace("''", '"')); out["words"].append((t, (token[1] + token[2]) / 2, token[4], after))
            if token[3] > .13: out["unsure"].append((token[1], f"the word {t}"))
        token = None
    while i < len(L):
        l, d, b = L[i]
        if "".join(x[0] for x in L[i:i + 7]) == "letring":
            end(False); j = i + 7; x1 = L[i + 6][2][2]
            while j < len(L) and L[j][2][3] - L[j][2][1] < .15 * g and L[j][2][0] - x1 < g: x1 = L[j][2][2]; j += 1
            if j < len(L) and L[j][1] > .13 and L[j][2][2] - L[j][2][0] < .9 * g and L[j][2][0] - x1 < g and L[j][2][3] - L[j][2][1] > .4 * g: x1 = L[j][2][2]; j += 1
            out["ring"].append((b[0], x1)); i = j; linked = False; continue
        if l == DASH: end(True); linked = True
        else:
            if token and b[0] - token[2] > .25 * g: end(False)
            if token: token[0] += l; token[2] = b[2]; token[3] = max(token[3], d)
            else: token = [l, b[0], b[2], d, linked]; linked = False
        i += 1
    end(linked)


def tuning(text):
    """Six note names, lowest first, get the height nearest to a normal guitar's strings."""
    N = "C C# D D# E F F# G G# A A# B".split(); flat = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}
    t = [flat.get(x, x) for x in re.findall(r"[A-G][#b]?", text.replace("♯", "#").replace("♭", "b"))]
    if len(t) != 6: return None
    out = []
    for x, usual in zip(t, (40, 45, 50, 55, 59, 64)):
        p = min((N.index(x) + 12 * k for k in range(1, 9)), key=lambda p: abs(p - usual)); out.append(f"{x}{p // 12 - 1}")
    return " ".join(out)


def heading(lines):
    """Title, artist and tuning from the PDF's own text, as [(size, text)]."""
    out = {}
    if lines and lines[0][0] > 40: out["title"] = lines[0][1]
    if len(lines) > 1 and 24 < lines[1][0] < lines[0][0]: out["artist"] = lines[1][1]
    for _, t in lines:
        if t.startswith("Tuning:") and tuning(t[7:]): out["tuning"] = tuning(t[7:]); break
    return out
