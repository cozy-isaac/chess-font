// Shapes text with the page's own HarfBuzz, outside a browser. Reads lines of JSON, [strength, text], and prints what the font drew.
const fs = require("fs"), docs = __dirname + "/../docs/", start = require(docs + "harfbuzz.js");
const read = f => { const b = fs.readFileSync(docs + f); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
let hb, squares;
const open = () => { hb = start(read("harfbuzz.wasm"), read("Chess.ttf")); squares = new Map(); for (let k = 0; k < 64 * 52; k++) { const g = hb.glyphFor(0xE200 + k); if (g) squares.set(g, k); } };
open();
require("readline").createInterface({ input: process.stdin }).on("line", line => {
  const [strength, text] = JSON.parse(line); if (text === null) { open(); console.log("{}"); return; }
  const r = hb.shape(text, strength), board = Array(64).fill("."); if (!r) { console.log('{"words":"FAILED"}'); return; }
  for (let i = 0; i < r.glyphs.length; i += 3) { const k = squares.get(r.glyphs[i]); if (k !== undefined) board[k / 52 | 0] = ".PNBRQKpnbrqk"[(k % 52) >> 2]; }
  console.log(JSON.stringify({ words: r.words, last: r.last, board: board.join("") }));
});
