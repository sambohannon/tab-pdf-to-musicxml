#!/usr/bin/python3
"""Draws a made-up tab and a made-up chord sheet, puts them in PDFs, reads them back and compares: test.py. One line if all is well."""
import base64, json, os, subprocess, sys, tempfile, zlib
import xml.etree.ElementTree as E
import numpy as np
HERE = os.path.dirname(os.path.realpath(__file__)); G = 32; TOP = 130
SHAPES = {}
for label, wide, data in json.load(open(HERE + "/shapes.json")): SHAPES.setdefault(label, (wide, np.frombuffer(base64.b64decode(data), np.uint8).reshape(24, 16)))
# (sixteenths, {string: fret}) of every note
BARS = [[(2, {6: "0"}), (2, {5: "1"}), (2, {4: "2"}), (2, {3: "3"}), (2, {2: "4"}), (2, {1: "5"}), (2, {2: "6"}), (2, {3: "7"})],
        [(4, {4: "8"}), (4, {5: "9", 3: "X"}), (8, {1: "10", 6: "0"})]]
WANT = ["6.0e 5.1e 4.2e 3.3e 2.4e 1.5e 2.6e 3.7e", "4.8q 5.9+3.xq 1.10+6.0h"]


LETTERS = {}
for font, L in json.load(open(HERE + "/letters.json")).items():
    for l in L: LETTERS.setdefault((font, l[0]), l)


def write(v, text, x, line, font, size, step=None, lefts=None):
    """Draws words with their letters standing on `line`; every letter `step` wide, or as wide as it is."""
    for c in text:
        if c != " ":
            _, w, h, low, data = LETTERS[font, c]; w, h, y1 = max(1, round(w * size)), max(1, round(h * size)), line + round(low * size); a = np.frombuffer(base64.b64decode(data), np.uint8).reshape(24, 16)
            a = a[np.linspace(0, 23, h).round().astype(int)][:, np.linspace(0, 15, w).round().astype(int)]; at = x + (int((step - w) / 2) if step else 0)
            v[y1 - h:y1, at:at + w] = np.minimum(v[y1 - h:y1, at:at + w], 255 - a)
        x += step or (int(.6 * size) if c == " " else w + max(2, int(.08 * size)))


def chord_sheet():
    v = np.full((2246, 1588), 255, np.uint8); mono = lambda t, line: [write(v, c, int(151 + 15.6 * i), line, "mono", 19, 15) for i, c in enumerate(t)]
    write(v, "Made Day Chords by Nobody", 151, 152, "sans", 38); write(v, "Tuning: D A D G B E", 151, 250, "sans", 20); write(v, "CHORDS", 151, 347, "sans", 23)
    for i, (name, dots, mute) in enumerate((("C", {1: 3, 2: 2, 4: 1}, [0]), ("G", {0: 3, 1: 2, 5: 3}, []))):
        x = 155 + 134 * i; write(v, name, x + 28, 420, "mono", 19, 15); v[449:453, x:x + 72] = 0
        for f in range(1, 6): v[449 + 16 * f:451 + 16 * f, x:x + 72] = 170
        for t in range(6): v[449:531, x + 14 * t:x + 14 * t + 2] = 150 if t in mute else 0
        for t, f in dots.items(): v[449 + 16 * f - 13:449 + 16 * f - 3, x + 14 * t - 4:x + 14 * t + 6] = 0
        for t in mute: v[433:442, x + 14 * t - 4:x + 14 * t + 5] = np.where(np.eye(9) + np.eye(9)[::-1] > 0, 0, 255)
    write(v, "STRUMMING PATTERN", 151, 655, "sans", 23); write(v, "VERSE 78 bpm", 151, 712, "sans", 18)
    for i, (l, d) in enumerate(zip("1&2&3&4&", "DUDUDUDU")):
        x = 159 + 36 * i; write(v, l, x - 6, 814, "count", 14); v[754:790, x - 1:x + 1] = 0
        for k in range(8): r = slice(x - 7 + k, x + 7 - k); v[(782 + k) if d == "D" else (761 - k), r] = 0
    for t, y in (("[Verse]", 960), ("C        G", 1030), ("one made up day", 1067), ("  C", 1103), ("so it goes", 1140)): mono(t, y)
    return v


def digit(v, label, x, y):
    wide, a = SHAPES[label]; w = round(wide * 4); xs = np.linspace(0, 15, w).round().astype(int)
    v[y - 12:y + 12, x - 3:x + w + 3] = 255; v[y - 12:y + 12, x:x + w] = 255 - a[:, xs]
    return w


