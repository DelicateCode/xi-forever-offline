/* Two-screen crystal motif. Integer scanlines are batched into UI quads. */
static void fox_gem(int x, int y, int size, u32 light, u32 dark)
{
	int step = size > 16 ? 2 : 1;

	for (int j = -size; j <= size; j += step) {
		int width = 1 + (size - abs(j)) * 2 / 3;
		int ridge = j > 0 ? -width / 3 : -width / 4;

		ui_fill(x - width, y + j, x + ridge, y + j + step,
			j < 0 ? light : 0x2D8EC9FFu);
		ui_fill(x + ridge, y + j, x + width, y + j + step,
			j < 0 ? dark : 0x264482FFu);
		ui_fill(x + ridge, y + j, x + ridge + 1, y + j + step,
			j < 0 ? UI_WHITE : light);
	}
}

static void fox_star(int x, int y, int r, u32 c)
{
	ui_fill(x - r, y, x + r + 1, y + 1, c);
	ui_fill(x, y - r, x + 1, y + r + 1, c);
}

/* Each end of the prism tapers to a point. The edge of the central
 * facet turns at the shoulder, catching light as the stone rises. */
static void fox_prism(int x, int y, int h)
{
	for (int j = -h; j <= h; j += 2) {
		int d = h - abs(j);
		int w = 1 + (d < 22 ? d * 4 / 5 : 17 + (d - 22) / 6);
		int split = -w / 3 + j * w / (2 * h);
		int edge = w * 2 / 3;
		int k = y + j;

		ui_fill(x - w, k, x + split, k + 2,
			j < -18 ? 0xE8FFFFFFu : j < 12 ? 0x76DAF8FFu : 0x388DBFFFu);
		ui_fill(x + split, k, x + edge, k + 2,
			j < -18 ? 0x86E5FFFFu : j < 12 ? 0x459FE8FFu : 0x3464C0FFu);
		ui_fill(x + edge, k, x + w, k + 2,
			j < -18 ? 0x53AEDCFFu : j < 12 ? 0x315BBAFFu : 0x253C8EFFu);
		ui_fill(x + split, k, x + split + 1, k + 2, 0xDEFFFFFFu);
	}
}

/* The citadel is a strip of procedural scenery. All layers share the
 * title's existing solid quads. No SD textures or additional render pass. */
static void fox_lantern_tower(int x, int roof, int floor)
{
	const u32 stone = 0x101838FFu, rim = 0x353866FFu;

	ui_fill(x-5, roof, x+6, floor, stone);
	ui_fill(x-4, roof+1, x-2, floor, rim);
	ui_fill(x-6, roof+7, x+7, roof+9, 0x1C2345FFu);
	ui_fill(x-6, roof+7, x+3, roof+8, 0x78618AFFu);
	ui_fill(x-7, roof-1, x+8, roof+1, stone);
	for (int i = 0; i < 5; i++)
		ui_fill(x-i-1, roof-15+i*3, x+i+2, roof-12+i*3, stone);
	ui_fill(x, roof-21, x+1, roof-14, stone);
	ui_fill(x, roof-21, x+1, roof-19, 0xFFD393FFu);
	ui_fill(x-2, roof+3, x-1, roof+6, 0xFFC38CFFu);
	ui_fill(x+2, roof+3, x+3, roof+6, 0xFFDEAAFFu);
}

