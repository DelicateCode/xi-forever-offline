"""Offline /check regression. Needs a server source checkout, LuaJIT 2 and a C++17 compiler.

Run with XIFO_TEST_SERVER set and, on Linux, XIFO_TEST_LUAJIT pointing to the shared library.
No server, game client, SQL or network is started.
"""
from pathlib import Path
import ctypes as c
import os
import shutil
import subprocess
import tempfile
import unittest


SERVER = os.environ.get("XIFO_TEST_SERVER")


def lua_run(source, library):
    # Keep this isolated from the game's own module loader and saved settings.
    lib = c.CDLL(str(library))

    def api(name, result, *args):
        fn = getattr(lib, name)
        fn.argtypes = args
        fn.restype = result
        return fn

    ptr, number, string = c.c_void_p, c.c_int, c.c_char_p
    vm = api("luaL_newstate", ptr)()
    if not vm:
        raise MemoryError("Lua state unavailable")
    try:
        api("luaL_openlibs", None, ptr)(vm)
        status = api("luaL_loadstring", number, ptr, string)(vm, source.encode())
        if not status:
            status = api("lua_pcall", number, ptr, number, number, number)(vm, 0, 1, 0)
        result = api("lua_tolstring", string, ptr, number, ptr)(vm, -1, None).decode()
        if status:
            raise RuntimeError(result)
        return result
    finally:
        api("lua_close", None, ptr)(vm)


def inputs(server, variant):
    # The modules normally register callbacks and hand their tables to native code.
    # Invoke those callbacks here. The output includes all twenty level brackets.
    source = """
xi = { expansion={WOTG=1}, pre=function() return true end, settings={main={}},
       keyItem=setmetatable({}, {__index=function(_, k) return k end}),
       mobMod={}, mod={}, effect={}, region={},
       mobDifficulty={ INCREDIBLY_TOUGH=7, VERY_TOUGH=6, TOUGH=5, EVEN_MATCH=4,
         DECENT_CHALLENGE=3, EASY_PREY=2 } }
local thresholds, level, minimum
function LoadExpDifficultyCurves(t, l, m) thresholds, level, minimum = t, l, m end
function ReloadExperienceData() xi.expDifficultyCurve.loadExpDifficultyCurve() end
function super() end
Module = { new=function(self) return self end, addOverride=function(self, name, f)
    assert(name == 'xi.server.onServerStart')
    f()
end }
package.loaded['modules/module_utils'] = true
package.loaded['modules/custom/lua/era_exp_config'] = {enabled=true}
"""
    def load(path):
        return "\ndo\n" + (server / path).read_text(encoding="utf-8") + "\nend\n"

    source += load("scripts/data/experience_table.lua")
    source += load("scripts/globals/exp_difficulty_curve.lua")
    source += load("scripts/globals/experience_points.lua")
    source += "\nReloadExperienceData()\n"
    if variant in ("custom", "toau"):
        # era_exp.lua ends with a module return, so give it its own scope.
        source += "\n;(function()\n" + load("modules/custom/lua/era_exp.lua") + "end)()\n"
    if variant == "toau":
        source += load("modules/era/lua/globals/toau_experience_points.lua")
    source += """
local out = { level, minimum }
for _, cutoff in ipairs({7,6,5,4,3,2}) do
    local value
    for exp, rank in pairs(thresholds) do if rank==cutoff then value = exp end end
    table.insert(out, assert(value))
end
for diff=-44,15 do
    local row = xi.data.experiencePoints.baseTable[diff]
    assert(#row == 20)
    for i=1,20 do table.insert(out, row[i]) end
end
local function no() return false end
local function zero() return 0 end
local member = {getMod=zero, getStatusEffect=no, hasStatusEffect=no, hasKeyItem=no}
for lv=1,8 do
    local base = xi.data.experiencePoints.baseTable[lv-2][1]
    local mob = {getMainLvl=function() return lv end, getMod=zero, getMobMod=zero}
    local difficulty = 0
    for threshold, rank in pairs(thresholds) do
        if base>=threshold then difficulty=math.max(difficulty,rank) end
    end
    local got = xi.experiencePoints.calculate(member, mob, {baseExp=base, memberLevel=2,
        highestMemberLevel=2, memberTNL=1, highestMemberTNL=1, partySize=1, mobDifficulty=difficulty})
    assert(got.exp>0)
    table.insert(out, got.exp)
end
return table.concat(out, ' ')
"""
    return lua_run(source, os.environ.get("XIFO_TEST_LUAJIT", server / "libluajit_64.dll"))


