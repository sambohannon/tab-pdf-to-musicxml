#!/usr/bin/python3
"""Draws a made-up tab, puts it in a PDF, reads it back and compares: test.py. One line if all is well."""
import base64, json, os, subprocess, sys, tempfile, zlib
import numpy as np
HERE = os.path.dirname(os.path.realpath(__file__)); G = 32; TOP = 80
SHAPES = {}
for label, wide, data in json.load(open(HERE + "/shapes.json")): SHAPES.setdefault(label, (wide, np.frombuffer(base64.b64decode(data), np.uint8).reshape(24, 16)))
# (sixteenths, {string: fret}) of every note
BARS = [[(2, {6: "0"}), (2, {5: "1"}), (2, {4: "2"}), (2, {3: "3"}), (2, {2: "4"}), (2, {1: "5"}), (2, {2: "6"}), (2, {3: "7"})],
        [(4, {4: "8"}), (4, {5: "9", 3: "X"}), (8, {1: "10", 6: "0"})]]
WANT = ["6.0e 5.1e 4.2e 3.3e 2.4e 1.5e 2.6e 3.7e", "4.8q 5.9+3.xq 1.10+6.0h"]


def digit(v, label, x, y):
    wide, a = SHAPES[label]; w = round(wide * 4); xs = np.linspace(0, 15, w).round().astype(int)
    v[y - 12:y + 12, x - 3:x + w + 3] = 255; v[y - 12:y + 12, x:x + w] = 255 - a[:, xs]
    return w


def draw():
    v = np.full((TOP + 9 * G, 1500), 255, np.uint8); low = TOP + 5 * G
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
    return v


def pdf(v):
    d = zlib.compress(np.repeat(v[:, :, None], 3, 2).tobytes())
    return b"%%PDF-1.5\n1 0 obj\n<< /Length %d /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode >>\nstream\n" % (len(d), v.shape[1], v.shape[0]) + d + b"\nendstream\nendobj\n"


def run(t, *more): return subprocess.run([sys.executable, HERE + "/read.py", t + "/a.pdf", t + "/out", *more], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as t:
    open(t + "/a.pdf", "wb").write(pdf(draw())); open(t + "/truth", "w").write(" | ".join(WANT))
    r = run(t, "--truth", t + "/truth", "--title", "Made up"); say = r.stdout + r.stderr
    if r.returncode or "numbers right 13 of 13, invented 0; lengths and ties right 11 of 11" not in say or "unsure" in say: sys.exit("FAIL: the made-up tab was read wrong\n" + say)
    if "<work-title>Made up<" not in open(t + "/out/song.musicxml").read(): sys.exit("FAIL: the title is missing")
    open(t + "/a.pdf", "wb").write(b"%PDF-1.5\nnothing here"); r = run(t)
    if not r.returncode or "no tab pictures" not in r.stderr: sys.exit("FAIL: a PDF without tab should be refused\n" + r.stdout + r.stderr)
print("PASS")
