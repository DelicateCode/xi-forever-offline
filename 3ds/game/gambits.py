"""Attach the Gambits touch page to the reviewed XIFO menu and chat loop."""


def customize(s):
    """Run after the Orders and 18-slot Squad patches in apply.py."""
    def swap(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError(f"Unexpected Gambits patch location: {old!r}")
        s = s.replace(old, new)

    # Preserve the numbers of existing pinned commands on the SD card.
    swap("\tCMD_XCOOP,\n\tCMDS", "\tCMD_XCOOP,\n\tCMD_XGAMBIT,\n\tCMDS")
    swap('"Orders",\n};\n#define CMD_COLS',
         '"Orders", "Gambits",\n};\n#define CMD_COLS')
    swap('"Help",   "Orders",', '"Help",   "Orders", "Gambit",')
    swap("\tMAIN_XTEXT, /* one topic", "\tMAIN_XGAMBIT,\n\tMAIN_XTEXT, /* one topic")
    swap("MAIN_XCOOP };\n\n\t\txifo_open(", "MAIN_XCOOP, MAIN_XGAMBIT };\n\n\t\txifo_open(")
    swap("static int panel_line(const char *text);",
         "static int gb_read(const struct xi_chat *c);\n"
         "static void gb_tick(void);\nstatic int panel_line(const char *text);")
    swap("\t\t/* the server says the panel's lines in our own name */",
         "\t\tif (gb_read(c))\n\t\t\tcontinue;\n"
         "\t\t/* the server says the panel's lines in our own name */")
    swap("\txifo_tick();", "\txifo_tick();\n\tgb_tick();")
    swap('#include "fox_orders.inc"',
         '#include "fox_orders.inc"\n#include "fox_gambits.inc"')
    swap("\tcase MAIN_XSQUAD:\n\t\treturn g_npm + XS_ROWS;",
         "\tcase MAIN_XGAMBIT:\n\t\treturn gb_rows();\n"
         "\tcase MAIN_XSQUAD:\n\t\treturn g_npm + XS_ROWS;")
    swap('\tif (g_main == MAIN_XSQUAD) {\n\t\tfor (int k = 0; k < g_npm; ++k)',
         '\tif (g_main == MAIN_XGAMBIT) {\n\t\tgb_draw();\n\t\treturn;\n\t}\n'
         '\tif (g_main == MAIN_XSQUAD) {\n\t\tfor (int k = 0; k < g_npm; ++k)')
    swap("\tif (page != MAIN_XCOOP && page != MAIN_XHELP) {",
         "\tif (page == MAIN_XGAMBIT) {\n\t\tgb_open();\n"
         "\t} else if (page != MAIN_XCOOP && page != MAIN_XHELP) {")
    swap("static void xifo_pad(u32 down)\n{\n\tchar item[40];",
         "static void xifo_pad(u32 down)\n{\n\tchar item[40];\n\n"
         "\tif (g_main == MAIN_XGAMBIT) {\n\t\tgb_pad(down);\n\t\treturn;\n\t}")
    swap("\t} else if (g_main == MAIN_TOP) {\n\t\tcmd_touch(px, py);",
         "\t} else if (g_main == MAIN_XGAMBIT) {\n\t\tgb_touch(px, py);\n"
         "\t\tshow_main();\n\t} else if (g_main == MAIN_TOP) {\n\t\tcmd_touch(px, py);")
    swap("\tg_xq_first = g_xq_end;\n\tg_npm = 0;",
         "\tgb_clear();\n\tg_xq_first = g_xq_end;\n\tg_npm = 0;")
    return s
