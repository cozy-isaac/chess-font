# Chess.ttf

A font with a chess program inside. Type moves in chess notation (`e4`, `Nf3`, `O-O`, `e8=N`) or as two squares (`e2e4`), and the font draws the board and answers. It's a variable font, and its one axis is how well it plays.

**[Play it in your browser](https://cozy-isaac.github.io/chess-font/)**

[![A chessboard drawn by the font, with the words: checkmate - the font wins](docs/preview.png)](https://cozy-isaac.github.io/chess-font/)

## How it works
HarfBuzz, a library that many apps and browsers use to lay out text, has an experimental [wasm shaper](https://github.com/harfbuzz/harfbuzz/blob/main/docs/wasm-shaper.md): a font can carry a WebAssembly program in a `Wasm` table, and HarfBuzz runs it to turn text into glyphs. The program in this font is a 33 KB chess engine. It reads the text, plays the game, and returns the glyphs of a chessboard.

No browser turns that feature on, so the page loads its own build of HarfBuzz. HarfBuzz's code is unmodified. Its usual WebAssembly runtime is replaced by a small bridge to the browser's own (`docs/harfbuzz.js`), which is much faster. The JavaScript knows no chess.

Apps without the wasm shaper use a second, much weaker engine in the same file, made of ordinary OpenType rules (GSUB). It plays for 33 moves.

## Strength
The axis is called `STRG` and runs from 1 to 10, with 5 as the default. These are fast test games against Stockfish 16, limited to a rating and to 0.05 seconds a move. Ratings at that speed are only a rough guide.

| `STRG` | Positions checked for each move | Opponent's rating | Score | Games |
|---|---|---|---|---|
| 1 | looks 1 move ahead, and often misjudges | 1320 | 0% | 18 |
| 4 | looks 2 half-moves ahead | 1320 | 45% | 31 |
| 5 | looks 3 half-moves ahead | 1500 | 50% | 19 |
| 6 | 3,000 | 1600 | 68% | 22 |
| 8 | 50,000 | 2000 | 88% | 21 |
| 10 | 800,000 | 2500 | 88% | 21 |
| 10 | 800,000 | 2850 | 38% | 21 |

At 10, a move takes about half a second in a browser on a desktop computer.

## Use it somewhere else
Any program that uses HarfBuzz built with `-Dwasm=enabled` can run it. HarfBuzz's standard limits stop a program that runs too long: with a game typed one move at a time, strengths up to 7 fit in my tests, and 8 to 10 don't. Opening a long game all at once takes more, because every move has to be worked out again. In other apps, turn on the feature `ss01`, or start the text with the word `chess`, to play the simple version. It only understands moves typed as two squares, and its pawns always become queens.

You are white and go first. The two ways of typing moves can be mixed. If a move could mean two pieces, the font asks which: "Nbd2 or Nfd2?"

## Build it
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
make PY=$PWD/.venv/bin/python           # the font, from the compiled engine in wasm/chess.wasm
make test PY=$PWD/.venv/bin/python      # whole games of both engines against python-chess (needs Node)
make serve                              # the page, on port 8000
```

After changing the engine, run `make engine` (needs Clang and LLD). To rebuild the page's HarfBuzz, run `make harfbuzz HARFBUZZ=<its source>` (also needs a WASI sysroot). The current one was built from version 15.2.0, commit `c63b769`.

<!--more-->
## More fonts like this
- [ConnectFour.ttf](https://cozy-isaac.github.io/connect-four-font/): plays Connect Four
- [Garden.ttf](https://cozy-isaac.github.io/garden-font/): turns writing into a garden
- [Othello.ttf](https://cozy-isaac.github.io/othello-font/): plays Othello
- [Minesweeper.ttf](https://cozy-isaac.github.io/minesweeper-font/): turns words into minefields
- [Life.ttf](https://cozy-isaac.github.io/life-font/): brings your words to life
- [Broadside.ttf](https://cozy-isaac.github.io/broadside-font/): sinks battleships
<!--/more-->

## License and credits
The code is under the [MIT License](LICENSE). The parts it builds on keep their own licenses:
- HarfBuzz: see `third_party/harfbuzz/COPYING`.
- The chess pieces are by Colin M.L. Burnett, the same ones Wikipedia uses, under the BSD license: see `third_party/cburnett/LICENSE.txt`.
- The letters come from DejaVu Sans Mono: see `third_party/dejavu/LICENSE.txt`.
- The page's text is set in Rubik, under the SIL Open Font License: see `docs/Rubik-OFL.txt`.
- The engine's piece and square values are PeSTO's, by Ronald Friederich.

Inspired by [Shellvetica](https://eieio.games/shellvetica/) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).
