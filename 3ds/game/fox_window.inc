/* Window trim for the 320 px touch screen. All coordinates are integral. */
static void fox_bezel(int x, int y, int w, int h, int lit)
{
	int r = x + w, b = y + h;
	u32 rim = lit ? 0xFFE1A4FFu : 0xB4C4DCFFu;
	u32 side = lit ? 0xAA7540FFu : 0x536A90FFu;

	ui_fill(x + 3, y, r - 3, y + 1, rim);
	ui_fill(x + 2, y + 1, r - 2, y + 2, side);
	ui_fill(x + 2, b - 2, r - 2, b - 1, rim);
	ui_fill(x + 3, b - 1, r - 3, b, side);
	for (int j = 0; j < 2; j++) {
		int a = j ? r - 2 : x;
		ui_fill(a, y + 3, a + 2, b - 3, side);
		ui_fill(a, y + 3, a + 1, b - 3, rim);
		for (int k = 0; k < 2; k++) {
			int u = j ? r - 4 : x + 1, v = k ? b - 4 : y + 1;
			ui_fill(u, v, u + 3, v + 3, 0xAC743AFFu);
			ui_fill(u, v, u + 2, v + 2, 0xFFE3A0FFu);
			ui_fill(j ? r - 12 : x + 4, k ? b - 4 : y + 3,
				j ? r - 4 : x + 12, k ? b - 3 : y + 4, 0xC39C62FFu);
		}
	}
}

/* An engraved feather fan behind the floating crystal. Draw it only in
 * unused rows, leaving room around the cursor and the bottom rail. */
static void fox_crest(int cx, int top, int end)
{
	int room = end - top;
	if (room < 32)
		return;
	int cy = (top + end) / 2, size = room > 48 ? 19 : 12;
	int step = (int)((osGetTime() / 160) % 20);
	int bob = (step < 10 ? step : 20 - step) / 3 - 1;
	for (int side = -1; side <= 1; side += 2) {
		int a = cx + side * 55, b = cx + side * 117;
		ui_fill(side < 0 ? b : a, cy, side < 0 ? a : b, cy + 1, 0x526491FFu);
		for (int j = -2; j <= 2; j++) {
			int d = 2 - abs(j);
			ui_fill(b - d, cy + j, b + d + 1, cy + j + 1, 0xEDC580FFu);
		}
		for (int feather = 0; feather < 4; feather++) {
			int y = cy - 10 + 5 * feather;
			for (int j = 0; j < 5; j++) {
				int inner = 14 + (4 - j) * 3;
				int outer = 58 - 8 * feather - j * 4;
				if (outer <= inner)
					continue;
				ui_fill(cx + (side < 0 ? -outer : inner), y + j,
					cx + (side < 0 ? -inner : outer), y + j + 1,
					j == 0 ? 0xBEA270FFu : j == 1 ? 0x7D8DB7FFu : 0x344D82FFu);
			}
		}
		for (int j = -8; j <= 8; j++) {
			int px = cx + side * (16 - abs(j) / 2);
			ui_fill(px, cy + j, px + 2, cy + j + 1, 0xC89F61FFu);
		}
		int u = cx + side * (72 + step * 2);
		ui_fill(u - 2, cy, u + 3, cy + 1, 0xB9EBFFFFu);
		ui_fill(u, cy - 2, u + 1, cy + 3, 0xB9EBFFFFu);
	}
	for (int j = -size; j <= size; ++j) {
		int w = 1 + (size - abs(j)) / 2, y = cy + j + bob;
		int k = cx - w / 3;
		ui_fill(cx - w, y, k, y + 1, j < 0 ? 0xB7F4FFFFu : 0x489DF8FFu);
		ui_fill(k, y, cx + w, y + 1, j < 0 ? 0x59BDEBFFu : 0x354DB9FFu);
		ui_fill(k, y, k + 1, y + 1, j < 0 ? 0xFFFFFFFFu : 0x8ACBFFFFu);
	}
}

static void fox_band(int x, int y, int w, int h)
{
	/* Warm registration marks bracket the native pointing hand. */
	pol_gradient(x, y, x + w, y + h, 0x4981D7FFu, 0x18377CFFu);
	ui_fill(x + 4, y + 2, x + w - 4, y + 3, 0x659FEEFFu);
	ui_fill(x + 5, y + h - 3, x + w - 5, y + h - 2, 0x304E9EFFu);
	ui_fill(x + 2, y, x + w - 2, y + 1, 0xAACDEFFFu);
	ui_fill(x + 2, y + h - 1, x + w - 2, y + h, 0x627FBCFFu);
	ui_fill(x, y + 1, x + 2, y + h - 1, 0xFFD176FFu);
	ui_fill(x + w - 2, y + 1, x + w, y + h - 1, 0xFFD176FFu);
	int cy = y + h / 2;
	for (int t = -2; t <= 2; t++) {
		int d = 2 - abs(t);
		ui_fill(x + w - 5 - d, cy + t, x + w - 4 + d, cy + t + 1,
			t < 0 ? 0xFFF0BFFFu : 0xEBB054FFu);
	}
}
