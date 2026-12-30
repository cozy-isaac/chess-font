// Sends what's in the text box to HarfBuzz and draws the glyphs that come back. Nothing here knows any chess: that's all in the font.
"use strict";
(() => {
  const box = document.getElementById("game"), slider = document.getElementById("strength"), form = box.form, live = document.getElementById("live");
  if (!window.Worker || !window.WebAssembly || !window.Path2D) return;
  const canvas = document.createElement("canvas"); canvas.setAttribute("aria-hidden", "true"); box.after(canvas);
  const worker = new Worker(box.dataset.worker), drawings = new Map();
  let palette, shown, busy = false, done = "", id = 0;
  const wanted = () => slider.value + "|" + box.value;

  function draw() {
    if (!shown) return;
    const style = getComputedStyle(box), em = parseFloat(style.fontSize), dpr = devicePixelRatio || 1, w = box.clientWidth, h = box.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); canvas.style.width = w + "px"; canvas.style.height = h + "px";
    const ink = getComputedStyle(form).color, c = canvas.getContext("2d"), k = em * dpr / 1000, top = parseFloat(style.paddingTop) * dpr + 800 * k;     // the font's baseline is .8 em down
    for (let i = 0; i < shown.length; i += 3) {
      c.setTransform(k, 0, 0, -k, shown[i + 1] * k, top - shown[i + 2] * k);
      for (const [path, color] of drawings.get(shown[i])) { c.fillStyle = color < 0 ? ink : palette[color]; c.fill(path); }
    }
  }
  function ask(wait) { busy = true; done = wanted(); worker.postMessage({ id: ++id, text: box.value, strength: +slider.value, wait }); }
  function update() { if (palette && !busy && wanted() !== done) ask(true); }
  function fail(why) { console.error(why); worker.terminate(); canvas.remove(); form.classList.remove("wasm"); form.classList.add("plain"); }

  worker.onerror = e => fail(e.message);
  worker.onmessage = ({ data }) => {
    if (data.error) return fail(data.error);
    if (data.palette) { palette = data.palette; return ask(true); }
    busy = false;
    for (const [glyph, layers] of data.fresh) drawings.set(glyph, layers.map(([d, color]) => [new Path2D(d), color]));
    if (wanted() !== done) return update();                                // the text changed meanwhile
    shown = data.glyphs; form.classList.add("wasm"); draw();
    if (data.words === "thinking..." && data.wait) return ask(false);       // the board shows your move while the font works on its own
    live.textContent = (data.last ? "Last move " + data.last + ". " : "") + data.words;
  };
  box.addEventListener("input", update);
  form.addEventListener("reset", () => setTimeout(update));
  slider.addEventListener("input", () => { box.value = ""; label(); update(); });
  const label = () => { document.getElementById("axis").textContent = '"STRG" ' + slider.value; };
  new ResizeObserver(draw).observe(box);
  matchMedia("(prefers-color-scheme:dark)").addEventListener("change", draw);
  for (const e of ["focus", "blur"]) box.addEventListener(e, () => requestAnimationFrame(draw));
  form.classList.add("loading"); label();
  worker.postMessage({ hb: box.dataset.harfbuzz, font: box.dataset.font });
})();