def draw():
    v = np.full((TOP + 10 * G, 1500), 255, np.uint8); low = TOP + 5 * G
    for s in range(6): v[TOP + s * G:TOP + s * G + 2, 20:1480] = 0
    for x in (20, 880, 1478): v[TOP:low + 2, x:x + 2] = 0
    for start, step, bar in ((80, 100, BARS[0]), (950, 180, BARS[1])):
        stems = []
        for i, (size, frets) in enumerate(bar):
            x = start + i * step; stem = x + 8
            for s, f in frets.items():
                at = x
                for c in f: at += digit(v, c, at, TOP + (s - 1) * G + 1) + 4
            v[low + int((1.5 if size == 8 else .5) * G):low + 3 * G, stem:stem + 2] = 0; stems.append(stem)
        if bar[0][0] == 2:
            for a, b in zip(stems[::4], stems[3::4]): v[low + 3 * G - 8:low + 3 * G, a:b + 2] = 0      # beams
    write(v, "Verse 2", 25, TOP - 2 * G, "bold", G)
    write(v, "made", 60, low + 4 * G + 12, "lyric", G); write(v, "up–on", 260, low + 4 * G + 12, "lyric", G); write(v, "it", 960, low + 4 * G + 12, "lyric", G)
    return v


def pdf(v):
    d = zlib.compress(np.repeat(v[:, :, None], 3, 2).tobytes())
    return b"%%PDF-1.5\n1 0 obj\n<< /Length %d /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode >>\nstream\n" % (len(d), v.shape[1], v.shape[0]) + d + b"\nendstream\nendobj\n"


def chords(bar):
    out = []
    for n in bar.iter("note"): out.append([n]) if n.find("chord") is None else out[-1].append(n)
    return out


def run(t, *more): return subprocess.run([sys.executable, HERE + "/read.py", t + "/a.pdf", t + "/out", *more], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as t:
    open(t + "/a.pdf", "wb").write(pdf(draw())); open(t + "/truth", "w").write(" | ".join(WANT))
    r = run(t, "--truth", t + "/truth", "--title", "Made up"); say = r.stdout + r.stderr
    if r.returncode or "numbers right 13 of 13, invented 0; lengths and ties right 11 of 11" not in say or "unsure, bar" in say: sys.exit("FAIL: the made-up tab was read wrong\n" + say)
    if "<work-title>Made up<" not in open(t + "/out/song.musicxml").read(): sys.exit("FAIL: the title is missing")
    got = E.parse(t + "/out/song.musicxml"); words = [(a.text, b.text) for a, b in zip(got.iter("syllabic"), got.iter("text"))]
    if words != [("single", "made"), ("begin", "up"), ("end", "on"), ("single", "it")] or [x.text for x in got.iter("rehearsal")] != ["Verse 2"]: sys.exit(f"FAIL: the words or the section of the tab were read wrong: {words}")
    open(t + "/a.pdf", "wb").write(pdf(chord_sheet())); r = run(t); say = r.stdout + r.stderr
    if r.returncode: sys.exit("FAIL: the made-up chord sheet\n" + say)
    got = E.parse(t + "/out/song.musicxml"); bars = list(got.iter("measure")); frets = lambda b: ["".join(n.findtext(".//fret") for n in c) for c in chords(b)]
    checks = {"title": got.findtext(".//work-title") == "Made Day", "artist": got.findtext(".//creator") == "Nobody", "tempo": got.find(".//sound").get("tempo") == "78", "tuning": got.findtext(".//tuning-step") == "D",
              "three bars": len(bars) == 3, "chords": [h.findtext(".//root-step") for h in got.iter("harmony")] == list("CGC"), "shapes": [frets(b)[0] for b in bars] == ["32010", "320003", "32010"],
              "strums": [n.tag for n in bars[0].iter() if n.tag.endswith("-bow")] == ["down-bow", "up-bow"] * 4, "words": [" ".join(x.text for x in b.iter("text")) for b in bars] == ["one made", "up day so", "it goes"], "the guess is said": "how long the chords last" in say}
    if not all(checks.values()): sys.exit(f"FAIL: the made-up chord sheet: {', '.join(k for k, ok in checks.items() if not ok)}\n{say}{[' '.join(x.text for x in b.iter('text')) for b in bars]}")
    open(t + "/a.pdf", "wb").write(b"%PDF-1.5\nnothing here"); r = run(t)
    if not r.returncode or "no tab pictures" not in r.stderr: sys.exit("FAIL: a PDF without tab should be refused\n" + r.stdout + r.stderr)
print("PASS")
