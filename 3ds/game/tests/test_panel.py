"""Run the client's own squad panel code on a PC: what it asks a world, and that it reads the short answer as the whole one."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def piece(text, begin, end):
    """The source from one marker up to the next. Each marker is there once."""
    if text.count(begin) != 1:
        raise SystemExit(f"Source changed near {begin[:50]!r}")
    i = text.index(begin)
    return text[i:text.index(end, i + len(begin))]


HEAD = r'''
#include <assert.h>
#include <ctype.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MATES 18
#define HELP_WAIT_MS 3000
enum { MAIN_TOP, MAIN_XSQUAD, MAIN_XMATE, MAIN_XCAMP, MAIN_XHELP, MAIN_XCOOP, MAIN_XQR, MAIN_XGAMBIT, MAIN_XTEXT };

static int g_zone;
static u64 now = 100000;
static char sent[16][64];
static int nsent, shown, again;
static int g_main = MAIN_TOP, g_main_at, g_main_top, g_nxt;
static u64 g_help_until;

static u64 osGetTime(void) { return now; }
static void show_main(void) { ++shown; }
static void xmate_again(void) { ++again; }
/* what goes to the world as chat */
static void xi_zone_say(int *z, int kind, const char *text)
{
    assert(z == &g_zone && kind == 0 && nsent < 16);
    snprintf(sent[nsent++], sizeof(sent[0]), "%s", text);
}
'''

TESTS = r'''
/* the whole answer of a world with six mates (squad.lua, 72 lines) */
static const char *const WHOLE[] = {
    "squadpanel:1|Mate1|WAR|60|-|0|auto|balanced|0|15", "squadpanel:jl|1|WAR:60,WHM:30", "squadpanel:rs|1|off|-|0|-|0|-|0|0|-",
    "squadpanel:2|Mira|WHM|75|BLM|37|healer|conserve|1|0", "squadpanel:jl|2|WHM:75,BLM:37", "squadpanel:rs|2|off|-|0|-|0|-|0|0|-",
    "squadpanel:3|Mate3|PLD|75|WAR|37|tank|aggressive|1|15", "squadpanel:jl|3|PLD:75,WAR:37", "squadpanel:rs|3|off|-|0|-|0|-|0|0|-",
    "squadpanel:4|Mate4|BLM|60|-|0|damage|balanced|0|15", "squadpanel:jl|4|BLM:60", "squadpanel:rs|4|off|-|0|-|0|-|0|0|-",
    "squadpanel:5|Mate5|BRD|60|-|0|support|balanced|0|15", "squadpanel:jl|5|BRD:60", "squadpanel:rs|5|off|-|0|-|0|-|0|0|-",
    "squadpanel:6|Mate6|THF|60|NIN|30|auto|balanced|1|15", "squadpanel:jl|6|THF:60,NIN:30", "squadpanel:rs|6|off|-|0|-|0|-|0|0|-",
    "squadpanel:camp|1|3|0|7", "squadpanel:campwait|-", "squadpanel:camplinks|0", "squadpanel:campreadyhp|60|0",
    "squadpanel:campothersmp|30|0", "squadpanel:pullspell|0", "squadpanel:pullspells|0/0|", "squadpanel:campst|0|0|pulling|0|0|0",
    "squadpanel:camprange|60|0", "squadpanel:pullopen|0", "squadpanel:engage|1", "squadpanel:auto|1", "squadpanel:fighton|0",
    "squadpanel:adv|0|0|-", "squadpanel:plvl|-6|2|0", "squadpanel:plvlfrom|0|75|Testcharone",
    "squadpanel:delay|1|0", "squadpanel:delay|2|0", "squadpanel:delay|3|0", "squadpanel:delay|4|0", "squadpanel:delay|5|0", "squadpanel:delay|6|0",
    "squadpanel:opt|1|0|0|-|0|-", "squadpanel:pos|1|0", "squadpanel:atk|1|0", "squadpanel:rf|1|0|-1",
    "squadpanel:opt|2|0|0|-|0|-", "squadpanel:pos|2|0", "squadpanel:atk|2|0", "squadpanel:rf|2|0|-1",
    "squadpanel:opt|3|0|0|-|0|-", "squadpanel:pos|3|0", "squadpanel:atk|3|0", "squadpanel:rf|3|0|-1",
    "squadpanel:opt|4|0|0|-|0|-", "squadpanel:pos|4|0", "squadpanel:atk|4|0", "squadpanel:rf|4|0|-1",
    "squadpanel:opt|5|0|0|-|0|-", "squadpanel:pos|5|0", "squadpanel:atk|5|0", "squadpanel:rf|5|0|-1",
    "squadpanel:opt|6|0|0|-|0|-", "squadpanel:pos|6|0", "squadpanel:atk|6|0", "squadpanel:rf|6|0|-1",
    "squadpanel:chan|1", "squadpanel:cap|campmove,camprange,gearlock,weapontype,restpose,idlefun,range7,pullopener",
    "squadpanel:cap2|campwait,avoidlinks,idlerest,readyhp,pullfrom,othersmp,food1,stock1,autoattack",
    "squadpanel:cap3|foodforget,perjob,skills1,bodymode,bodies1,panelpage,presets1,af1,paneldiff,gearsave1",
    "squadpanel:body|new|1", "squadpanel:idle|1", "squadpanel:idlerest|1", "squadpanel:end",
};

/* squad_panel_lean.lua: a mate's own line (its head is a number), the camp's, auto-equip and the end */
static int lean_line(const char *line)
{
    static const char *const keep[] = { "camp|", "campst|", "camprange|", "adv|", "auto|", "end" };
    const char *body = line + 11;

    if (isdigit((unsigned char)body[0]))
        return 1;
    for (size_t i = 0; i < ARRAY_SIZE(keep); ++i)
        if (!strncmp(body, keep[i], strlen(keep[i])))
            return 1;
    return 0;
}

struct seen {
    struct mate pm[MATES];
    int npm, camp_on, camp_puller, camp_paused, camp_pulls, camp_range, camp_rest, xc_puller, xc_range, auto_equip;
    char camp_state[12];
};

static void look(struct seen *s)
{
    memset(s, 0, sizeof(*s));
    memcpy(s->pm, g_pm, sizeof(g_pm));
    s->npm = g_npm;
    s->camp_on = g_camp_on;
    s->camp_puller = g_camp_puller;
    s->camp_paused = g_camp_paused;
    s->camp_pulls = g_camp_pulls;
    s->camp_range = g_camp_range;
    s->camp_rest = g_camp_rest;
    s->xc_puller = g_xc_puller;
    s->xc_range = g_xc_range;
    s->auto_equip = g_auto_equip;
    snprintf(s->camp_state, sizeof(s->camp_state), "%s", g_camp_state);
}

/* asks for the panel as the client does, then hands it the answer; -> the lines it was handed */
static int answer(int lean)
{
    int lines = 0, before = nsent;

    now += XQ_GAP_MS;
    xq_send("!squad panel");
    xifo_tick();
    assert(nsent == before + 1 && !strcmp(sent[nsent - 1], "!squad panel lean"));
    assert(g_pm_fresh == 1);
    for (size_t i = 0; i < ARRAY_SIZE(WHOLE); ++i)
        if (!lean || lean_line(WHOLE[i])) {
            assert(panel_line(WHOLE[i]) == 1);
            ++lines;
        }
    return lines;
}

int main(void)
{
    static struct seen whole, lean;
    char line[80];
    int n;

    (void)g_pmate;
    (void)g_xm_lock;
    (void)fox_mate_job;
    (void)g_main_top;
    (void)g_help_until;
    (void)g_nxt;

    /* an order goes first, the panel a second later, as the short question */
    xq_command("!squad %s", "attack");
    xifo_tick();
    assert(nsent == 1 && !strcmp(sent[0], "!squad attack") && !g_pm_fresh);
    xifo_tick();
    assert(nsent == 1);
    now += XQ_GAP_MS;
    xifo_tick();
    assert(nsent == 2 && !strcmp(sent[1], "!squad panel lean") && g_pm_fresh == 1);
    assert(g_xq_first == g_xq_end);
    g_pm_fresh = 0;

    /* every other line goes as it is */
    now += XQ_GAP_MS;
    xq_send("!gsq mates %u", 7u);
    xifo_tick();
    now += XQ_GAP_MS;
    xq_send("!squad plan ui members");
    xifo_tick();
    now += XQ_GAP_MS;
    xq_send("!squad panel 3");
    xifo_tick();
    assert(nsent == 5 && !strcmp(sent[2], "!gsq mates 7") && !strcmp(sent[3], "!squad plan ui members"));
    assert(!strcmp(sent[4], "!squad panel 3") && !g_pm_fresh);
    nsent = 0;

    /* the whole answer (a world without squad_panel_lean.lua), then the short one: the same squad and camp */
    n = answer(0);
    assert(n == (int)ARRAY_SIZE(WHOLE) && n == 72);
    look(&whole);
    memset(g_pm, 0, sizeof(g_pm));
    g_npm = g_camp_on = g_camp_puller = g_camp_paused = g_camp_pulls = g_auto_equip = g_xc_puller = 0;
    g_camp_range = g_xc_range = 30;
    g_camp_rest = 1;
    snprintf(g_camp_state, sizeof(g_camp_state), "off");
    n = answer(1);
    assert(n == 12);
    look(&lean);
    assert(!memcmp(&whole, &lean, sizeof(whole)));
    assert(lean.npm == 6 && !g_pm_fresh);
    assert(lean.pm[0].slot == 1 && !strcmp(lean.pm[0].name, "Mate1") && lean.pm[0].mjob == 1 && lean.pm[0].level == 60 &&
           lean.pm[0].sub == 0 && lean.pm[0].role == 0 && lean.pm[0].mode == 0 && lean.pm[0].out == 0);
    assert(lean.pm[1].slot == 2 && !strcmp(lean.pm[1].name, "Mira") && lean.pm[1].mjob == 3 && lean.pm[1].level == 75 &&
           lean.pm[1].sub == 4 && lean.pm[1].sub_level == 37 && lean.pm[1].role == 3 && lean.pm[1].mode == 2 && lean.pm[1].out == 1);
    assert(lean.pm[2].mjob == 7 && lean.pm[2].role == 1 && lean.pm[2].mode == 1 && lean.pm[5].mjob == 6 && lean.pm[5].sub == 13);
    assert(lean.camp_on == 1 && lean.camp_puller == 3 && lean.xc_puller == 3 && lean.camp_paused == 0 && lean.camp_pulls == 7);
    assert(!strcmp(lean.camp_state, "pulling") && lean.camp_range == 60 && lean.xc_range == 60 && lean.camp_rest == 0);
    assert(lean.auto_equip == 1);

    /* the Squad page is drawn again as the lines come, and a mate's page is asked again */
    shown = again = 0;
    g_main = MAIN_XSQUAD;
    assert(panel_line("squadpanel:auto|0") && shown == 1 && again == 0 && g_auto_equip == 0);
    g_main = MAIN_XMATE;
    assert(panel_line("squadpanel:auto|1") && shown == 2 && again == 1);
    g_main = MAIN_TOP;
    assert(panel_line("squadpanel:end") && shown == 2);

    /* nobody left: the short answer has no mate line, and its "end" empties the list */
    now += XQ_GAP_MS;
    xq_send("!squad panel");
    xifo_tick();
    assert(g_pm_fresh == 1 && g_npm == 6);
    assert(panel_line("squadpanel:camp|0|0|0|0") && panel_line("squadpanel:campst|0|0|off|0|0|0"));
    assert(panel_line("squadpanel:camprange|60|0") && panel_line("squadpanel:auto|0") && panel_line("squadpanel:adv|0|1|-"));
    assert(g_npm == 6);
    assert(panel_line("squadpanel:end") && g_npm == 0 && !g_pm_fresh && g_xc_puller == 0 && g_camp_rest == 1);

    /* all eighteen places */
    now += XQ_GAP_MS;
    xq_send("!squad panel");
    xifo_tick();
    for (int i = 1; i <= 19; ++i) {
        snprintf(line, sizeof(line), "squadpanel:%d|Mate%d|WAR|60|-|0|auto|balanced|0|15", i, i);
        assert(panel_line(line));
    }
    assert(panel_line("squadpanel:end") && g_npm == MATES && g_pm[17].slot == 18 && !strcmp(g_pm[17].name, "Mate18"));

    /* a line that is not the panel's stays in the log */
    assert(!panel_line("Your squad is resting.") && !panel_line("squadpanel") && !panel_line(""));
    puts("3DS squad panel passed");
    return 0;
}
'''


def source(upstream):
    here = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(here))
    import apply
    text = (upstream / "platforms/3ds/zone_main.c").read_text(encoding="utf-8").replace("\r\n", "\n")
    if '#include "fox_core.h"' not in text:
        text = apply.zone(text)
    if text.count('"!squad panel lean"') != 1 or "#define MATES 18" not in text:
        raise SystemExit("The Hub overlay is not applied as expected")
    parts = [
        HEAD,
        piece(text, "struct mate {", "static int gb_read("),
        piece(text, "static const char *const g_jobs[] = {", "\nstatic const char *job_name("),
        piece(text, "/* the camp, as the panel says it */", "\n/*\n * !help's topics"),
        piece(text, "enum { XS_CALL,", "#define XQ_LINES 8"),
        piece(text, "#define XQ_LINES 8", "/*\n * A command whose answer is text to read"),
        piece(text, "/* each frame: the next command, when the last went a moment ago */", "/* a line of a topic asked for"),
        piece(text, "/* 1 when text is the panel's, read and not to be shown */", "/*\n * Co-op: friends visiting this world"),
        TESTS,
    ]
    return "\n".join(parts)


def main(upstream):
    code = source(upstream)
    with tempfile.TemporaryDirectory(prefix="xifo-panel-") as folder:
        temp = Path(folder)
        (temp / "test.c").write_text(code, encoding="utf-8")
        if os.name == "nt":
            from test_client import compiler_env
            env = compiler_env()
            command = [shutil.which("cl.exe", path=env["PATH"]), "/nologo", "/std:c11", "/utf-8", "/W3", "/WX",
                       "/D_CRT_SECURE_NO_WARNINGS", "test.c", "/Fe:check.exe"]
            exe = temp / "check.exe"
        else:
            env = os.environ.copy()
            command = [env.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "test.c", "-o", "check"]
            exe = temp / "check"
        subprocess.run(command, cwd=temp, env=env, check=True)
        subprocess.run([exe], cwd=temp, timeout=30, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tests/test_panel.py <upstream>")
    main(Path(sys.argv[1]))
