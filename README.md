# tab-pdf-to-musicxml

Reads a guitar tab or a chord sheet from a PDF and writes a MusicXML file.

**This is an early version, and not a general PDF to MusicXML converter.** It has been tried on three songs from Ultimate Guitar, printed to PDF from Firefox: two tabs and one chord sheet. Other PDFs may not work.

## What it reads

From both: title, artist, tuning, tempo, section names and lyrics.

From tabs (six lines with note stems under them):

- fret numbers, chords and muted strings (X)
- whole notes to sixteenths, dotted notes and ties
- time changes, worked out from the note lengths
- hammer-ons, pull-offs, slides, short-note dots, "let ring" and strum arrows

From chord sheets (chord names over lyrics):

- chord names, the shapes in the chord diagrams, and shapes written out like `Am 002210`
- the first strumming pattern, which is then used for the whole song

## What to watch for

- **Chord sheets don't say how long a chord lasts.** Every chord gets one bar, which is a guess. Change it with `--chords-per-bar 2` or `4`. Where the words fall inside a bar is a guess too.
- Letters it has not learned yet, such as a bold D, E or B as a chord name, may be read wrong. It lists what it is unsure about, but it can also be wrong elsewhere, so check the result against the page.
- Lyrics that are cut off in the PDF are left out, and it says on which lines.
- Not read: ordinary five-line sheet music, capo, chord diagrams higher up the neck.
- Not tried yet: rests, triplets, single notes with a flag, and notes shorter than a sixteenth.

## Use

You need Linux, Python 3, NumPy from your system's packages (not from pip), [bubblewrap](https://github.com/containers/bubblewrap), and ffmpeg for chord sheets stored as photos. It has only been run on Arch Linux: `sudo pacman -S python-numpy bubblewrap ffmpeg`.

    python3 read.py song.pdf output-folder

The result is `output-folder/song.musicxml`.

| Option | What it does |
|---|---|
| `--tuning "E2 A2 D3 G3 B3 E4"` | use this tuning instead of the page's: lowest string first, sharps, not flats |
| `--tempo 93`, `--title "My song"` | use these instead of the page's |
| `--chords-per-bar 2` | chord sheets: 1, 2 or 4 chords in a bar |
| `--line 3` | tabs: read only the third line |
| `--text` | also print the notes as text |
| `--pictures` | save the pictures in the PDF, to compare with |
| `--learn 3=8` | with `--line`: numbers that are unsure and look like an 8 are really a 3; prints lines to add to `shapes.json` |

The PDF is read in a sandbox without internet or access to your home folder. To teach it new letters, see `python3 teach.py`; that one runs without the sandbox, so use it only on PDFs you trust.

## Test

    python3 test.py

It draws a made-up tab and a made-up chord sheet, reads them back and compares.

## Licence

MIT. Only convert music you are allowed to copy. Not connected with Ultimate Guitar.
