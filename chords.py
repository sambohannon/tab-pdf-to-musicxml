"""Reads a chord sheet (chord names over the words, as Ultimate Guitar prints it) and turns it into bars of strummed chords."""
import re
import numpy as np
import find, letters, pages
CHORD = re.compile(r"[A-G][#b]?(?:maj|min|dim|aug|sus|add|m|M|\+|-|[2-9]|1[13]|[#b]|\(|\)|/[A-G][#b]?)*\*?")
KINDS = {"": "major", "m": "minor", "min": "minor", "7": "dominant", "maj7": "major-seventh", "M7": "major-seventh", "m7": "minor-seventh", "min7": "minor-seventh", "aug": "augmented", "+": "augmented", "dim": "diminished",
         "dim7": "diminished-seventh", "6": "major-sixth", "m6": "minor-sixth", "9": "dominant-ninth", "maj9": "major-ninth", "m9": "minor-ninth", "11": "dominant-11th", "13": "dominant-13th", "sus2": "suspended-second", "sus4": "suspended-fourth", "sus": "suspended-fourth", "5": "power"}


def diagrams(v, names):
    """{name: ([fret of string 6 to 1, None if not played], first fret, unsure)} from the little grids under the names."""
    k = v.shape[1] / 1588; ink = v < pages.DARK; out = {}; low = max(b[3] for _, b in names)
    area = v[low:low + int(190 * k)]; grids = [b for b in find.parts(area < pages.DARK) if b[3] - b[1] > 60 * k and 50 * k < b[2] - b[0] < 110 * k]
    small = find.parts(area < pages.DARK)
    for x0, y0, x1, y1 in grids:
        name = min(names, key=lambda n: abs((n[1][0] + n[1][2]) / 2 - (x0 + x1) / 2))[0]; y0 += low; y1 += low
        cols = [(a + b - 1) / 2 + x0 for a, b in find.runs((v[y1 - int(14 * k):y1 - int(4 * k), x0:x1] < pages.DARK).mean(0) > .8)]
        if len(cols) != 6: continue
        wide = (cols[5] - cols[0]) / 5; high = (y1 - y0) / 5; frets = [0] * 6; unsure = False
        dark = lambda x, y: ink[int(y) - 1:int(y) + 2, int(x) - 1:int(x) + 2].mean() > .6
        for f in range(1, 6):
            y = y0 + (f - .45) * high
            for s, x in enumerate(cols):
                if dark(x - 3.5 * k, y) and dark(x + 3.5 * k, y): frets[s] = f
        for a, b, c, d in small:      # x or o over the grid, or a number beside it
            b += low; d += low; m = (a + c) / 2
            if b > y0 - 25 * k and d < y0 and min(abs(m - x) for x in cols) < wide / 2:
                if ink[int((b + d) / 2), int(m)]: frets[int(np.argmin([abs(m - x) for x in cols]))] = None
            elif y0 < b < y1 - high and d < y1 and (x0 - 40 * k < c < x0 - 2 or x1 + 2 < a < x1 + 40 * k): unsure = True
        out[name] = (frets, unsure)
    return out


def strums(v, top, bottom, K):
    """[(string of D, U or None per place), places in a beat, beats] of the first strumming pattern."""
    k = v.shape[1] / 1588; R = [r for r in letters.rows(v[top:bottom], pages.DARK, 60 * k, 3) if r]
    for arrows, count in zip(R, R[1:]):
        tall = [b for b in arrows if b[3] - b[1] > 28 * k and b[2] - b[0] > 6 * k]
        text = [letters.letter(letters.feature(v[top:bottom], b, letters.base(count), pages.size(v, count, "count")), K, "count")[0] for b in count]
        if not tall or "1" not in text or not text[0] == "1": continue
        beats = sum(t.isdigit() for t in text)
        if len(text) % beats: continue
        out = []
        for b in count:
            m = (b[0] + b[2]) / 2; a = [t for t in tall if abs((t[0] + t[2]) / 2 - m) < 9 * k]
            if not a: out.append(None); continue
            x0, y0, x1, y1 = a[0]; ink = v[top + y0:top + y1, x0:x1] < pages.DARK; h = len(ink) // 3; out.append("D" if ink[-h:].sum() > ink[:h].sum() else "U")
        return out, len(text) // beats, beats


