# Chess in a font

A font with a strong chess engine in its `Wasm` table, a `STRG` axis that sets how well it plays, and a weak engine made of GSUB rules for apps that can't run the first. The demo page is in `docs/`. See README.md for the commands. This folder is its own git repo and must work without anything outside it.

## Layout
- `wasm/engine.h`: the strong engine, in C with no libraries. `wasm/notation.h`: reads and writes moves. `wasm/shape.c`: the font's program, which reads the text, asks the engine and lays out the glyphs. `wasm/chess.wasm`: all of it compiled, kept on purpose. `wasm/uci.c`: the engine as an ordinary program, for perft and matches.
- `wasm/host/`: what HarfBuzz needs to compile for the page: a stand-in for wasm-micro-runtime's header, and the few functions the page calls.
- `docs/harfbuzz.js`: that runtime, on top of the browser's WebAssembly, in a worker. `docs/chess.js`: sends the text and draws the glyphs. Neither knows any chess; keep it that way, because the page says so.
- `font/engine.py`: the weak engine, as GSUB rules. `font/build.py`: outlines, colors, the axis, and saving the font. `font/pieces.py`: turns the SVG pieces in `third_party/cburnett/` into outlines, two layers for each piece.
- `wasm/check.py` and `font/check.py`: whole games compared with python-chess.
- `docs/`: static site for GitHub Pages. The fonts and `harfbuzz.wasm` there are build outputs that are kept on purpose. HarfBuzz can't read WOFF2, so the page loads `Chess.ttf` for it and `Chess.woff2` for the plain text box. `preview.png` (1200×630) is the link preview and README picture: the game `f2f3g2g4` at strength 10. Its address in the page's `og:image` tag must be a full URL.

## Rules for changes
- "How this works" on the page gives exact figures (steps, rules, symbols, file size). Check them again after changing the rules.
- This is the one project whose page uses JavaScript, because no browser runs a font's wasm program. If the strong version can't start, the page must still work with the GSUB one and say so.
- After changing the engine or `shape.c`, run `make engine` and then `make test`. Games must match python-chess exactly.
- The engine must always answer the same position and history the same way. It counts positions, never time, and forgets everything between moves. If it didn't, replaying a game would change it.
- Don't change `STRG` in the middle of a game: the other strength would replay it with different answers. The slider starts a new game.
- `shape.c` finds drawings by private-area code points that `build.py` assigns, and repeats some of its measurements. Change both together.
- The GSUB engine is almost at HarfBuzz's subtable limit (see below). Adding rules means fewer moves per game.
- `make` runs `tools/stamp.py`, which puts a fingerprint in the address of each file the page loads. Copy the fonts into `docs/` with `make`, not by hand.
- The text box starts empty and ignores clicks so that the cursor stays at the end. The optional feature `ss01` lets moves alone start a game in the GSUB engine.
- `glyphs.pkl` maps glyph ids to names for the GSUB checker. It is rewritten by each build, so check only the font you just built.
- Before finishing a change, type into the real page in Chrome and Firefox, served over http: workers don't load from a file address.

## How the strong engine works
- HarfBuzz calls `shape()` with the text. It replays the game, and looks up earlier replies in a table that lives as long as HarfBuzz keeps the program's instance, which is from one call to the next. Without the table, every key would cost a whole game of thinking.
- Two styles of typing, chess notation and two squares, can be mixed. A square with your own piece on it is where a move starts; any other square is where one ends. A move is played as soon as it's complete, so no complete move may be the start of another. The one exception is O-O, which becomes O-O-O if you keep typing. `wasm/check.py` tests every keystroke of every move for this.
- A capital B is a bishop. A lower-case b is the b file, unless no pawn can make that move and a bishop can.
- The page shapes each new text twice. With the feature `WAIT` on, the program shows your move and "thinking..." without searching. Then it shapes again to get the reply.
- `font_copy_coords` gives the axis as a number from -16384 to 16384, with 0 at the default of 5.
- The engine: bitboards, alpha-beta with a transposition table, null moves and late move reductions, and PeSTO's piece values. Levels 1 to 5 search a fixed depth and misjudge each move by a random amount that depends only on the game. Levels 6 to 10 have a budget of positions. They always play the best move they find: an earlier version picked its first moves partly at random, which cost about a fifth of a pawn each and added little, since the same game must always replay the same way.
- HarfBuzz reads the program's memory directly, but browsers keep the two memories apart. `harfbuzz.js` copies each range HarfBuzz checks with `validate_app_addr`, and copies it back when HarfBuzz's function returns.
- The page's HarfBuzz is built with `HB_NO_WASM_BUDGET`, which is only safe because it only ever opens this font. An ordinary build with its limits on draws the same boards up to strength 7 if the game is typed one move at a time, and stops the program from 8 up.

## How the GSUB engine works
- Almost everything is GSUB type 8 (reverse chaining single substitution). It is contextual, works in place from right to left, and so can ripple a signal leftward in one pass.
- Working glyphs are all class "mark" in GDEF, so a lookup can use a mark filtering set to see only some of them.
- Fonts cannot loop. The same lookups are listed once per move in the LookupList but stored once, so each extra move costs little space.
- Connect Four gives every square's glyph its own position. Rules can then restrict columns and edges by glyph identity, with no border cells. Chess does not do this and is far more expensive. Use the Connect Four approach for new games.
- A castled king's old square is still marked during scoring, because the king may not castle through check. Other pieces' rays have to cross it (`emptied`). Missing that once made the font misjudge castling in about 1 game in 60.

## HarfBuzz limits (read from the 15.0.0 source; measured with uharfbuzz 0.57.0)
- A table is rejected past 16,384 subtable visits, counting shared lookups every time they are listed. `build.py` prints `visits`. Connect Four uses about 10,300; chess is almost at the limit, which is why it stops at 33 moves.
- Table checking also has a byte budget of 64 times the table's size. Shared lookups can exceed it, so the build appends zero padding, which costs almost nothing in WOFF2. A font over either limit fails silently: the text just shows as plain letters.
- Shaping has a budget of max(65,536, 4,096 per character) operations. A contextual match is charged its span in glyphs, but spans over 255 are free. `rev()` pads lookahead to 256 with match-anything coverage, and PAD glyphs after the board keep something there to match.
- Never add that padding to type 6 lookups. HarfBuzz tests lookahead before backtrack there, so every failed match pays for it.
- Free spans also skip the "unsafe to break" flags. Chrome uses those to reuse old shaping while you type, and shows a stale mix without them. The last lookup in each `build.py` touches every neighboring pair to set them. Keep it last.
- Every keystroke replays the whole game, so time per move adds up.
