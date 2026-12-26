# tab-pdf-to-musicxml

Reads printed guitar tab from a PDF and writes a MusicXML file with the strings, frets and rhythm.

**This is an early version, and not a general PDF to MusicXML converter.** It reads six-line guitar tab with note stems under it. It has been tried on two songs, both Ultimate Guitar tabs printed to PDF from Firefox. Other PDFs may not work.

## What it reads

- fret numbers, chords and muted strings (X)
- whole notes to sixteenths, dotted notes and ties
- time changes, worked out from the note lengths
- hammer-ons, pull-offs, slides and short-note dots

## What it does not read

- pages with chord names over lyrics: not yet. MusicXML can hold them, but such pages rarely show how long each chord lasts
- ordinary five-line sheet music
- lyrics, section names, "let ring" and strum arrows
- the tuning and tempo: you type those in
- rests, triplets, single notes with a flag, and notes shorter than a sixteenth: not tried yet

It lists the bars it is unsure about. It can still be wrong elsewhere, so check the result against the page.

## Use

You need Linux, Python 3, NumPy from your system's packages (not from pip), and [bubblewrap](https://github.com/containers/bubblewrap). It has only been run on Arch Linux: `sudo pacman -S python-numpy bubblewrap`.

    python3 read.py song.pdf output-folder --tuning "E2 A2 D3 G3 B3 E4" --tempo 93 --title "My song"

The result is `output-folder/song.musicxml`. The tuning is written lowest string first, with sharps, not flats. Leave it out for standard tuning.

| Option | What it does |
|---|---|
| `--line 3` | read only the third line |
| `--text` | also print the result as text |
| `--pictures` | save the tab lines as pictures, to compare with |
| `--learn 3=8` | with `--line`: numbers that are unsure and look like an 8 are really a 3; prints lines to add to `shapes.json` |

The PDF is read in a sandbox without internet or access to your home folder.

## Test

    python3 test.py

It draws a made-up tab, reads it back and compares.

## Licence

MIT. Only convert music you are allowed to copy. Not connected with Ultimate Guitar.
