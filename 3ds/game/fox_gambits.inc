/*
 * Native Gambits page, included from zone_main.c after the chat queue.
 * Only a deliberate confirmation can change a rule or plan. Replies are
 * display data from our own system channel, never executable chat text.
 */
enum gb_page {
	GB_TEAM, GB_MEMBER, GB_SETS, GB_SET, GB_RULES, GB_CHECK, GB_LIVE,
	GB_PLAN, GB_OPTIONS, GB_CONFIRM, GB_PENDING, GB_STATUS
};
enum gb_op {
	GB_NONE, GB_MATES, GB_LIST, GB_GET, GB_CHK, GB_RST, GB_READ_PLAN,
	GB_CHANGE_PLAN, GB_ROLE
};

struct gb_person {
	char name[16], job[4];
	int slot, level, selected, out;
};

struct gb_set {
	char name[72];
	int number, count;
};

struct gb_list {
	char left[80], right[48];
};

/* Values are from alliance_members.lua and the GSQ party-role protocol. */
static const struct {
	const char *caption, *field, *words[13];
} gb_choice[] = {
	{ "Party role", "role",
	  { "auto", "tank", "melee", "mage", "ranged", "healer" } },
	{ "Range", "range",
	  { "auto", "melee", "mid", "far", "close", "near", "long" } },
	{ "Attack", "attack", { "auto", "melee", "ranged", "off" } },
	{ "Rest in battle", "rest",
	  { "off", "10", "20", "30", "40", "50", "60", "70", "80", "90", "100" } },
	{ "Wait (sec)", "wait",
	  { "job", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10" } },
	{ "After raise", "getup", { "default", "safe", "now", "call" } },
};
static const char *const gb_states[] = {
	"Not checked", "Used", "Needs battle", "Resting", "Moving",
	"Moving to position", "No target", "Condition unmet", "No action",
	"Not ready", "Refused", "Waiting for turn"
};
static const char *const gb_captions[] = {
	"Gambits", "Tactics", "Rule sets", "Rule set", "Priority",
	"Compatibility", "Live rules", "Member plan", "Choose", "Confirm",
	"The Hub", "Report"
};

static struct {
	int page, op, previous, n, lines, member, members, set, sets;
	int field, option, segment, segments, header, expected, found;
	u64 due, roster_time;
	unsigned request;
	char message[144], title[80], segment_text[640], plan[6][24];
	struct gb_person party[MATES];
	struct gb_set catalog[50]; /* stock, alliance, then the job's sets */
	struct gb_list list[48];
} gb;
static unsigned gb_sequence;

static void gb_clear(void)
{
	memset(&gb, 0, sizeof(gb));
}

static void gb_go(int page)
{
	gb.page = page;
	gb.op = GB_NONE;
	g_main_at = g_main_top = 0;
}

static void gb_report(const char *s)
{
	if (gb.op == GB_MATES) {
		gb.members = gb.member = 0;
		gb.roster_time = 0;
	}
	snprintf(gb.message, sizeof(gb.message), "%.140s", s);
	gb_go(GB_STATUS);
}

/* A command can spend a second per queued line waiting to be sent. */
static int gb_begin(int op)
{
	if (g_xq_end - g_xq_first >= XQ_LINES) {
		gb_report("Order queue full. Try again.");
		return 0;
	}
	gb_go(GB_PENDING);
	gb.op = op;
	if (++gb_sequence > 999999)
		gb_sequence = 1;
	gb.request = gb_sequence;
	gb.due = osGetTime() + 12000 + (u64)(g_xq_end - g_xq_first) * XQ_GAP_MS;
	gb.lines = gb.n = gb.header = gb.segment = gb.found = 0;
	gb.expected = -1;
	return 1;
}

static void gb_open(void)
{
	gb_clear();
	if (gb_begin(GB_MATES))
		xq_send("!gsq mates %u", gb.request);
}

static int gb_nat(const char *s, int limit)
{
	int n = 0;

	if (!*s)
		return -1;
	for (; *s; s++) {
		if (*s < '0' || *s > '9' || n > limit / 10)
			return -1;
		n = 10 * n + (*s - '0');
		if (n > limit)
			return -1;
	}
	return n;
}

/* Preserve empty fields. A truncated line never becomes a valid row. */
static int gb_split(char *s, char sep, char **fields, int cap)
{
	int n = 0;

	while (n < cap) {
		fields[n++] = s;
		s = strchr(s, sep);
		if (!s)
			return n;
		*s++ = 0;
	}
	return -1;
}

static int gb_name(const char *s)
{
	size_t n = strlen(s);

	return n >= 3 && n <= 15 &&
	       strspn(s, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ") == n;
}

static int gb_mate_line(char **v)
{
	struct gb_person *p;
	int slot = gb_nat(v[3], MATES);
	int level = gb_nat(v[7], 255), out = gb_nat(v[10], 1);
	int chosen = !strcmp(v[9], "-1") ? -1 : gb_nat(v[9], 99999999);

	if (gb.members >= MATES || slot < 1 || level < 1 || out < 0 ||
	    (chosen < 0 && strcmp(v[9], "-1")) || !gb_name(v[5]) ||
	    strlen(v[6]) != 3 || !job_of(v[6]))
		return 0;
	for (int i = 0; i < gb.members; i++)
		if (gb.party[i].slot == slot)
			return 0;
	p = &gb.party[gb.members++];
	snprintf(p->name, sizeof(p->name), "%.15s", v[5]);
	snprintf(p->job, sizeof(p->job), "%.3s", v[6]);
	p->slot = slot;
	p->level = level;
	p->out = out;
	p->selected = chosen;
	return 1;
}

static int gb_set_line(char **v)
{
	int num = gb_nat(v[3], 99999999), count = gb_nat(v[5], 48);
	struct gb_set *s;

	if (num < 1 || count < 0 || gb.sets >= (int)ARRAY_SIZE(gb.catalog) ||
	    strcmp(v[4], gb.party[gb.member].job) || !v[9][0])
		return 0;
	for (int i = 2; i < gb.sets; i++)
		if (gb.catalog[i].number == num)
			return 0;
	s = &gb.catalog[gb.sets++];
	s->number = num;
	s->count = count;
	snprintf(s->name, sizeof(s->name), "%.71s", v[9]);
	return 1;
}

/* Receive segmented rules in order. Unsupported rows stay read-only. */
static int gb_rule_line(char **v)
{
	char *part[2], *fields[30];
	struct gb_list *row;
	int seg, total, n;
	size_t used = gb.segment ? strlen(gb.segment_text) : 0;

	if (gb.n >= (int)ARRAY_SIZE(gb.list) || !gb.header ||
	    gb_nat(v[3], 48) != gb.n + 1 || gb_split(v[4], '/', part, 2) != 2)
		return 0;
	seg = gb_nat(part[0], 9);
	total = gb_nat(part[1], 9);
	if (seg != gb.segment + 1 || seg > total ||
	    (gb.segment && gb.segments != total) ||
	    used + strlen(v[5]) >= sizeof(gb.segment_text))
		return 0;
	memcpy(gb.segment_text + used, v[5], strlen(v[5]) + 1);
	gb.segment = seg;
	gb.segments = total;
	if (seg != total)
		return 1;
	gb.segment = 0;
	row = &gb.list[gb.n++];
	n = gb_split(gb.segment_text, ',', fields, (int)ARRAY_SIZE(fields));
	if (n < 8) {
		snprintf(row->left, sizeof(row->left), "%02d  Advanced rule", gb.n);
		snprintf(row->right, sizeof(row->right), "Read only");
	} else {
		snprintf(row->left, sizeof(row->left), "%02d  %.56s", gb.n,
			 fields[7][0] ? fields[7] : fields[6]);
		snprintf(row->right, sizeof(row->right), "%.18s / %.22s",
			 strcmp(fields[0], "0") ? fields[1] : "off", fields[2]);
	}
	return 1;
}

static int gb_live_line(char *text)
{
	char *items[32];
	int n = gb_split(text, ';', items, (int)ARRAY_SIZE(items));

	if (n < 1 || n + gb.n > (int)ARRAY_SIZE(gb.list))
		return 0;
	for (int k = 0; k < n; k++) {
		char *args[5];
		int fields = gb_split(items[k], ':', args, 5);
		int id, code;
		struct gb_list *row;

		if (fields < 2 || (id = gb_nat(args[0], 48)) < 1 ||
		    (code = gb_nat(args[1], 255)) < 0)
			return 0;
		row = &gb.list[gb.n++];
		snprintf(row->left, sizeof(row->left), "%02d  %s", id,
			 code < (int)ARRAY_SIZE(gb_states) ? gb_states[code] :
			 code == 20 ? "Left out" : code == 21 ? "Wait" : "Unknown");
		snprintf(row->right, sizeof(row->right), "%.38s",
			 fields >= 5 ? args[4] : "");
	}
	return 1;
}

static int gb_packet(char **v, int n)
{
	struct gb_person *p = &gb.party[gb.member];
	struct gb_set *set = &gb.catalog[gb.set];
	const char *kind = v[2];
	int ok = 0;

	if (!strcmp(kind, "err") && n >= 5) {
		gb_report(v[4]);
		return 1;
	}
	if (!strcmp(kind, "end") && n >= 4) {
		int count = gb_nat(v[3], 256);

		if (count < 0 || (gb.op == GB_GET ? gb.n : gb.lines) != count)
			return 0;
		switch (gb.op) {
		case GB_MATES:
			gb.roster_time = osGetTime();
			gb_go(GB_TEAM);
			break;
		case GB_LIST: gb_go(GB_SETS); break;
		case GB_GET:
			if (!gb.header || gb.segment || count != set->count)
				return 0;
			gb_go(GB_RULES);
			break;
		case GB_CHK: gb_go(GB_CHECK); break;
		case GB_RST: gb_go(GB_LIVE); break;
		case GB_ROLE:
			if (count != 1 || !gb.found)
				return 0;
			gb_report("Party role confirmed by the Hub.");
			break;
		default: return 0;
		}
		return 1;
	}
	if (gb.op == GB_MATES && !strcmp(kind, "mate") && n >= 12)
		ok = gb_mate_line(v);
	else if (gb.op == GB_LIST && !strcmp(kind, "set") && n == 10)
		ok = gb_set_line(v);
	else if (gb.op == GB_LIST && !strcmp(kind, "prob"))
		return 1;
	else if (gb.op == GB_GET && !strcmp(kind, "hdr") && n >= 9) {
		gb.header = !gb.header && gb_nat(v[3], 99999999) == set->number &&
			    !strcmp(v[4], p->job) && !strcmp(v[8], set->name);
		return gb.header;
	} else if (gb.op == GB_GET && !strcmp(kind, "rule") && n == 6)
		return gb_rule_line(v);
	else if (gb.op == GB_RST && !strcmp(kind, "rst") && n == 4)
		ok = gb_live_line(v[3]);
	else if (gb.op == GB_ROLE && !strcmp(kind, "pr") && n >= 8) {
		ok = gb_nat(v[3], MATES) == p->slot && !strcmp(v[4], p->name) &&
		     !strcmp(v[5], p->job) && gb_nat(v[7], 5) == gb.option;
		gb.found = ok;
	} else if (gb.op == GB_CHK && !strcmp(kind, "chk") && n == 5 &&
		   gb.n < (int)ARRAY_SIZE(gb.list)) {
		int index = gb_nat(v[3], 48);
		struct gb_list *row = &gb.list[gb.n++];

		snprintf(row->left, sizeof(row->left), "%02d  %.65s", index, v[4]);
		row->right[0] = 0;
		ok = index > 0;
	}
	if (ok)
		gb.lines++;
	return ok;
}

static void gb_plan_line(char **v, int n)
{
	struct gb_person *p = &gb.party[gb.member];
	int range, atk;

	if (n < 2)
		return;
	if (!strcmp(v[0], "alno")) {
		if (n >= 5 && (!strcmp(v[1], "member") || !strcmp(v[1], "members")))
			gb_report(v[4]);
		return;
	}
	if (gb.op == GB_CHANGE_PLAN) {
		if (!strcmp(v[0], "alok") && !strcmp(v[1], "member"))
			gb_report("Plan updated. Reopen Member plan to refresh.");
		return;
	}
	if (!strcmp(v[0], "almbs")) {
		gb.expected = gb_nat(v[1], 64);
		gb.found = gb.lines = 0;
	} else if (gb.expected >= 0 && !strcmp(v[0], "almb") && n >= 19) {
		gb.lines++;
		if (strcmp(v[3], p->name) || strcmp(v[4], "m") || strcmp(v[7], p->job))
			return;
		range = gb_nat(v[12], 6);
		atk = gb_nat(v[13], 5);
		gb.found = 1;
		snprintf(gb.plan[0], sizeof(gb.plan[0]), "%.23s", v[18]);
		snprintf(gb.plan[1], sizeof(gb.plan[1]), "%s",
			 range < 0 ? "-" : gb_choice[1].words[range]);
		snprintf(gb.plan[2], sizeof(gb.plan[2]), "%s",
			 atk == 3 ? "melee" : atk == 4 ? "ranged" :
			 atk == 5 ? "off" : "auto");
		snprintf(gb.plan[3], sizeof(gb.plan[3]), "%.12s",
			 strcmp(v[15], "0") ? v[15] : "off");
		snprintf(gb.plan[4], sizeof(gb.plan[4]), "%.12s",
			 strcmp(v[16], "j") ? v[16] : "job");
		snprintf(gb.plan[5], sizeof(gb.plan[5]), "%.12s",
			 strcmp(v[17], "-") ? v[17] : "default");
	} else if (n >= 3 && !strcmp(v[0], "alok") && !strcmp(v[1], "members")) {
		if (gb.found && gb.expected == gb.lines && gb_nat(v[2], 64) == gb.lines)
			gb_go(GB_PLAN);
		else
			gb_report("Mate unavailable. Refresh the roster.");
	}
}

static int gb_read(const struct xi_chat *c)
{
	char line[152], *v[26];
	int n;

	if (g_main != MAIN_XGAMBIT || gb.page != GB_PENDING ||
	    g_zone.self_index >= XI_ENTITIES || !c->name[0] ||
	    strncmp(c->name, g_zone.entity[g_zone.self_index].name,
		    sizeof(c->name)) || osGetTime() > gb.due)
		return 0;
	if (c->kind == 6 && (gb.op == GB_READ_PLAN || gb.op == GB_CHANGE_PLAN) &&
	    !strncmp(c->text, "squadpanel:al", 13)) {
		snprintf(line, sizeof(line), "%.140s", c->text + 11);
		n = gb_split(line, '|', v, (int)ARRAY_SIZE(v));
		gb_plan_line(v, n);
	} else if (c->kind == 29 && !strncmp(c->text, "GSQ|", 4)) {
		snprintf(line, sizeof(line), "%.151s", c->text);
		n = gb_split(line, '|', v, (int)ARRAY_SIZE(v));
		if (n < 3 || gb_nat(v[1], 999999) != (int)gb.request)
			return 0;
		if (!gb_packet(v, n))
			gb_report("Incomplete reply. Refresh and try again.");
	} else {
		return 0;
	}
	if (gb.page != GB_PENDING)
		show_main();
	return 1;
}

static void gb_tick(void)
{
	if (g_main == MAIN_XGAMBIT && gb.page == GB_PENDING &&
	    osGetTime() > gb.due) {
		gb_report("No reply. Refresh before retrying.");
		show_main();
	}
}

static int gb_rows(void)
{
	int n = 0;

	switch (gb.page) {
	case GB_TEAM: return gb.members + 1;
	case GB_MEMBER: return 5;
	case GB_SETS: return gb.sets;
	case GB_SET: return gb.set < 2 ? 2 : 4;
	case GB_RULES:
	case GB_CHECK:
	case GB_LIVE: return gb.n ? gb.n : 1;
	case GB_PLAN: return (int)ARRAY_SIZE(gb_choice);
	case GB_OPTIONS:
		while (gb_choice[gb.field].words[n])
			n++;
		return n;
	case GB_CONFIRM: return 2;
	case GB_STATUS: return 2;
	default: return 1;
	}
}

static void gb_row(int k, struct gb_list *r)
{
	static const char *const actions[] = {
		"Rule sets", "Party role", "Member plan", "Live rules", "Refresh roster"
	};
	static const char *const set_actions[] = {
		"Assign", "Back", "Read rules", "Check against mate"
	};
	struct gb_person *p = &gb.party[gb.member];
	struct gb_set *s = &gb.catalog[gb.set];
	const char *a = "", *b = "";

	switch (gb.page) {
	case GB_TEAM:
		if (k == gb.members) {
			a = "Refresh roster";
			b = gb.members ? "" : "No mates";
		} else {
			p = &gb.party[k];
			snprintf(r->left, sizeof(r->left), "%02d   %s", p->slot, p->name);
			snprintf(r->right, sizeof(r->right), "%s %d   %s", p->job, p->level,
				 p->out ? "Out" : "Home");
			return;
		}
		break;
	case GB_MEMBER:
		a = actions[k];
		if (k == 0) {
			snprintf(r->left, sizeof(r->left), "%s", a);
			if (p->selected > 0)
				snprintf(r->right, sizeof(r->right), "Set %d", p->selected);
			else
				snprintf(r->right, sizeof(r->right), "%s",
					 p->selected ? "Alliance" : "Stock");
			return;
		}
		if (k == 3)
			b = p->out ? "Check" : "Call first";
		break;
	case GB_SETS:
		s = &gb.catalog[k];
		snprintf(r->left, sizeof(r->left), "%s", s->name);
		if (p->selected == s->number)
			snprintf(r->right, sizeof(r->right), "Chosen");
		else if (k >= 2)
			snprintf(r->right, sizeof(r->right), "%d rules", s->count);
		return;
	case GB_SET: a = set_actions[k]; break;
	case GB_RULES:
	case GB_CHECK:
	case GB_LIVE:
		if (gb.n) {
			*r = gb.list[k];
			return;
		}
		a = gb.page == GB_CHECK ? "All rules usable" : "No rules reported";
		break;
	case GB_PLAN:
		a = gb_choice[k].caption;
		b = gb.plan[k];
		break;
	case GB_OPTIONS:
		a = gb_choice[gb.field].words[k];
		b = gb_choice[gb.field].caption;
		break;
	case GB_CONFIRM:
		a = k ? "Confirm change" : "Cancel";
		b = k ? p->name : "";
		break;
	case GB_PENDING: a = "Waiting for the Hub..."; break;
	case GB_STATUS:
		a = k ? "Refresh roster" : "Back to roster";
		break;
	}
	snprintf(r->left, sizeof(r->left), "%s", a);
	snprintf(r->right, sizeof(r->right), "%s", b);
}

/* Faceted crystal on a brass-edged blue scroll. Touch coordinates match
 * page_row_at(), including rows reached with the previous/next buttons.
 */
static void gb_draw(void)
{
	struct gb_person *p = &gb.party[gb.member];
	const char *title = gb_captions[gb.page];
	char label[148] = "", footer[36];
	int n = gb_rows();
	const u32 gold = 0xE4C484FFu, ice = 0xA9F3FFFFu;

	ui_screen(UI_BOTTOM);
	ui_clear();
	pol_gradient(0, 0, UI_W, UI_H, 0x233E7EFFu, 0x07102CFFu);
	pol_gradient(0, 0, UI_W, 27, 0x334F8FFFu, 0x09183BFFu);
	for (int y = -9; y <= 9; y++) {
		int w = 1 + (9 - abs(y)) * 2 / 3;

		ui_fill(18 - w, 14 + y, 18, 15 + y, y < 0 ? ice : 0x498CD5FFu);
		ui_fill(18, 14 + y, 18 + w, 15 + y, y < 0 ? 0x579EEEFFu : ice);
	}
	ui_print(32, 6, title, UI_GOLD);
	if (gb.page == GB_TEAM)
		snprintf(label, sizeof(label), "%d / %d mates", gb.members, MATES);
	else if (gb.page == GB_SET || gb.page == GB_RULES || gb.page == GB_CHECK)
		snprintf(label, sizeof(label), "%s", gb.catalog[gb.set].name);
	else if (gb.page == GB_CONFIRM)
		snprintf(label, sizeof(label), "%s", gb.title);
	else if (gb.page == GB_OPTIONS)
		snprintf(label, sizeof(label), "%s", gb_choice[gb.field].caption);
	else if (p->name[0])
		snprintf(label, sizeof(label), "%s / %s", p->name, p->job);
	fit_small(label, sizeof(label), 154);
	ui_print_small(304 - ui_small_width(label), 8, label, ice);
	pol_gradient(8, 30, 312, 211, 0x182E61FFu, 0x060D2BFFu);
	fox_bezel(7, 28, 306, 186, 0);
	if (gb.page != GB_STATUS && n > 0 && n < PAGE_ROWS)
		fox_crest(159, LIST_Y + 6 + n * ROW_H, 208);
	for (int y = 28; y <= 210; y += 182) {
		ui_fill(6, y, 314, y + 4, 0x926638FFu);
		ui_fill(6, y + 1, 314, y + 2, gold);
		for (int x = 8; x < 312; x += 299)
			ui_fill(x, y - 2, x + 4, y + 6, gold);
	}
	for (int i = 0; i < PAGE_ROWS && g_main_top + i < n; i++) {
		struct gb_list r = { { 0 }, { 0 } };
		int k = g_main_top + i, on = k == g_main_at;
		int y = LIST_Y + 4 + i * ROW_H;
		float width;

		gb_row(k, &r);
		if (on) {
			fox_band(12, y, 296, 21);
			ui_hand(33, y, ROW_H);
		} else if (i > 0) {
			ui_fill(21, y - 1, 299, y, 0x2A416BFFu);
		}
		fit_small(r.right, sizeof(r.right), 110);
		width = ui_small_width(r.right);
		fit_small(r.left, sizeof(r.left), 250 - width);
		ui_print_small(39, (float)y + 4, r.left, on ? UI_GOLD : UI_WHITE);
		ui_print_small(295 - width, (float)y + 4, r.right, ice);
	}
	if (gb.page == GB_STATUS) {
		int start[6], length[6];
		int lines = wrap(gb.message, 270, start, length, 6);

		for (int i = 0; i < lines; i++) {
			snprintf(label, sizeof(label), "%.*s", length[i], gb.message + start[i]);
			ui_print_small(22, 93 + (float)i * 16, label, ice);
		}
	}
	if (n > PAGE_ROWS)
		snprintf(footer, sizeof(footer), "<    %d / %d    >", g_main_at + 1, n);
	else
		snprintf(footer, sizeof(footer), "A  Open     X  Close");
	ui_print_small(14, 221, "B   Back", gold);
	ui_print_small(160 - ui_small_width(footer) / 2, 221, footer, UI_WHITE);
	ui_print_small(253, 221, "Y  Reload", ice);
	ui_show(1);
}

static void gb_back(void)
{
	switch (gb.page) {
	case GB_TEAM:
		page_leave();
		page_enter(MAIN_TOP);
		g_cmd_page = 1;
		g_cmd = CMD_XGAMBIT;
		gb_clear();
		break;
	case GB_RULES:
	case GB_CHECK: gb_go(GB_SET); break;
	case GB_SET: gb_go(GB_SETS); break;
	case GB_SETS:
	case GB_PLAN:
	case GB_LIVE: gb_go(GB_MEMBER); break;
	case GB_OPTIONS: gb_go(gb.previous); break;
	case GB_CONFIRM: gb_go(gb.field < 0 ? GB_SET : GB_OPTIONS); break;
	case GB_PENDING:
		if (gb.op == GB_MATES) {
			gb.members = 0;
			gb.member = 0;
		}
		gb_go(GB_TEAM);
		break;
	default: gb_go(GB_TEAM);
	}
}

static void gb_apply(void)
{
	struct gb_person *p = &gb.party[gb.member];
	const struct gb_set *set = &gb.catalog[gb.set];

	/* Never leave a write behind unrelated waiting orders. */
	if (g_xq_first != g_xq_end || osGetTime() - gb.roster_time > 120000) {
		gb_report("Queue busy or roster expired. Refresh before changing tactics.");
		return;
	}
	if (gb.field < 0) {
		char choice[16];

		if (set->number > 0)
			snprintf(choice, sizeof(choice), "%d", set->number);
		else
			snprintf(choice, sizeof(choice), "%s", set->number ? "alliance" : "off");
		gb_report("Check the server reply. Reload the roster to see the choice.");
		xq_ask("Rule set", MAIN_XGAMBIT, "!squad ruleset %d %s", p->slot, choice);
	} else if (gb.field == 0) {
		if (gb_begin(GB_ROLE))
			xq_send("!gsq prs %u %d %d", gb.request, p->slot, gb.option);
	} else if (gb_begin(GB_CHANGE_PLAN)) {
		xq_send("!squad plan member %s %s %s", p->name,
			gb_choice[gb.field].field, gb_choice[gb.field].words[gb.option]);
	}
}

static void gb_activate(void)
{
	int k = g_main_at;
	struct gb_person *p = &gb.party[gb.member];
	struct gb_set *set = &gb.catalog[gb.set];

	if (k < 0 || k >= gb_rows())
		return;
	switch (gb.page) {
	case GB_TEAM:
		if (k == gb.members)
			gb_open();
		else {
			gb.member = k;
			gb_go(GB_MEMBER);
		}
		break;
	case GB_MEMBER:
		if (k == 0) {
			gb.sets = 2;
			gb.set = 0;
			gb.catalog[0] = (struct gb_set){ "Stock job rules", 0, 0 };
			gb.catalog[1] = (struct gb_set){ "Stock alliance", -1, 0 };
			if (gb_begin(GB_LIST))
				xq_send("!gsq list %u %s", gb.request, p->job);
		} else if (k == 1) {
			gb.field = 0;
			gb.previous = GB_MEMBER;
			gb_go(GB_OPTIONS);
		} else if (k == 2) {
			if (gb_begin(GB_READ_PLAN))
				xq_send("!squad plan ui members");
		} else if (k == 3) {
			if (!p->out)
				gb_report("Call this mate first.");
			else if (gb_begin(GB_RST))
				xq_send("!gsq rst %u %d", gb.request, p->slot);
		} else {
			gb_open();
		}
		break;
	case GB_SETS:
		gb.set = k;
		gb_go(GB_SET);
		break;
	case GB_SET:
		if (!k) {
			gb.field = -1;
			snprintf(gb.title, sizeof(gb.title), "%s", set->name);
			gb_go(GB_CONFIRM);
		} else if (k == 1) {
			gb_back();
		} else if (k == 2) {
			if (gb_begin(GB_GET))
				xq_send("!gsq get %u %d", gb.request, set->number);
		} else if (!p->out) {
			gb_report("Call this mate first.");
		} else if (gb_begin(GB_CHK)) {
			xq_send("!gsq chk %u %d %d", gb.request, p->slot, set->number);
		}
		break;
	case GB_PLAN:
		gb.field = k;
		gb.previous = GB_PLAN;
		gb_go(GB_OPTIONS);
		break;
	case GB_OPTIONS:
		gb.option = k;
		snprintf(gb.title, sizeof(gb.title), "%s / %s",
			 gb_choice[gb.field].caption, gb_choice[gb.field].words[k]);
		gb_go(GB_CONFIRM);
		break;
	case GB_CONFIRM:
		if (k)
			gb_apply();
		else
			gb_back();
		break;
	case GB_STATUS:
		if (k || !gb.roster_time)
			gb_open();
		else
			gb_back();
		break;
	case GB_PENDING: break;
	default: gb_back();
	}
}

static void gb_scroll(int direction)
{
	int n = gb_rows(), top = g_main_top + direction * PAGE_ROWS;

	if (n <= PAGE_ROWS)
		return;
	if (top < 0)
		top = 0;
	if (top >= n)
		top = (n - 1) / PAGE_ROWS * PAGE_ROWS;
	g_main_top = g_main_at = top;
}

static void gb_pad(u32 down)
{
	if (down & KEY_B)
		gb_back();
	else if (down & KEY_Y)
		gb_open();
	else if (down & KEY_A)
		gb_activate();
}

static void gb_touch(int x, int y)
{
	int k = page_row_at(x, y, gb_rows(), g_main_top);

	if (y >= 215) {
		if (x < 83)
			gb_back();
		else if (x > 233)
			gb_open();
		else
			gb_scroll(x < 160 ? -1 : 1);
	} else if (k >= 0 && k == g_main_at) {
		gb_activate();
	} else if (k >= 0) {
		g_main_at = k;
	}
}