def sheet(P, K):
    """{"title", "artist", "tuning", "tempo", "strums", "shapes", "songs": [(section, [[chord, [words on it], [words before the next chord]]])], "unsure"}"""
    out = {"title": None, "artist": None, "tuning": None, "tempo": None, "strums": None, "shapes": {}, "parts": [], "unsure": []}; todo = []; listed = {}; ask = out["unsure"]
    for page, v in enumerate(P, 1):
        k = v.shape[1] / 1588; rows = pages.sheet_rows(v); pitch = 15.6 * k; left = 150 * k; body = page > 1
        def sans(r, font="sans"):
            z = pages.size(v, r, font); W = letters.words(v, r, K, font, z, .27 * z); return " ".join(w[0] for w in W), max(w[3] for w in W)
        def mono(r):
            W = []; line = letters.base(r)
            for b in r:
                l, d = letters.letter(letters.feature(v, b, line, 19 * k), K, "mono"); a = int((b[0] - left + 1) / pitch); z = int((b[2] - left - 1) / pitch)
                if W and a - W[-1][4] < 2: w = W[-1]; W[-1] = [w[0] + l, w[1], b[2], max(d, w[3]), z]
                else: W.append([l, b[0], b[2], d, z])
            return W
        i = 0
        while i < len(rows):
            r = rows[i]; y = min(b[1] for b in r); i += 1
            if y > 2130 * k: continue      # page number
            W = mono(r); T = " ".join(w[0] for w in W)
            if not body:
                t, d = sans(r)
                if out["title"] is None:
                    m = re.fullmatch(r"(.*?) (?:Chords|Ukulele|Tab)(?: .*?)? by (.*)", t); out["title"], out["artist"] = (m[1], m[2]) if m else (t, None)
                    if d > .13: ask.append(f"the title: {t}")
                    continue
                if t.startswith("Tuning"): out["tuning"] = pages.tuning(t.split(":")[-1]); continue
                if t == "CHORDS" and i < len(rows):
                    names = [(w[0], [w[1], 0, w[2], max(b[3] for b in rows[i])]) for w in mono(rows[i])]; out["shapes"] = diagrams(v, names)
                    ask += [f"no shape found for {n}" for n, _ in names if n not in out["shapes"]]; low = names[0][1][3] + 190 * k
                    while i < len(rows) and min(b[1] for b in rows[i]) < low and not sans(rows[i])[0].startswith("STRUM"): i += 1
                    continue
                if t.startswith("STRUMMING"):
                    m = None
                    for q in rows[i:i + 2]:
                        m = m or re.search(r"(\d{2,3}) ?bpm", sans(q)[0])
                    if m: out["tempo"] = int(m[1])
                    out["strums"] = strums(v, y, min(int(y + 260 * k), len(v)), K); low = y + 215 * k
                    while i < len(rows) and min(b[1] for b in rows[i]) < low: i += 1
                    body = True; continue
                if t.startswith(("Difficulty", "Capo", "Key", "Author")):
                    if t.startswith("Capo") and "no capo" not in t: ask.append(f"not used in the music: {t}")
                    continue
                if W[0][0].startswith("["): body = True
            todo.append((page, y, W, T)); m = re.fullmatch(r"(.+?) ([0-9xX]{6})(?: or .*)?", T)
            if m and not out["parts"]: listed.setdefault(m[1], [None if c in "xX" else int(c) for c in m[2]])
    known = set(out["shapes"]) | set(listed); start = next((i for i, t in enumerate(todo) if t[3].startswith("[")), 0); parts = out["parts"]; last = None; waiting = None
    def chords(W):
        got = []; i = 0
        while i < len(W):
            two = W[i][0] + " " + W[i + 1][0] if i + 1 < len(W) else None
            if two in known: got.append((two, W[i][1], W[i + 1][2])); i += 2
            elif CHORD.fullmatch(W[i][0]) or W[i][0] in known: got.append((W[i][0], W[i][1], W[i][2])); i += 1
            else: return None
        return got
    def add(C, W):
        nonlocal last
        for w in W:
            if w[3] > .13: ask.append(f"the word {w[0]}")
        mine = [[] for _ in C]
        for w in W:
            on = [i for i, c in enumerate(C) if c[1] < w[2]]      # the last chord that starts before the word ends
            if on: mine[on[-1]].append(w[0])
            elif last: last[2].append(w[0])
            else: last = [None, [], [w[0]]]; parts[-1][1].append(last)
        for c, words in zip(C, mine): last = [c[0], words, []]; parts[-1][1].append(last)
    for page, y, W, T in todo[start:]:
        if re.fullmatch(r"\[.+\]", T):
            if waiting: add(waiting, [])
            waiting = None; parts.append((T[1:-1], [])); continue
        if not parts: parts.append((None, []))
        C = chords(W)
        if C:
            if waiting: add(waiting, [])
            waiting = C; ask += [f"the chord {w[0]}" for w in W if w[3] > .13]
        else: add(waiting or [], W); waiting = None
    if waiting: add(waiting, [])
    for name, frets in listed.items():
        if name not in out["shapes"]: out["shapes"][name] = (frets, False)
    for n in dict.fromkeys(e[0] for _, E in parts for e in E if e[0]):
        if n not in out["shapes"]: ask.append(f"no shape for {n}: the chord is named, but no notes are written")
        elif out["shapes"][n][1]: ask.append(f"the shape of {n}: something is printed beside it, perhaps a higher fret")
    return out