static void fox_citadel(int model)
{
	const u32 stone = 0x0B1431FFu;
	/* Behind the old viaduct, small roofs rise out of the evening mist. */
	for (int i = 0; i < 21; i++) {
		int x = (i*73+21)%378;
		int y = 179 + (i*13)%19;
		ui_fill(x, y, x+14, 207, 0x2E335ECDu);
		ui_fill(x+3, y+3, x+5, y+5, 0xFFCC9DB8u);
	}
	ui_fill(0, 191, 400, 198, 0xF097AB29u);
	ui_fill(0, 198, 400, 205, 0xFFB5994Au);
	fox_lantern_tower(31, 193, 212);
	fox_lantern_tower(53, 197, 212);
	fox_lantern_tower(96, 199, 212);
	if (!model) {
		fox_lantern_tower(337, 182, 212);
		fox_lantern_tower(355, 168, 212);
		fox_lantern_tower(382, 172, 212);
		fox_lantern_tower(370, 161, 212);
		ui_fill(364, 177, 377, 181, 0x25274AFFu);
		ui_fill(367, 182, 368, 188, 0xF7B46EFFu);
		ui_fill(372, 182, 373, 188, 0xF7B46EFFu);
		ui_fill(371, 143, 381, 145, 0xFFB496FFu);
		ui_fill(371, 145, 378, 146, 0xCD6592FFu);
	}
	ui_fill(0, 206, 400, 210, stone);
	ui_fill(0, 205, 400, 206, 0xCC957DFFu);
	/* Twin shoulders merge into each pier. The sky and water remain
	 * visible through the open spans, including under the end towers. */
	for (int i = 0; i < 8; i++) {
		int x = 25 + 50*i;
		ui_fill(x-5, 210, x+6, 232, stone);
		for (int j = 0; j < 5; j++) {
			static const int half[] = { 20, 15, 12, 9, 7 };
			int y = 210 + 2*j;
			ui_fill(x-half[j], y, x+half[j]+1, y+2, stone);
		}
		ui_fill(x-6, 220, x+7, 222, 0x25264AFFu);
		ui_fill(x-5, 222, x-4, 229, 0x635080FFu);
		ui_fill(x-1, 201, x+2, 206, stone);
		ui_fill(x-4, 198, x+5, 205, 0xFFC89843u);
		ui_fill(x-1, 200, x+2, 202, 0xFFE2ACFFu);
	}
	ui_fill(0, 229, 400, 240, 0x06102AFFu);
}

static void fox_sky(float phase, int model)
{
	pol_gradient(0, 0, 400, 120, 0x040A26FFu, 0x274978FFu);
	pol_gradient(0, 120, 400, 184, 0x274978FFu, 0xD48AA5FFu);
	pol_gradient(0, 184, 400, 207, 0xD48AA5FFu, 0xFFC594FFu);
	pol_gradient(0, 207, 400, 240, 0xB6799CFFu, 0x182650FFu);
	for (int i = 0; i < 36; i++) {
		int x = 20 + (i*137+79)%360;
		int y = 18 + (i*i*43+i*17)%95;
		if (x < 188 && y > 42)
			continue;
		ui_fill(x, y, x+1, y+1, i%4 ? 0x82B2E0ACu : 0xDDF7FFFFu);
	}
	/* Northern light sweeps behind a slowly rising pearl moon. */
	for (int i = 0; i < 32; i++) {
		int x = 176 + 7*i;
		float a = i * 0.216f + phase*0.25f;
		int y = 101 - 2*i + (int)(12*sinf(a) + 4*cosf(3*a));
		u32 alpha = (u32)(i < 14 ? 2*i : 28);
		ui_fill(x, y-20, x+7, y+2, 0x52BBD300u | alpha);
		ui_fill(x, y+2, x+7, y+9, 0x7CFFEA00u | alpha);
	}
	int my = 62 + (int)(3*phase);
	for (int j = -6; j <= 6; j++) {
		int w = 31 - j*j*2/3;
		ui_fill(228-w, my+j*4-2, 228+w, my+j*4+2, 0xD5EAFF0Eu);
		ui_fill(234-w, my+j*3-2, 222+w, my+j*3+1, 0xFFEDE51Bu);
	}
	for (int j = -16; j <= 16; j++) {
		int w = (int)sqrtf((float)(272-j*j));
		u32 c = 0xFFFBE8FFu - (u32)(j+16)*0x00010200u;
		ui_fill(228-w, my+j, 228+w+1, my+j+1, c);
	}
	for (int i = 0; i < 6; i++) {
		int x = 188 + (i*23)%49 + (int)(4*phase);
		int y = my+4 + i*3;
		ui_fill(x, y, x+24+i*4, y+2, 0xBCCDF750u);
	}
	/* Irregular mountain profiles at two depths, with bands of mist. */
	for (int i = 0; i < 50; i++) {
		int x = i*8;
		int y = 186 - abs((x+19)%111-55)/2 - abs(x%53-26)/2;
		ui_fill(x, y, x+8, 194, 0x54548BC0u);
	}
	ui_fill(0, 174, 400, 189, 0xF9BAD422u);
	ui_fill(0, 180, 400, 194, 0xFFB6BF41u);
	for (int x = 0; x < 400; x += 5) {
		int y = 201 - abs((x+54)%133-66)/3 - abs(x%71-35)/2;
		ui_fill(x, y, x+5, 202, 0x373969BEu);
	}
	/* Fade towards the title and guide copy. */
	for (int i = 0; i < 12; i++)
		ui_fill(0, 105+i*4, 321-i*5, 197-i*2, 0x07183A23u);
	fox_citadel(model);
}

