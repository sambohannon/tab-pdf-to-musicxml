#!/usr/bin/python3
"""Teach or test the letters: teach.py FILE.pdf WORDS.txt [--test]. Only for PDFs you trust: this one runs without the sandbox.
Put letters that touch in {}: {fi}nd. WORDS.txt, one row a line, as you read it on the page. Tab: LINE lyric|title|bold WORDS. Chord sheet: PAGE TOP mono|sans|count|foot WORDS (TOP: the row's top, in dots).
Adds what it does not know yet to letters.json. With --test nothing is added: it reads the rows and counts the letters it gets wrong."""
import base64, json, os, re, sys
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import letters, pages, read


def row(P, p):
    """Boxes, line, size, font and picture of the row a line of WORDS.txt means."""
    v = P[int(p[0]) - 1]
    if p[1].isdigit():
        r = min(pages.sheet_rows(v), key=lambda r: abs(min(b[1] for b in r) - int(p[1]))); return v, r, letters.base(r), pages.size(v, r, p[2]), p[2], p[3]
    r, line, g = pages.tab_row(v, p[1]); return v, r, line, g, {"title": "bold"}.get(p[1], p[1]), p[2]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    P = pages.pictures(open(sys.argv[1], "rb").read()); test = "--test" in sys.argv; K = letters.known(); path = HERE + "/letters.json"
    store = json.load(open(path)) if os.path.exists(path) else {}; all_ = wrong = added = 0
    for t in open(sys.argv[2]).read().splitlines():
        p = t.split(" ", 3 if t.split()[1].isdigit() else 2); v, r, line, size, font, want = row(P, p); want = [w.strip("{}") for w in re.findall(r"\{.+?\}|.", want.replace(" ", ""))]; where = " ".join(p[:2])
        if len(r) != len(want): print(f"{where}: {len(r)} pieces for {len(want)} letters, left out"); wrong += test * len(want); all_ += len(want); continue
        for b, l in zip(r, want):
            f = letters.feature(v, b, line, size); got, d = letters.letter(f, K, font) if K else ("?", 9); all_ += 1
            if got != l: wrong += 1; print(f"{where}: {l} read as {got} ({d:.2f})") if test else None
            if not test and (got != l or d > .06):
                store.setdefault(font, []).append([l, *(round(float(x), 3) for x in f[-3:]), base64.b64encode((f[:-3] * 255).round().astype(np.uint8).tobytes()).decode()]); added += 1
                json.dump(store, open(path, "w"), ensure_ascii=False, separators=(",\n", ": ")); K = letters.known()
    print(f"{all_ - wrong} of {all_} letters right" if test else f"{added} shapes added")


if __name__ == "__main__": main()
