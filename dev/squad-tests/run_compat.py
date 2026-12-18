"""The kit and the server across versions (alliances, 2026-12-14): players update the kit and the server apart, so an older
kit meets this server and this kit meets an older server. For every release given, this runs

  Gambits editor  (dev/gambits-v2-squad/test_gambits_compat.lua)
    release kit + this server         this kit + release server (its Stock starters against the release kit's)
  Squads menu     (dev/squad-tests/test_squad_compat.lua, lines from dev/squad-tests/compat_server_lines.lua)
    release kit + this server's lines this kit + release server's lines

plus this kit with this server as a baseline, the same with alliances switched off on this server, a compile check of every add-on Lua file
(test_kit_lua_compiles.lua), the alliance panel's own test (test_squad_alliance_ui.lua), the plans menu's tests and (servermenu
1.88; 1.82g) every screen of the plans menu in every state with the strict ImGui watcher (test_imstrict.lua, test_alliance_screens.lua). The release sources are read with `git archive` into a temporary folder;
nothing in either checkout is changed.

  python run_compat.py --server <server checkout> [--releases v0.4.26,v0.4.25]
                       [--luajit <luajit.exe> | --luarun <luarun.py> --dll <libluajit.dll>] [--work <folder>] [-v]

--server: the server checkout to test (its working tree); the release tags are read from its repository and from this
kit's. Lua: luajit on PATH, or LuaJIT through ctypes (luarun.py + the DLL). Exit code 0 when every run passed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.normpath(os.path.join(HERE, '..', '..'))
KIT_PARTS = ['addons-src/Gambits', 'addons-src/servermenu']
SERVER_PARTS = ['modules/custom', 'scripts/globals/gambits.lua', 'scripts/enum', 'sql/item_equipment.sql', 'sql/item_basic.sql']


def fwd(p):
    return p.replace('\\', '/')


def extract(repo, ref, parts, dest):
    os.makedirs(dest, exist_ok=True)
    archive = subprocess.run(['git', '-C', repo, 'archive', '--format=tar', ref] + parts, capture_output=True, check=True).stdout
    tar = os.path.join(dest, '_src.tar')
    with open(tar, 'wb') as f:
        f.write(archive)
    import tarfile
    with tarfile.open(tar) as t:
        t.extractall(dest)
    os.remove(tar)
    return dest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--server', required=True)
    ap.add_argument('--releases', default='v0.4.26,v0.4.25')
    ap.add_argument('--luajit')
    ap.add_argument('--luarun')
    ap.add_argument('--dll')
    ap.add_argument('--work')
    ap.add_argument('-v', '--verbose', action='store_true')
    a = ap.parse_args()
    if a.luarun and a.dll:
        lua = [sys.executable, '-I', a.luarun, a.dll]
    else:
        lua = [a.luajit or 'luajit']
    server = fwd(os.path.abspath(a.server))
    work = a.work or tempfile.mkdtemp(prefix='xifo-compat-')
    os.makedirs(work, exist_ok=True)
    work = fwd(os.path.abspath(work))
    kit_gambits, kit_menu = fwd(os.path.join(KIT, 'addons-src', 'Gambits')), fwd(os.path.join(KIT, 'addons-src', 'servermenu'))
    gtest = fwd(os.path.join(KIT, 'dev', 'gambits-v2-squad', 'test_gambits_compat.lua'))
    mtest = fwd(os.path.join(KIT, 'dev', 'squad-tests', 'test_squad_compat.lua'))
    lines = fwd(os.path.join(KIT, 'dev', 'squad-tests', 'compat_server_lines.lua'))
    results = []

    def run(label, args, must=True, cwd=KIT):
        p = subprocess.run(lua + args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        out = p.stdout + p.stderr
        tail = [l for l in out.splitlines() if l.startswith('FAIL') or l.startswith('LUA ERROR') or ' passed, ' in l]
        ok = p.returncode == 0 and 'LUA ERROR' not in out
        if must:
            results.append((label, ok, tail[-1] if tail else '(no summary)'))
        if a.verbose or not ok:
            print('---- ' + label)
            print('\n'.join(l for l in out.splitlines() if not l.startswith('[squad]')))
        return ok

    def fresh(name):
        d = os.path.join(work, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        return fwd(d)

    # (fix round 6) every Lua file of the add-ons compiles (a file that does not is not loaded in the game at all), and
    # the alliance panel's own test runs with the rest
    listed = work + '/kit-lua-files.txt'
    with open(listed, 'w', encoding='utf-8') as f:
        for base, _, names in os.walk(os.path.join(KIT, 'addons-src')):
            for name in sorted(names):
                if name.endswith('.lua'):
                    f.write(fwd(os.path.join(base, name)) + '\n')
    run('Kit: every add-on Lua file compiles', [fwd(os.path.join(HERE, 'test_kit_lua_compiles.lua')), fwd(KIT), listed])
    run('Menu: the alliance panel (test_squad_alliance_ui.lua)', ['test_squad_alliance_ui.lua'], cwd=HERE)
    # (servermenu 1.82b) the new menu's core: plans1, tabs, parts, the line reader, the send helpers, the stand-in server
    run('Menu: the plans menu core (test_squad_plan_ui.lua)', ['test_squad_plan_ui.lua'], cwd=HERE)
    # (servermenu 1.82e) Plan > Defaults, Tactics, Marks, Camp: the rows editor, greying from the catalogue, the commands
    run('Menu: the plan parts Defaults, Tactics, Marks, Camp (test_squad_plan_parts.lua)', ['test_squad_plan_parts.lua'], cwd=HERE)
    # (servermenu 1.82g) the other builders' parts: the plan bar and orders bar, Members and Roles, the Squad and Friends tabs
    run('Menu: the plan bar, plan list, Check and orders bar (test_squad_plan_bar_ui.lua)', ['test_squad_plan_bar_ui.lua'], cwd=HERE)
    run('Menu: Plan > Members and Roles (test_squad_plan_members.lua)', ['test_squad_plan_members.lua'], cwd=HERE)
    run('Menu: the Squad and Friends tabs (test_squad_plan_tabs.lua)', ['test_squad_plan_tabs.lua'], cwd=HERE)
    # (servermenu 1.82g) the real menu against this server's real Lua (plan_real_server.lua): screens and every command taken
    run('Menu: the plans menu against this server (test_squad_plan_real.lua)', ['test_squad_plan_real.lua', server], cwd=HERE)
    # (servermenu 1.82h) the review fixes, one check each
    run('Menu: the plans menu review fixes (test_squad_plan_fixes.lua)', ['test_squad_plan_fixes.lua'], cwd=HERE)
    # (servermenu 1.83a) the look of the mockup (tabs, dropdowns, pop-outs), the Squad table, and the shell fixes
    run('Menu: the plans menu look and shell (test_squad_plan_style.lua)', ['test_squad_plan_style.lua'], cwd=HERE)
    run('Menu: the plans menu\'s widths, cells and size limits (test_squad_plan_width.lua)', ['test_squad_plan_width.lua'], cwd=HERE)
    run('Menu: the same widths with this server\'s own lines (test_squad_plan_width.lua <server>)', ['test_squad_plan_width.lua', server], cwd=HERE)
    # (first open) from entering the game to the Squad tab's rows: commands, packets, the held list
    run('Menu: the first open (test_squad_first_open.lua)', ['test_squad_first_open.lua'], cwd=HERE)
    # (servermenu 1.83e) every line the menu sends in five minutes of each situation, counted; without plans1 beside the release
    run('Menu: the traffic of each situation (test_squad_traffic.lua)', ['test_squad_traffic.lua'], cwd=HERE)
    # (servermenu 1.88; 1.82g the plans menu) the strict ImGui watcher itself, and every screen of the plans menu in every state
    # with it: the states' lines said by this server's own Lua (plan_real_server.lua), the self-check's recorded ones compared
    run('Menu: the strict ImGui watcher (test_imstrict.lua)', ['test_imstrict.lua'], cwd=HERE)
    states = work + '/plan-states.txt'
    real = fwd(os.path.join(HERE, 'plan_real_server.lua'))
    run('lines: this server, the plans menu in every state', [real, server, states, 'states'], cwd=HERE)
    run('Menu: every screen of the plans menu in every state, strict, the self-check, and the limits (test_alliance_screens.lua)',
        ['test_alliance_screens.lua', states], cwd=HERE)
    # the self-check's recorded lines (addons-src/servermenu/squadcheck_states.lua) are this server's: made again and compared
    shipped = os.path.join(KIT, 'addons-src', 'servermenu', 'squadcheck_states.lua')
    fresh_states = work + '/squadcheck_states.lua'
    if run('lines: the self-check\'s recorded states, made again', [real, server, fresh_states, 'lua'], must=False, cwd=HERE):
        with open(shipped, 'rb') as f1, open(fresh_states, 'rb') as f2:
            same = f1.read().replace(b'\r\n', b'\n') == f2.read().replace(b'\r\n', b'\n')
        results.append(('Self-check: squadcheck_states.lua is what this server says', same,
                        'same' if same else 'stale: run plan_real_server.lua <server> addons-src/servermenu/squadcheck_states.lua lua'))

    # this server's lines and a baseline
    plan_new, panel_new = work + '/plan-new.txt', work + '/panel-new.txt'
    run('lines: this server (plan)', [lines, server, 'plan', plan_new])
    run('lines: this server (panel)', [lines, server, 'panel', panel_new, plan_new])
    run('Gambits: this kit + this server', [gtest, server, kit_gambits, fresh('w-new')])
    run('Menu: this kit + this server', [mtest, kit_menu, panel_new, plan_new])
    # (2026-12-14) this server with alliances switched off (SQUAD_ALLIANCES 0): the kit must show and send no alliance control
    panel_off = work + '/panel-off.txt'
    run('lines: this server, alliances off (panel)', [lines, server, 'panel-off', panel_off])
    run('Gambits: this kit + this server, alliances off', [gtest, server, kit_gambits, fresh('w-off'), '-', '-', 'alliances-off'])
    run('Menu: this kit + this server, alliances off', [mtest, kit_menu, panel_off, '-'])
    releases = [r.strip() for r in a.releases.split(',') if r.strip()]
    for rel in releases:
        kit_old = fwd(extract(KIT, rel, KIT_PARTS, os.path.join(work, 'kit-' + rel)))
        srv_old = fwd(extract(server, rel, SERVER_PARTS, os.path.join(work, 'srv-' + rel)))
        # (2026-12-17) from v0.4.30 on some enum files are made by the build and are not in the tag: taken from this server
        enums = os.path.join(server, 'scripts', 'enum')
        for name in os.listdir(enums):
            there = os.path.join(srv_old, 'scripts', 'enum', name)
            if name.endswith('.codegen.lua') and not os.path.exists(there) and not os.path.exists(there.replace('.codegen', '')):
                shutil.copy2(os.path.join(enums, name), there)
        g_old, m_old = kit_old + '/addons-src/Gambits', kit_old + '/addons-src/servermenu'
        stock = work + '/stock-' + rel + '.txt'
        panel_old = work + '/panel-' + rel + '.txt'
        run('lines: server ' + rel + ' (panel)', [lines, srv_old, 'panel', panel_old])
        run('Gambits: kit %s + server %s (its own release; Stock starters written)' % (rel, rel),
            [gtest, srv_old, g_old, fresh('w-same-' + rel), '-', 'dump:' + stock])
        run('Gambits: kit %s + this server' % rel, [gtest, server, g_old, fresh('w-oldkit-' + rel), kit_gambits])
        run('Gambits: this kit + server %s (Stock starters = kit %s\'s)' % (rel, rel),
            [gtest, srv_old, kit_gambits, fresh('w-oldsrv-' + rel), '-', 'compare:' + stock])
        run('Menu: kit %s + this server' % rel, [mtest, m_old, panel_new, plan_new])
        # (2026-12-15) the release's kit with alliances switched off on this server: what a player who never turns them on gets
        run('Gambits: kit %s + this server, alliances off' % rel,
            [gtest, server, g_old, fresh('w-oldkit-off-' + rel), kit_gambits, '-', 'alliances-off'])
        run('Menu: kit %s + this server, alliances off' % rel, [mtest, m_old, panel_off, '-'])
        run('Menu: this kit + server %s' % rel, [mtest, kit_menu, panel_old, '-'])
        if rel == releases[0]:
            # (servermenu 1.82b) without plans1 this kit's Squad, Bots, Dualbox and Auto tabs are the release's: drawn frame by
            # frame beside the release's file, every button and list compared (this server's panel, alliances off)
            run('Menu: off = release %s, frame by frame (test_squad_menu_off_release.lua)' % rel,
                ['test_squad_menu_off_release.lua', m_old, panel_off], cwd=HERE)
    print()
    width = max(len(r[0]) for r in results)
    for label, ok, tail in results:
        print('%s  %s  %s' % ('ok  ' if ok else 'FAIL', label.ljust(width), tail))
    bad = sum(1 for r in results if not r[1])
    print('\n%d runs, %d failed (work folder %s)' % (len(results), bad, work))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