static void fox_seal(int model)
{
	/* A seamless slow cycle, including the short orbit of light. */
	float phase = (float)(osGetTime() % 9600) * 0.00065449847f;
	float pulse = sinf(phase);
	int cy = 109 + (int)(3.0f * sinf(2*phase));

	fox_sky(pulse, model);
	pol_frame(8, 8, 384, 224);
	for (int i = 0; i < 4; i++) {
		int x = i & 1 ? 385 : 14, y = i & 2 ? 225 : 14;
		int sx = i & 1 ? -1 : 1, sy = i & 2 ? -1 : 1;
		int xx = sx < 0 ? x-42 : x, yy = sy < 0 ? y-33 : y;
		ui_fill(xx, y, xx+43, y+1, 0xEDC987FFu);
		ui_fill(x, yy, x+1, yy+34, 0xEDC987FFu);
		fox_star(x, y, 3, UI_GOLD);
		for (int j = 0; j < 6; j++) {
			int a = x + sx*(2+j), b = y + sy*(7-j);
			ui_fill(a, b, a+1, b+1, 0xFFF1CCFFu);
		}
	}
	ui_fill(26, 119, 234, 120, 0x86BDF0BCu);
	fox_star(234, 119, 3, UI_GOLD);
	if (model)
		return;
	for (int i = 0; i < 56; i++) {
		float a = i * 0.11219974f;
		int x = 315 + (int)(54*cosf(a));
		int y = 109 + (int)(65*sinf(a));

		if (!(i % 7))
			fox_star(x, y, i%14 ? 2 : 3, 0xF2D5A3FFu);
		else
			ui_fill(x, y, x+1, y+1, 0xB8DBFFFFu);
	}
	for (int i = 0; i < 42; i++) {
		float a = i * 0.14959965f;
		int x = 315 + (int)(61*cosf(a));
		int y = 109 + (int)(28*sinf(a) - 23*cosf(a));
		ui_fill(x, y, x+2, y+1, 0xF2CD82BCu);
	}
	fox_star(315+(int)(54*cosf(phase)), 109+(int)(65*pulse), 3, UI_WHITE);
	fox_gem(280, 235-cy, 12, 0xE3C3FFFFu, 0x986FE1FFu);
	fox_gem(350, cy-16, 13, 0xC3FFE8FFu, 0x45BEAFFFu);
	fox_prism(315, cy, 42);
	fox_star(303, cy-15, 4+(int)(2*pulse), UI_WHITE);
	fox_star(328, cy+12, 3, 0xFFF0B3FFu);
	fox_star(345, cy-22, 2, 0xEBFFFFFFu);
}

/* Preserve normal main-menu hit boxes. Hub commands get generous targets. */
#define FOX_TILE_H 52
#include "fox_badges.h"

static void fox_emblem(int x, int y, int id, int lit)
{
	static const u32 colors[] = {
		0x83D7FFFFu, 0x95E8B6FFu, 0xEDD1A1FFu, 0xFFADA0FFu, 0xCEBCFFFFu
	};
	if (id < 0 || id >= 5)
		return;
	for (int i = 0; i < 15; i++) {
		unsigned mask = fox_badges[id][i];
		u32 c = lit ? (i < 7 ? 0xFFF0BCFFu : 0xFFC453FFu) :
			i < 5 ? UI_WHITE : colors[id];
		for (int j = 0; j < 15;) {
			if (mask & (1u << j)) {
				int first = j;
				while (mask & (1u << j))
					j++;
				ui_fill(x+first, y+i, x+j, y+i+1, c);
			} else {
				j++;
			}
		}
	}
}

