/* Use the existing rate-limited in-zone command queue. */
static const struct {
	const char *title;
	const char *order;
} fox_orders[] = {
	{ "Attack target", "attack" },
	{ "Stop attacking", "stop" },
	{ "Defend party", "defend on" },
	{ "Stop defending", "defend off" },
	{ "Follow close", "follow close" },
	{ "Follow normally", "follow normal" },
	{ "Follow far", "follow far" },
	{ "Equip best gear", "autoequip now" },
	{ "Engage immediately", "engage first" },
	{ "Wait for my swing", "engage normal" },
};

static void fox_order_row(int k, struct row *r)
{
	snprintf(r->left, sizeof(r->left), "%s", fox_orders[k].title);
	if (!k)
		r->colour = UI_GOLD;
}

static void fox_order_send(void)
{
	if (g_main_at < 0 || (size_t)g_main_at >= ARRAY_SIZE(fox_orders))
		return;
	xq_command("!squad %s", fox_orders[g_main_at].order);
}

/* The server checks the slot, name, job, rules and the starting level. */
static void fox_add_mate(void)
{
	char name[16] = "";
	const char *letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";

	if (!type_text("New squad mate - 3 to 15 letters", name, sizeof(name)))
		return;
	if (strlen(name) < 3 || strspn(name, letters) != strlen(name)) {
		say_long("A mate's name must be 3 to 15 letters.");
		return;
	}
	xq_command("!squad new %s %s", name, job_name((u8)fox_mate_job));
}
