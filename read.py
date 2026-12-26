#!/usr/bin/python3
"""Reads printed guitar tab from a PDF whose tab lines are pictures (Ultimate Guitar printed from Firefox) into MusicXML.
read.py FILE.pdf OUTPUT_FOLDER --tuning "D2 A2 E3 A3 C#4 E4" [--line N] [--tempo 88] [--title T] [--text] [--truth FILE.txt]
Runs in a sandbox: no internet, no home folder, the PDF read-only. Anything it is unsure of is listed, never guessed silently.
Not read: let ring, lyrics, section names, strum arrows, tempo, tuning; rests and single notes with a flag have not been seen yet."""
import argparse, base64, json, os, re, shutil, subprocess, sys, zlib
from xml.sax.saxutils import escape
HERE = os.path.dirname(os.path.realpath(__file__))


def pictures(raw, most=60_000_000):
    import numpy as np
    for m in re.finditer(rb"/Subtype /Image\s*/Width (\d+)\s*/Height (\d+)\s*/ColorSpace /DeviceRGB\s*/BitsPerComponent 8\s*/Filter /FlateDecode[^>]*>>\s*stream\r?\n", raw):
        w, h = int(m[1]), int(m[2])
        if w * h * 3 > most: continue
        d = zlib.decompressobj().decompress(raw[m.end():], w * h * 3)
        if len(d) == w * h * 3: yield np.frombuffer(d, np.uint8).reshape(h, w, 3).min(2)


def save(path, v, step=2):
    """A grey PNG, made smaller by averaging."""
    import numpy as np, struct
    h, w = v.shape[0] // step * step, v.shape[1] // step * step
    a = v[:h, :w].reshape(h // step, step, w // step, step).mean((1, 3)).astype(np.uint8)
    k = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    rows = np.concatenate([np.zeros((a.shape[0], 1), np.uint8), a], 1).tobytes()
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + k(b"IHDR", struct.pack(">IIBBBBB", a.shape[1], a.shape[0], 8, 0, 0, 0, 0)) + k(b"IDAT", zlib.compress(rows)) + k(b"IEND", b""))


def known():
    import numpy as np
    return [(l, np.append(np.frombuffer(base64.b64decode(b), np.uint8) / 255, w)) for l, w, b in json.load(open(HERE + "/shapes.json"))]


def name(v, box, K):
    """The best reading of one glyph, and why it is unsure, if it is."""
    import numpy as np, find
    f = find.shape(v, box); d = {}
    for l, k in K: d[l] = min(d.get(l, 9), float(np.abs(k - f).mean()))
    one, two = sorted(d, key=d.get)[:2]
    return one, "" if d[one] < .125 and d[two] - d[one] > .03 else f"looks like {one} ({d[one]:.2f}), or {two} ({d[two]:.2f})"