static void fox_tile(int x, int y, int cmd, int on)
{
	static const char *const notes[] = {
		"Mates and gear", "Pull and rest", "Field guide",
		"Battle orders", "Rules and plans"
	};
	int index = cmd - CMD_XSQUAD;
	int w = CMD_W;

	pol_gradient(x + 1, y + 1, x + w - 1, y + FOX_TILE_H - 1,
		     on ? 0x3E6AB4FFu : 0x253D79FFu,
		     on ? 0x112965FFu : 0x070E29FFu);
	fox_bezel(x, y, w, FOX_TILE_H, on);
	/* Six small terraces turn a rectangular icon into an enamel seal. */
	static const u32 enamel[] = {
		0x1E538DFFu, 0x18645FFFu, 0x794536FFu, 0x803653FFu, 0x503882FFu
	};
	u32 tone = on ? 0x7D5929FFu :
		index >= 0 && index < 5 ? enamel[index] : 0x263869FFu;
	ui_fill(x + 33, y + 26, x + w - 10, y + 27, on ? 0xEBBC68FFu : 0x456199FFu);
	for (int i = 0; i < 6; i++) {
		int half = 6 + (i < 3 ? i * 3 : (5 - i) * 3);
		int yy = y + 13 + i * 4;
		ui_fill(x + 17 - half, yy, x + 18 + half, yy + 4,
			on ? 0xFFE7A0FFu : i < 3 ? 0xAFC6EBFFu : 0x536998FFu);
		ui_fill(x + 18 - half, yy + (i == 0), x + 17 + half, yy + 4 - (i == 5),
			i < 3 ? tone : 0x0C1A3CFFu);
	}
	fox_emblem(x + 10, y + 18, index, on);
	fox_star(x + 17, y + 10, 2, on ? UI_GOLD : 0x819ED8FFu);
	fox_star(x + 17, y + 40, 2, on ? UI_GOLD : 0x819ED8FFu);
	if (on) {
		int gleam = 15 + (int)((osGetTime() / 22) % 115);
		fox_star(x + gleam, y + 2, 2, 0xFFF5BAFFu);
		fox_star(x + w - 11, y + 26, 2, 0xFFF5BAFFu);
	}
	ui_print(x + 34, y + 7, g_cmd_name[cmd], on ? UI_GOLD : UI_WHITE);
	if (index >= 0 && (size_t)index < ARRAY_SIZE(notes))
		ui_print_small(x + 34, y + 30, notes[index], 0xCDE3FFFFu);
}

static void fox_scroll(int x, int y)
{
	/* A reference strip in the empty sixth position. */
	pol_gradient(x + 4, y + 3, x + 142, y + 49, 0xD2AE72FFu, 0xFAE5B6FFu);
	ui_fill(x + 8, y + 5, x + 9, y + 47, 0xB89360FFu);
	ui_fill(x + 137, y + 5, x + 138, y + 47, 0xB89360FFu);
	for (int k = 0; k < 2; k++) {
		int cy = y + 1 + k * 45;

		ui_fill(x, cy, x + 146, cy + 5, 0x985A30FFu);
		ui_fill(x + 3, cy + 1, x + 143, cy + 3, 0xF2CD83FFu);
		for (int i = 0; i < 2; i++) {
			int left = x + 2 + 137*i;
			ui_fill(left, cy - 1, left + 5, cy + 6, 0xAA783EFFu);
			ui_fill(left + 1, cy, left + 3, cy + 5, 0xFFE4A1FFu);
		}
	}
	ui_print_small(x + 12, y + 11, "L / R   Switch page", 0x392612FFu);
	ui_print_small(x + 12, y + 28, "Hold to pin a tab", 0x392612FFu);
}