def bars(s, per_bar=1):
    """Bars of [(sixteenths, chord or None, first strum of it, D or U, [words])]; every chord lasts one bar or an even part of it."""
    pattern, places, beats = s["strums"] or (["D"] * 4, 1, 4); one = 4 // places; size = beats * 4
    if len(pattern) % per_bar: raise SystemExit(f"{len(pattern)} strums can't be shared by {per_bar} chords")
    n = len(pattern) // per_bar; out = []
    for name, E in s["parts"]:
        bar = {"size": size, "section": name, "strums": []}; out.append(bar)
        for j, (chord, on, late) in enumerate(E):
            if len(bar["strums"]) == len(pattern): bar = {"size": size, "section": None, "strums": []}; out.append(bar)
            have = n if j < len(E) - 1 else len(pattern) - len(bar["strums"]); at = [[] for _ in range(have)]; k = min(len(late), have // 2)
            for i, w in enumerate(on): at[i * (have - k) // len(on)].append(w)
            for i, w in enumerate(late): at[have - k + i * k // len(late) if k else have - 1].append(w)
            for i in range(have): bar["strums"].append((one, chord, i == 0, pattern[len(bar["strums"]) % len(pattern)], at[i]))
        if not bar["strums"]: out.pop()
    return out


def harmony(name, shape):
    m = re.fullmatch(r"([A-G])([#b]?)(.*?)(?:/([A-G])([#b]?))?", name)
    if not m: return ""
    alter = lambda a, t: f"<{t}-alter>{1 if a == '#' else -1}</{t}-alter>" if a else ""; kind = KINDS.get(m[3].strip("*"), "other")
    if m[3].endswith("dim") and kind == "other": kind = "diminished"
    x = f'<harmony><root><root-step>{m[1]}</root-step>{alter(m[2], "root")}</root><kind text="{m[3]}">{kind}</kind>' + (f'<bass><bass-step>{m[4]}</bass-step>{alter(m[5], "bass")}</bass>' if m[4] else "")
    if shape:
        used = [f for f in shape if f]; first = min(used) if used and max(used) > 5 else 1
        x += f'<frame><frame-strings>6</frame-strings><frame-frets>5</frame-frets>{f"<first-fret>{first}</first-fret>" if first > 1 else ""}' + "".join(f"<frame-note><string>{6 - i}</string><fret>{f}</fret></frame-note>" for i, f in enumerate(shape) if f is not None) + "</frame>"
    return x + "</harmony>"