def read(v):
    """Bars of one line: {"notes": [{"x", "frets": {string: fret}, "len": sixteenths, "dot", "tied", "short", "marks": {string: mark}}], "unsure": [...]}."""
    import find
    K = known(); gl, dots, other, clean, ys, g = find.pieces(v); ink = v < 128
    lines = find.bars(ink, ys, g); st = find.stems(ink, ys, g); frets, odd = [], []
    for s, b in gl:
        l, why = name(v, b, K)
        if why: odd.append(((b[0] + b[2]) / 2, f"string {s}: {why}"))
        near = [t for t in frets if t[0] == s and 0 <= b[0] - t[2] < .45 * g]      # a second digit of the same number
        if near: near[0][2] = b[2]; near[0][3] += l
        else: frets.append([s, b[0], b[2], l])
    out, edges = [], [a for a, _ in lines] + ([v.shape[1]] if not lines or v.shape[1] - lines[-1][1] > 2 * g else [])
    for a, z in zip(edges, edges[1:]):
        bar = {"notes": [], "unsure": [t for x, t in odd if a < x < z]}; here = [t for t in frets if a < (t[1] + t[2]) / 2 < z]; notes = bar["notes"]
        def add(x, mine, length):
            mine = sorted(mine); x0, x1 = min([t[1] for t in mine] or [x]), max([t[2] for t in mine] or [x])
            ends = [ys[t[0] - 1] for t in mine]
            hug = lambda x: any(b[2] - b[0] < .8 * g and b[1] < min(ends) and b[3] > max(ends) and b[0] < x < b[2] for b in other)      # a bracket beside the number
            small = lambda l, r: bool(mine) and any(q[3] - q[1] > .6 * g and .05 * g < q[2] - q[0] < .4 * g for q in find.lines_between(clean, l, r, min(ends) - .5 * g, max(ends) + .5 * g))
            brackets = bool(mine) and small(x0 - .4 * g, x0) and small(x1, x1 + .4 * g) or bool(mine) and any(hug(x0 - k * g / 20) for k in range(1, 9)) and any(hug(x1 + k * g / 20) for k in range(1, 9))
            dot = any(0 < b[0] - x < .9 * g and ys[5] + .3 * g < b[1] < ys[5] + 3 * g for b in dots)
            short = any(abs((b[0] + b[2]) / 2 - x) < .2 * g and ys[0] - 1.3 * g < b[1] < ys[0] - .4 * g for b in dots)
            notes.append({"x": x, "x0": x0, "x1": x1, "frets": {t[0]: t[3] for t in mine}, "len": length * 3 // 2 if dot else length, "dot": dot, "tied": brackets or not mine, "short": short, "marks": {}})
        for x, l, r, low in st:
            if not a < x < z: continue
            mine = [t for t in here if t[1] - 2 <= x <= t[2] + 2]; here = [t for t in here if t not in mine]; n = max(l, r)
            add(x, mine, 4 >> n if n else 8 if low else 4)
            if n > 2: bar["unsure"].append("more than two beams")
        cols = []
        for t in sorted(here, key=lambda t: t[1]):      # numbers without a stem: a whole note
            c = (t[1] + t[2]) / 2
            if cols and abs(c - cols[-1][0]) < .4 * g: cols[-1][1].append(t)
            else: cols.append((c, [t]))
        for c, mine in cols: add(c, mine, 16)
        if cols and len(notes) > 1: bar["unsure"].append("a number without a stem among others")
        notes.sort(key=lambda n: n["x"])
        for p, n in zip(notes, notes[1:]):
            for s in set(p["frets"]) & set(n["frets"]):
                y = ys[s - 1]; gap = n["x0"] - p["x1"]
                if find.curve(v, gl, p["x"], n["x"], y, g):
                    one, two = p["frets"][s], n["frets"][s]; p["marks"][s] = "tie" if one == two else "hammer" if one < two else "pull"
                    if len(one) != len(two) or "X" in one + two: bar["unsure"].append(f"string {s}: a curve")
                across = find.lines_between(clean, p["x1"] + 1, n["x0"] - 1, y - .45 * g, y + .45 * g)
                if any(b[2] - b[0] > .5 * gap and b[3] - b[1] > .25 * g for b in across): p["marks"][s] = "slide"
        for p, n in zip(notes, notes[1:] + [None]):      # a slide that goes nowhere
            for s in p["frets"]:
                if p["marks"].get(s) == "slide": continue
                y = ys[s - 1]; end = min(p["x1"] + 1.4 * g, (n["x0"] if n and s in n["frets"] else z) - 1)
                if any(.5 * g < b[2] - b[0] < 1.1 * g and .4 * g < b[3] - b[1] < g and b[0] - p["x1"] < .4 * g + 8 for b in find.lines_between(clean, p["x1"] + 1, end, y - 1.1 * g, y + .1 * g)): p["marks"][s] = "slide out"
        out.append(bar)
    return out


def finish(bars):
    """What needs the bar before: a stem without a number, and numbers in brackets, go on from the note before."""
    last = None
    for b in bars:
        for n in b["notes"]:
            if n["tied"]:
                if last and (not n["frets"] or n["frets"] == last["frets"]):
                    n["frets"] = dict(last["frets"])
                    for s in n["frets"]: last["marks"][s] = "tie"
                else: b["unsure"].append("a number in brackets, or a stem without a number, that does not go on from the note before")
            last = n
        b["size"] = sum(n["len"] for n in b["notes"])
        if b["size"] % 4: b["unsure"].append(f"the lengths add up to {b['size']} sixteenths, which is unusual")
    sizes = [b["size"] for b in bars if b["size"]]
    for i, b in enumerate(bars):
        if not b["size"]: b["size"] = next((c["size"] for c in bars[i:] if c["size"]), sizes[-1] if sizes else 16)
    return bars


NAMES = "C C# D D# E F F# G G# A A# B".split()
TYPES = {16: "whole", 8: "half", 4: "quarter", 2: "eighth", 1: "16th"}


def musicxml(bars, tuning, tempo, title):
    open_ = [NAMES.index(t[:-1]) + 12 * (int(t[-1]) + 1) for t in tuning]     # string 6 first
    x = ['<?xml version="1.0" encoding="UTF-8"?>', f'<score-partwise version="4.0"><work><work-title>{escape(title)}</work-title></work><part-list><score-part id="P1"><part-name>Guitar</part-name></score-part></part-list><part id="P1">']
    size, before = None, {}
    for i, b in enumerate(bars, 1):
        x.append(f'<measure number="{i}">'); time = ""
        if b["size"] != size:
            size = b["size"]; time = "<time><beats>6</beats><beat-type>8</beat-type></time>" if size == 12 else f"<time><beats>{size // 4 if size % 4 == 0 else size}</beats><beat-type>{4 if size % 4 == 0 else 16}</beat-type></time>"
        if i == 1:
            tune = "".join(f'<staff-tuning line="{k}"><tuning-step>{t[0]}</tuning-step>{"<tuning-alter>1</tuning-alter>" if "#" in t else ""}<tuning-octave>{t[-1]}</tuning-octave></staff-tuning>' for k, t in enumerate(tuning, 1))
            x.append(f'<attributes><divisions>4</divisions>{time}<clef><sign>TAB</sign><line>5</line></clef><staff-details><staff-lines>6</staff-lines>{tune}</staff-details></attributes>')
            x.append(f'<direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>{tempo}</per-minute></metronome></direction-type><sound tempo="{tempo}"/></direction>')
        elif time: x.append(f"<attributes>{time}</attributes>")
        if not b["notes"]: x.append(f'<note><rest measure="yes"/><duration>{size}</duration></note>')
        for n in b["notes"]:
            typ = f'<type>{TYPES[n["len"] * 2 // 3 if n["dot"] else n["len"]]}</type>{"<dot/>" if n["dot"] else ""}'
            if not n["frets"]: x.append(f'<note><rest/><duration>{n["len"]}</duration>{typ}</note>')
            for k, (s, f) in enumerate(n["frets"].items()):
                dead = "X" in f; p = open_[6 - s] + (0 if dead else int(f)); nm = NAMES[p % 12]; m, was = n["marks"].get(s), before.get(s)
                ends = [("stop", was)] if was else []; ends += [("start", m)] if m and m != "slide out" else []
                tie = "".join(f'<tie type="{t}"/>' for t, w in ends if w == "tie"); note = "".join(f'<tied type="{t}"/>' for t, w in ends if w == "tie")
                note += "".join(f'<slide line-type="solid" type="{t}"/>' for t, w in ends if w == "slide")
                tech = f"<string>{s}</string><fret>{0 if dead else f}</fret>" + "".join(f'<{w}-o{"n" if w == "hammer" else "ff"} type="{t}">{w[0].upper() if t == "start" else ""}</{w}-o{"n" if w == "hammer" else "ff"}>' for t, w in ends if w in ("hammer", "pull"))
                art = ("<staccato/>" if n["short"] else "") + ("<doit/>" if m == "slide out" else "")
                x.append(f'<note>{"<chord/>" if k else ""}<pitch><step>{nm[0]}</step>{"<alter>1</alter>" if "#" in nm else ""}<octave>{p // 12 - 1}</octave></pitch><duration>{n["len"]}</duration>{tie}{typ}{"<notehead>x</notehead>" if dead else ""}<notations>{note}<technical>{tech}</technical>{f"<articulations>{art}</articulations>" if art else ""}</notations></note>')
            before = {s: m for s, m in n["marks"].items() if m != "slide out"}
        x.append("</measure>")
    return "\n".join(x) + "\n</part></score-partwise>\n"


def written(xml, marks=False):
    """What the finished MusicXML says, one string a bar: 5.3e is string 5 fret 3, an eighth (w h q e s, "." dotted); + joins a chord, ~ goes on from the note before.
    With marks: h hammer, p pull, / slide, ^ slide out, ' short, after the fret."""
    import xml.etree.ElementTree as E
    out = []; L = {"whole": "w", "half": "h", "quarter": "q", "eighth": "e", "16th": "s"}
    for m in E.fromstring(xml).iter("measure"):
        bar = []
        for n in m.iter("note"):
            if n.find("rest") is not None: continue
            has = lambda tag, t="start": any(e.get("type") == t for e in n.iter(tag))
            f = n.findtext(".//string") + "." + ("x" if n.findtext("notehead") == "x" else n.findtext(".//fret"))
            if marks: f += "h" * has("hammer-on") + "p" * has("pull-off") + "/" * has("slide") + "^" * (n.find(".//doit") is not None) + "'" * (n.find(".//staccato") is not None)
            size = {"w": 16, "h": 8, "q": 4, "e": 2, "s": 1}[L[n.findtext("type")]]; dot = n.find("dot") is not None
            if int(n.findtext("duration")) != (size * 3 // 2 if dot else size): f += "!length!"
            if n.find("chord") is None: bar.append([has("tie", "stop"), [f], L[n.findtext("type")] + "." * dot])
            else: bar[-1][0] &= has("tie", "stop"); bar[-1][1].append(f)
        out.append(" ".join("~" * t + "+".join(f) + l for t, f, l in bar))
    return out


def compare(got, truth):
    """Every number and length in the finished file against the ones read from the picture by eye."""
    def cut(n): m = re.fullmatch(r"(~?)(.*?)([whqes]\.?)", n); return m[1], set(m[2].split("+")), m[3]
    good = all_ = extra = rg = ra = 0; wrong = []
    for i in range(max(len(got), len(truth))):
        t, h = (x[i].split() if i < len(x) else [] for x in (truth, got))
        for j in range(max(len(t), len(h))):
            w, r = (cut(x[j]) if j < len(x) else ("", set(), None) for x in (t, h))
            good += len(w[1] & r[1]); all_ += len(w[1]); extra += len(r[1] - w[1]); ra += w[2] is not None; rg += w[2] is not None and (w[0], w[2]) == (r[0], r[2])
            if w != r: wrong.append(f"bar {i + 1} note {j + 1}: page {t[j] if j < len(t) else 'nothing'}, file {h[j] if j < len(h) else 'nothing'}")
    print(f"bars {len(got)} of {len(truth)}; numbers right {good} of {all_}, invented {extra}; lengths and ties right {rg} of {ra}"); print(*wrong[:10], sep="\n", end="\n" if wrong else "")


def inside(a):
    sys.path.insert(0, HERE); sys.dont_write_bytecode = True
    pics = list(pictures(open("/in.pdf", "rb").read()))
    if not pics: sys.exit("no tab pictures found in this PDF; only tabs printed to PDF from Firefox are known to work")
    if a.pictures:
        import numpy as np
        wide = max(p.shape[1] for p in pics); rows = [np.pad(p, ((0, 12), (0, wide - p.shape[1])), constant_values=255) for p in pics]
        for i in range(0, len(rows), 4): save(f"/out/lines-{i + 1}.png", np.concatenate(rows[i:i + 4]), 1 if a.pictures > 1 else 2)
        return print(f"{len(pics)} lines, four to a picture: lines-N.png")
    want = range(1, len(pics) + 1) if a.line == "all" else [int(a.line)]
    if not all(1 <= n <= len(pics) for n in want): sys.exit(f"line {a.line} not found, the PDF has {len(pics)} pictures")
    if a.learn: return learn(pics[want[0] - 1], *a.learn.split("="))
    bars, first = [], {}
    for n in want:
        first[len(bars)] = n
        try: bars += read(pics[n - 1])
        except ValueError as e: print(f"unsure, line {n}: {e}, left out")
    xml = musicxml(finish(bars), a.tuning.split(), a.tempo, a.title); f = "song" if a.line == "all" else f"line-{a.line}"
    open(f"/out/{f}.musicxml", "w").write(xml)
    print(f"{f}: {len(bars)} bars, {sum(len(b['notes']) for b in bars)} notes and chords, {sum(len(n['frets']) for b in bars for n in b['notes'])} numbers")
    for i, b in enumerate(bars, 1):
        for u in b["unsure"]: print(f"unsure, bar {i}: {u}")
    if a.text:
        for i, t in enumerate(written(xml, True)): print(f"-- line {first.get(i)}\n" * (i in first) + f"{i + 1}: {t}")
    if a.truth: compare(written(xml), [t.strip() for t in open("/truth.txt").read().strip().split("|")])


def learn(v, label, like):
    """Adds the unsure glyphs of one line that look like LIKE to shapes.json as LABEL. Look at the picture first."""
    import base64, numpy as np, find
    K = known(); new = []
    for s, b in find.pieces(v)[0]:
        l, why = name(v, b, K); f = find.shape(v, b)
        if why and l == like and all(np.abs(f - k).mean() > .05 for k in new): new.append(f)
    print(json.dumps([[label, round(float(f[-1]), 3), base64.b64encode((f[:-1] * 255).round().astype(np.uint8).tobytes()).decode()] for f in new]))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("out"); p.add_argument("--tuning", default="E2 A2 D3 G3 B3 E4", help="lowest string first")
    p.add_argument("--line", default="all", help="one line, or all (default)"); p.add_argument("--text", action="store_true", help="also print what the finished file says"); p.add_argument("--learn", metavar="LABEL=LIKE", help="print shapes to add to shapes.json"); p.add_argument("--tempo", type=int, default=120); p.add_argument("--title", default="Tab"); p.add_argument("--truth"); p.add_argument("--pictures", action="count", default=0, help="only save pictures of the lines (twice: full size)"); p.add_argument("--inside", action="store_true")
    a = p.parse_args()
    if a.inside: return inside(a)
    if not os.path.isfile(a.file): sys.exit(f"no such file: {a.file}")
    if not all(re.fullmatch("[A-G]#?[0-9]", t) for t in a.tuning.split()) or len(a.tuning.split()) != 6: sys.exit('the tuning is six notes, lowest string first, sharps only: "E2 A2 D3 G3 B3 E4"')
    if not shutil.which("bwrap"): sys.exit("bubblewrap (bwrap) is needed, install it first")
    os.makedirs(a.out, exist_ok=True); r = os.path.realpath; system = []
    for p in ("/lib", "/lib64"):      # where these point differs between Linux systems
        system += ["--symlink", os.readlink(p), p] if os.path.islink(p) else ["--ro-bind-try", p, p]
    box = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr", *system, "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", HERE, "/code", "--ro-bind", r(a.file), "/in.pdf", "--bind", r(a.out), "/out"]
    if a.truth: box += ["--ro-bind", r(a.truth), "/truth.txt"]
    sys.exit(subprocess.run(box + ["/usr/bin/python3", "-I", "/code/read.py", "--inside"] + sys.argv[1:], timeout=120).returncode)


if __name__ == "__main__": main()