def native(server, work):
    path = server / "src/map/utils"
    header = (path / "charutils.h").read_text(encoding="utf-8")
    source = (path / "charutils.cpp").read_text(encoding="utf-8")

    def body(name):
        pos = source.index("auto " + name + "(")
        return source[pos:source.index("\n}", pos) + 2] + "\n"

    program = """
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
using uint8 = uint8_t;
using uint16 = uint16_t;
using uint32 = uint32_t;
using int16 = int16_t;
using int32 = int32_t;
namespace xi { enum class Mod { EXP_LVL_MOD }; }
struct CBattleEntity { int level; int GetMLevel() const { return level; } int getMod(xi::Mod) const { return 0; } };
"""
    pos = header.index("enum class EMobDifficulty")
    program += header[pos:header.index("};", pos) + 2]
    program += """
constexpr int ExpTableRowCount = 60;
uint16 g_ExpTable[ExpTableRowCount][20];
std::vector<std::pair<uint16, EMobDifficulty>> ExpToDifficultyTable;
std::pair<uint16, uint8> IncrediblyEasyPreyCheck;
"""
    program += body("GetBaseExp") + body("CheckMob")
    program += r"""
int main() {
    int level, minimum;
    std::cin >> level >> minimum;
    IncrediblyEasyPreyCheck = {level, minimum};
    for (int rank=7; rank>=2; --rank) {
        uint16 value;
        std::cin >> value;
        ExpToDifficultyTable.emplace_back(value, static_cast<EMobDifficulty>(rank));
    }
    for (auto& row : g_ExpTable) for (auto& value : row) std::cin >> value;
    for (int lv=1; lv<=8; ++lv) {
        CBattleEntity mob{lv};
        auto check = CheckMob(2, &mob);
        int gained;
        std::cin >> gained;
        assert(std::cin && gained > 0 && check > EMobDifficulty::TooWeak);
        std::cout << lv << " " << GetBaseExp(2,lv) << " " << int(check) << " " << gained << "\n";
    }
    // Separate failure controls. Zero data or an absent curve makes every low mob Too Weak.
    const auto table = ExpToDifficultyTable;
    ExpToDifficultyTable.clear();
    for (int lv=1; lv<=8; ++lv) {
        CBattleEntity mob{lv};
        assert(CheckMob(2, &mob) == EMobDifficulty::TooWeak);
    }
    ExpToDifficultyTable = table;
    for (auto& row : g_ExpTable) for (auto& value : row) value = 0;
    for (int lv=1; lv<=8; ++lv) {
        CBattleEntity mob{lv};
        assert(CheckMob(2, &mob) == EMobDifficulty::TooWeak);
    }
}
"""
    (work / "check.cpp").write_text(program, encoding="utf-8")
    exe = work / ("check.exe" if os.name == "nt" else "check")
    if shutil.which("cl"):
        command = ["cl", "/nologo", "/EHsc", "/std:c++17", "check.cpp", "/Fe:check.exe"]
    else:
        command = [os.environ.get("CXX", "c++"), "-std=c++17", "check.cpp", "-o", str(exe)]
    subprocess.run(command, cwd=work, check=True)
    return exe


@unittest.skipUnless(SERVER, "set XIFO_TEST_SERVER to a server source checkout")
class CheckCurve(unittest.TestCase):
    def test_level_two_solo_ordinary_monsters(self):
        server = Path(SERVER).resolve()
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder).resolve()
            exe = native(server, work)
            for variant in ("stock", "custom", "toau"):
                with self.subTest(variant=variant):
                    result = subprocess.run([exe], input=inputs(server, variant), text=True, cwd=work,
                                            capture_output=True, check=True, timeout=15)
                    rows = [tuple(map(int, line.split())) for line in result.stdout.splitlines()]
                    self.assertEqual([row[0] for row in rows], list(range(1, 9)))
                    if variant == "toau":
                        self.assertEqual(rows[:3], [(1, 72, 3, 72), (2, 100, 4, 100), (3, 120, 5, 120)])
                    print(variant, "mob level, base, difficulty, unmodified solo award", rows)


if __name__ == "__main__":
    unittest.main()
