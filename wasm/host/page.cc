// The few calls the page makes: open the font, shape a line of text, and fetch the drawings of the glyphs that came back.
#include "hb.h"
#include "hb-ot.h"
#include <stdio.h>
#include <string.h>
#define API(n) extern "C" __attribute__((export_name(#n)))
#include <stdlib.h>
API(release) void release(void *p) { free(p); }
static hb_face_t *face; static hb_font_t *font; static hb_buffer_t *buffer;
static int32_t out[4096]; static char path[1 << 16]; static unsigned len;
API(open_font) int open_font(const char *data, unsigned size) {
  hb_blob_t *b = hb_blob_create(data, size, HB_MEMORY_MODE_READONLY, nullptr, nullptr);
  face = hb_face_create(b, 0); font = hb_font_create(face); buffer = hb_buffer_create(); return hb_face_get_glyph_count(face);
}
API(set_strength) void set_strength(float v) { hb_variation_t x = {HB_TAG('S','T','R','G'), v}; hb_font_set_variations(font, &x, 1); }
// Returns how many glyphs, or -1 if the font's own program didn't run. out: glyph, x, y for each
API(shape_text) int shape_text(const char *text, unsigned size, int wait) {
  hb_buffer_clear_contents(buffer); hb_buffer_add_utf8(buffer, text, size, 0, size); hb_buffer_guess_segment_properties(buffer);
  if (!size) { hb_buffer_add(buffer, ' ', 0); hb_buffer_set_content_type(buffer, HB_BUFFER_CONTENT_TYPE_UNICODE); hb_buffer_set_direction(buffer, HB_DIRECTION_LTR); }
  hb_feature_t f = {HB_TAG('W','A','I','T'), 1, HB_FEATURE_GLOBAL_START, HB_FEATURE_GLOBAL_END};
  const char *only[] = {"wasm", nullptr};
  if (!hb_shape_full(font, buffer, &f, wait ? 1 : 0, only)) return -1;
  unsigned n; hb_glyph_info_t *g = hb_buffer_get_glyph_infos(buffer, &n); hb_glyph_position_t *p = hb_buffer_get_glyph_positions(buffer, &n);
  int x = 0; if (n > 1300) n = 1300;
  for (unsigned i = 0; i < n; i++) { out[i * 3] = g[i].codepoint; out[i * 3 + 1] = x + p[i].x_offset; out[i * 3 + 2] = p[i].y_offset; x += p[i].x_advance; }
  return n;
}
API(results) int32_t *results() { return out; }
API(glyph_for) unsigned glyph_for(unsigned u) { hb_codepoint_t g = 0; hb_font_get_nominal_glyph(font, u, &g); return g; }
API(layers) int layers(unsigned glyph) {                          // out: glyph, color (-1 for the text's own) for each
  static hb_ot_color_layer_t l[256]; unsigned n = 256, all = hb_ot_color_glyph_get_layers(face, glyph, 0, &n, l);
  if (!all) { out[0] = glyph; out[1] = -1; return 1; }
  for (unsigned i = 0; i < n; i++) { out[i * 2] = l[i].glyph; out[i * 2 + 1] = l[i].color_index == 0xFFFF ? -1 : (int)l[i].color_index; }
  return n;
}
API(palette) int palette() { static hb_color_t c[64]; unsigned n = 64; hb_ot_color_palette_get_colors(face, 0, 0, &n, c); for (unsigned i = 0; i < n; i++) out[i] = hb_color_get_red(c[i]) << 24 | hb_color_get_green(c[i]) << 16 | hb_color_get_blue(c[i]) << 8 | hb_color_get_alpha(c[i]); return n; }
static void add(const char *op, int n, const float *v) {
  if (len + 80 > sizeof path) return;
  path[len++] = *op;
  for (int i = 0; i < n; i++) { int k = (int)(v[i] * 10 + (v[i] < 0 ? -.5f : .5f)), a = k < 0 ? -k : k; char t[12]; int j = 0; if (k < 0) path[len++] = '-'; do t[j++] = '0' + a % 10; while (a /= 10); if (j < 2) t[j++] = '0'; while (j > 1) path[len++] = t[--j]; path[len++] = '.'; path[len++] = t[0]; path[len++] = ' '; }
}
API(outline) const char *outline(unsigned glyph) {                // the glyph as an SVG path, y pointing up
  static hb_draw_funcs_t *d;
  if (!d) {
    d = hb_draw_funcs_create();
    hb_draw_funcs_set_move_to_func(d, [](hb_draw_funcs_t *, void *, hb_draw_state_t *, float x, float y, void *) { float v[] = {x, y}; add("M", 2, v); }, nullptr, nullptr);
    hb_draw_funcs_set_line_to_func(d, [](hb_draw_funcs_t *, void *, hb_draw_state_t *, float x, float y, void *) { float v[] = {x, y}; add("L", 2, v); }, nullptr, nullptr);
    hb_draw_funcs_set_quadratic_to_func(d, [](hb_draw_funcs_t *, void *, hb_draw_state_t *, float a, float b, float x, float y, void *) { float v[] = {a, b, x, y}; add("Q", 4, v); }, nullptr, nullptr);
    hb_draw_funcs_set_close_path_func(d, [](hb_draw_funcs_t *, void *, hb_draw_state_t *, void *) { add("Z", 0, nullptr); }, nullptr, nullptr);
  }
  len = 0; hb_font_draw_glyph(font, glyph, d, nullptr); path[len] = 0; return path;
}
