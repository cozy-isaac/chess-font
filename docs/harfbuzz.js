// Runs HarfBuzz, with its experimental wasm shaper turned on, in a background thread.
// HarfBuzz finds a program in the font's "Wasm" table and asks a WebAssembly runtime to run it. The runtime here is the browser's own.
// The font's program can't reach the page: all it can call is HarfBuzz's list of shaping functions.
"use strict";
function start(hbBytes, fontBytes) {
  let hb; const things = [null], put = x => things.push(x) - 1;
  const mem = () => new Uint8Array(hb.memory.buffer), view = () => new DataView(hb.memory.buffer);
  const string = p => { const m = mem(); let e = p; while (m[e]) e++; return new TextDecoder().decode(m.slice(p, e)); };
  const keep = s => { const b = new TextEncoder().encode(s + "\0"), p = hb.malloc(b.length); mem().set(b, p); return p; };
  const natives = {};
  // HarfBuzz expects to see the program's memory inside its own. Browsers keep them apart, so each piece that HarfBuzz asks
  // about is copied across, and copied back when its function returns.
  const borrow = (i, at, size) => {
    if (at + size > i.memory.buffer.byteLength) return 0;
    if (i.depth && !i.borrowed.some(b => b[0] <= at && b[0] + b[1] >= at + size)) { mem().set(new Uint8Array(i.memory.buffer, at, size), i.shadow + at); i.borrowed.push([at, size]); }
    return 1;
  };
  const alloc = (i, size) => {
    size = (size + 15) & ~15;
    const n = i.free.findIndex(f => f[1] >= size); if (n < 0) return 0;
    const f = i.free[n], at = f[0]; f[0] += size; f[1] -= size; if (!f[1]) i.free.splice(n, 1);
    i.blocks.set(at, size); return at;
  };
  const runtime = {
    wasm_runtime_full_init(args) {
      const v = view(), list = v.getUint32(args + 20, true), n = v.getUint32(args + 24, true);
      for (let k = 0; k < n; k++) natives[string(v.getUint32(list + k * 16, true))] = hb.__indirect_function_table.get(v.getUint32(list + k * 16 + 4, true));
      return 1;
    },
    wasm_runtime_set_log_level() {},
    wasm_runtime_load(data, size) { try { return put({ module: new WebAssembly.Module(mem().slice(data, data + size)) }); } catch (e) { return 0; } },
    wasm_runtime_unload(m) { things[m] = null; },
    wasm_runtime_get_export_count: m => WebAssembly.Module.exports(things[m].module).length,
    wasm_runtime_get_export_type(m, k, out) {
      const e = WebAssembly.Module.exports(things[m].module)[k], names = things[m].names ??= {};
      view().setUint32(out, names[e.name] ??= keep(e.name), true); view().setUint32(out + 4, ["function", "table", "memory", "global"].indexOf(e.kind), true); view().setUint32(out + 8, 0, true);
    },
    wasm_memory_type_get_max_page_count: () => 65536,
    wasm_runtime_instantiate_ex(m, args) {
      const heap = view().getUint32(args + 4, true), i = { depth: 0, borrowed: [], blocks: new Map(), error: 0 }, me = put(i), env = {};
      i.env = put({ inst: me });
      for (const w of WebAssembly.Module.imports(things[m].module)) env[w.name] = (...a) => {
        if (!natives[w.name]) throw Error("no " + w.name);
        i.depth++; i.borrowed = [];
        const r = natives[w.name](i.env, ...a);
        const app = new Uint8Array(i.memory.buffer);
        for (const [at, size] of i.borrowed) app.set(new Uint8Array(hb.memory.buffer, i.shadow + at, size), at);
        i.depth--;
        if (i.error) throw Error("stopped by HarfBuzz");
        return r;
      };
      i.exports = new WebAssembly.Instance(things[m].module, { env }).exports; i.memory = i.exports.memory;
      const base = i.memory.buffer.byteLength; i.memory.grow(Math.ceil(heap / 65536)); i.free = [[base, i.memory.buffer.byteLength - base]];
      i.shadow = hb.malloc(i.memory.buffer.byteLength); return me;
    },
    wasm_runtime_deinstantiate(i) { hb.release(things[i].shadow); things[i] = null; },
    wasm_runtime_create_exec_env: i => things[i].env,
    wasm_runtime_destroy_exec_env() {},
    wasm_runtime_get_module_inst: e => things[e].inst,
    wasm_runtime_set_custom_data(i, p) { things[i].data = p; },
    wasm_runtime_get_custom_data: i => things[i].data | 0,
    wasm_runtime_lookup_function(i, name) { const f = things[i].exports[string(name)]; if (!f) return 0; return f.handle ??= put(f); },
    wasm_runtime_call_wasm_a(e, f, nr, results, na, args) {
      const v = view(), a = []; for (let k = 0; k < na; k++) a.push(v.getInt32(args + k * 16 + 8, true));
      const i = things[things[e].inst]; i.error = 0;
      try { const r = things[f](...a); if (nr) view().setInt32(results + 8, r, true); return 1; } catch (x) { console.error("the font's program stopped:", x); i.error ||= keep(String(x)); return 0; }
    },
    wasm_runtime_get_exception: i => things[i].error,
    wasm_runtime_set_exception(i, s) { things[i].error = s; },
    wasm_runtime_module_malloc: (i, size) => alloc(things[i], size),
    wasm_runtime_module_dup_data(i, from, size) { const at = alloc(things[i], size); if (at) new Uint8Array(things[i].memory.buffer).set(mem().subarray(from, from + size), at); return at; },
    wasm_runtime_module_free(i, at) {
      i = things[i]; const size = i.blocks.get(at); if (!size) return;
      i.blocks.delete(at); i.borrowed = i.borrowed.filter(b => b[0] < at || b[0] >= at + size);
      i.free.push([at, size]); i.free.sort((a, b) => a[0] - b[0]);
      for (let k = i.free.length - 1; k; k--) if (i.free[k - 1][0] + i.free[k - 1][1] === i.free[k][0]) { i.free[k - 1][1] += i.free[k][1]; i.free.splice(k, 1); }
    },
    wasm_runtime_validate_app_addr: (i, at, size) => borrow(things[i], at >>> 0, size >>> 0),
    wasm_runtime_validate_app_str_addr(i, at) { const m = new Uint8Array(things[i].memory.buffer); let e = at; while (e < m.length && m[e]) e++; return e < m.length ? borrow(things[i], at, e - at + 1) : 0; },
    wasm_runtime_addr_app_to_native: (i, at) => things[i].shadow + at,
  };
  const wasi = new Proxy({}, { get: () => () => 0 });
  hb = new WebAssembly.Instance(new WebAssembly.Module(hbBytes), { runtime, wasi_snapshot_preview1: wasi }).exports;
  hb._initialize?.();
  const data = hb.malloc(fontBytes.byteLength); mem().set(new Uint8Array(fontBytes), data); hb.open_font(data, fontBytes.byteLength);
  const ints = n => new Int32Array(hb.memory.buffer, hb.results(), n).slice();
  const letters = new Map(); for (let c = 33; c < 127; c++) letters.set(hb.glyph_for(0xE000 + c), String.fromCharCode(c));
  const small = new Map(); for (let c = 33; c < 127; c++) small.set(hb.glyph_for(0xE080 + c), String.fromCharCode(c));
  const sent = new Set(), room = hb.malloc(65536);
  return {
    glyphFor: hb.glyph_for,
    palette: () => [...ints(hb.palette())].map(c => "#" + (c >>> 0).toString(16).padStart(8, "0")),
    // glyphs: glyph, x, y for each. fresh: drawings not sent before. words: the message above the board. last: the last move in the list
    shape(text, strength, wait) {
      hb.set_strength(strength);
      const t = new TextEncoder().encode(text.slice(0, 20000)); mem().set(t, room);
      const n = hb.shape_text(room, t.length, wait ? 1 : 0); if (n < 0) return null;
      const glyphs = ints(n * 3), fresh = []; let words = "", list = "", last = 0, done = false, wasX = 0, wasY = 0;
      for (let k = 0; k < n; k++) {
        const g = glyphs[k * 3], c = letters.get(g);
        if (c && glyphs[k * 3 + 1] < last) done = true;                      // back at the left: the letters being typed, which come after the message
        if (c && !done) { if (words && glyphs[k * 3 + 1] - last > 400) words += " "; words += c; last = glyphs[k * 3 + 1]; }
        const l = small.get(g); if (l) { const x = glyphs[k * 3 + 1], y = glyphs[k * 3 + 2]; if (y !== wasY || x - wasX > 250) list += " "; list += l; wasX = x; wasY = y; }
        if (sent.has(g)) continue;
        sent.add(g); const o = ints(hb.layers(g) * 2);
        fresh.push([g, Array.from({ length: o.length / 2 }, (_, j) => [string(hb.outline(o[j * 2])), o[j * 2 + 1]])]);
      }
      return { glyphs, fresh, words, last: list.split(" ").pop() };
    },
  };
}
if (typeof WorkerGlobalScope !== "undefined") {
  let ready;
  onmessage = async ({ data: { id, text, strength, wait, hb, font } }) => {
    try {
      if (hb) { ready = Promise.all([hb, font].map(async u => { const r = await fetch(u); if (!r.ok) throw Error(u + " " + r.status); return r.arrayBuffer(); })).then(f => start(...f)); postMessage({ palette: (await ready).palette() }); return; }
      const r = (await ready).shape(text, strength, wait); if (!r) throw Error("the font's program didn't run");
      postMessage({ id, wait, ...r });
    } catch (e) { postMessage({ error: String(e) }); }
  };
} else module.exports = start;
