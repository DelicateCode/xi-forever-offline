"""Exercise the native touch page with isolated system chat and controller events."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HARNESS = r'''
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdint.h>

typedef uint32_t u32;
typedef uint64_t u64;
#define MATES 18
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define XQ_LINES 8
#define XQ_GAP_MS 1000
#define XI_ENTITIES 2
#define UI_W 320
#define UI_H 240
#define UI_GOLD 0xFFD870FFu
#define UI_WHITE 0xFFFFFFFFu
#define UI_BOTTOM 1
#define MAIN_TOP 1
#define MAIN_XGAMBIT 4
#define CMD_XGAMBIT 26
#define KEY_A 1
#define KEY_B 2
#define KEY_Y 4
#define PAGE_ROWS 8
#define LIST_Y 30
#define ROW_H 22
struct xi_chat { int kind;char name[16]; char text[152]; };
static struct {int self_index;struct {char name[16];} entity[2];} g_zone;
static int g_cmd_page,g_cmd,g_main=MAIN_XGAMBIT,g_main_at,g_main_top;
static u32 g_xq_first,g_xq_end;
static u64 now=500000;
static int commands,pixels,labels;
static FILE *trace_file;
static char last[64];

static u64 osGetTime(void){return now;}
static int job_of(const char *s){
    for (const char *p="WAR MNK WHM BLM RDM THF PLD BRD"; *p; p+=4) {
        if(!strncmp(s,p,3))return 1;
        if(!p[3])break;
    }
    return 0;
}
static void xq_send(const char *fmt, ...){
    va_list ap;
    va_start(ap,fmt);
    int n=vsnprintf(last,sizeof(last),fmt,ap);
    va_end(ap);
    assert(n>0 && n<64);
    commands++;
}
static void xq_ask(const char *title,int back,const char *fmt,...){
    va_list ap;
    assert(title && back==MAIN_XGAMBIT);
    va_start(ap,fmt);
    int n=vsnprintf(last,sizeof(last),fmt,ap);
    va_end(ap);
    assert(n>0 && n<64);
    commands++;
}
static void ui_screen(int n){assert(n==UI_BOTTOM);}
static void ui_clear(void){}
static void ui_show(int on){assert(on);}
static void ui_fill(int x,int y,int xx,int yy,u32 rgba){
    assert(x>=0 && xx>=x && xx<=320 && y>=0 && yy>=y && yy<=240 && rgba);
    pixels++;
    if(trace_file)fprintf(trace_file,"F %08x %d %d %d %d\n",rgba,x,y,xx-x,yy-y);
}
static void pol_gradient(int x,int y,int xx,int yy,u32 top,u32 low){
    assert(low);
    for(int row=y; row<yy; row+=4){
        u32 c=255;
        for(int shift=8; shift<32; shift+=8){
            int from=(top>>shift)&255,to=(low>>shift)&255;
            c|=(u32)(from + (to-from)*(row-y)/(float)(yy-y))<<shift;
        }
        ui_fill(x,row,xx,(row+4<yy?row+4:yy),c);
    }
}
static void ui_hand(int x,int y,int h){
    assert(x>=0 && y+h<=240);
    if(trace_file)for(int j=-4; j<=4; j++)
        ui_fill(x-11,y+h/2+j,x-2*abs(j),y+h/2+j+1,UI_GOLD);
}
static float ui_small_width(const char *s){return (float)strlen(s)*6.0f;}
static void fit_small(char *s,size_t cap,float w){
    assert(w>0 && strlen(s)<cap);
    if(ui_small_width(s)>w)s[(int)(w/6)]=0;
}
static void ui_print_small(double x,double y,const char *s,u32 color){
    assert(x>=0 && x+ui_small_width(s)<=320 && y>=0 && y<=227 && color);
    labels++;
    if(trace_file&&s[0])fprintf(trace_file,"T %08x %d %d %s\n",color,(int)x,(int)y,s);
}
static void ui_print(double x,double y,const char *s,u32 c){
    if(trace_file)fprintf(trace_file,"H %08x %d %d %s\n",c,(int)x,(int)y,s);
    else ui_print_small(x,y,s,c);
}
static int wrap(const char *s,int w,int *start,int *len,int max){
    size_t i=0,count=0;
    while(s[i]&&count<(size_t)max){
        start[count]=(int)i;int n=(int)strlen(s+i);
        len[count]=n>w/6?w/6:n;
        i+=len[count++];
    }
    return (int)count;
}
static void show_main(void){}
static void page_enter(int page){g_main=page;}
static void page_leave(void){}
static int page_row_at(int x,int y,int n,int top){
    int i=(y-34)/22;
    if(x<8||x>=312||y<34||i>=8||i+top>=n)return -1;
    return i+top;
}
#include "fox_window.inc"
#include "fox_gambits.inc"
#ifdef GB_RENDER
#include <math.h>
#define CMD_W 146
#define CMD_XSQUAD 0
static const char *const g_cmd_name[]={"Squad","Camp","Help","Orders","Gambits"};
static void pol_frame(int x,int y,int w,int h){
    ui_fill(x,y,x+w,y+1,0x8CB4ECFFu);
    ui_fill(x,y+h-1,x+w,y+h,0x8CB4ECFFu);
    ui_fill(x,y,x+1,y+h,0x8CB4ECFFu);
    ui_fill(x+w-1,y,x+w,y+h,0x8CB4ECFFu);
}
#include "fox_crystal.inc"
static void capture(const char *name) {
    trace_file=fopen(name,"wb");assert(trace_file);
    gb_draw();
    fclose(trace_file);trace_file=NULL;
}
#endif

static int recv_line(int kind,const char *name,const char *line){
    struct xi_chat c={0};
    c.kind=kind;
    snprintf(c.name,sizeof(c.name),"%s",name);
    snprintf(c.text,sizeof(c.text),"%s",line);
    int before=commands, seen=gb_read(&c);
    assert(commands==before);
    return seen;
}
static void packet(const char *fields){
    char line[148];
    snprintf(line,sizeof(line),"GSQ|%u|%s",gb.request,fields);
    assert(recv_line(29,"Player",line));
}
static void choose(int i){
    assert(i<gb_rows() && i>=0);
    g_main_at=i;
    gb_draw();
    gb_pad(KEY_A);
    gb_draw();
}
static void mates(void){
    gb_open();
    assert(gb.page==GB_PENDING);
    assert(!recv_line(29,"Other","GSQ|1|end|0"));
    assert(!recv_line(0,"Player","GSQ|1|end|0"));
    assert(!recv_line(29,"Player","GSQ|0|end|0"));
    packet("mate|1|19|Alice|WHM|32|BLM|17|1|16");
    packet("mate|18|27|Emma|WAR|28|-|-1|0|-");
    packet("end|2");
    assert(gb.page==GB_TEAM && gb.members==2);
    gb_touch(54,45);
    assert(gb.page==GB_MEMBER && gb.member==0);
}
static void catalog(void){
    choose(0);
    assert(strstr(last,"!gsq list ")==last&&strstr(last," WHM"));
    packet("set|17|WHM|2|o|4|id123|Party heal");
    packet("end|1");
    assert(gb.page==GB_SETS && gb.sets==3);
    choose(2);
    assert(gb.page==GB_SET);
}
int main(void){
    strcpy(g_zone.entity[0].name,"Player");
#ifdef GB_RENDER
    trace_file=fopen("XIFO-Hub-menu.trace","wb");assert(trace_file);
    ui_fill(0,0,320,240,0x0A1530FFu);
    ui_print(12,5,"Forever Offline",UI_GOLD);
    ui_print(216,5,"THF75/NIN37",UI_WHITE);
    for(int i=0;i<5;i++)fox_tile(10+(i%2)*154,32+(i/2)*60,i,i==4);
    fox_scroll(164,152);
    ui_print_small(12,218,"A: open  L/R: page  Y: put on a tab",0xB1C2D4FFu);
    fclose(trace_file);trace_file=NULL;
    gb_open();
    packet("mate|1|19|Alice|WHM|32|BLM|17|1|16");
    packet("mate|2|20|Solene|PLD|31|WAR|4|1|15");
    packet("mate|3|21|Dusk|BRD|31|WHM|1|1|15");
    packet("mate|4|22|Rowan|MNK|29|WAR|0|1|14");
    packet("mate|5|23|Celyn|RDM|30|BLM|0|1|15");
    packet("mate|6|24|Clove|THF|28|MNK|2|0|14");
    packet("mate|7|25|Wynn|WAR|30|MNK|1|0|15");
    packet("end|7");
    capture("XIFO-Gambits-roster.trace");
    choose(0);capture("XIFO-Gambits-tactics.trace");
#endif
    mates();
    catalog();
    choose(2);
    packet("hdr|17|WHM|o|4|id123|Party heal");
    packet("rule|1|1/2|1,PARTY,HP_LT,35,,,s,");
    packet("rule|1|2/2|CURE,0");
    packet("rule|2|1/1|?");
    packet("end|2");
    assert(gb.page==GB_RULES&&strstr(gb.list[0].left,"CURE"));
    gb_pad(KEY_B);
    choose(3);
    packet("chk|2|Level too low");
    packet("end|1|32|BLM|16");
    assert(gb.page==GB_CHECK && strstr(gb.list[0].left,"Level too low"));
    gb_pad(KEY_B);
    int before=commands;
    choose(0);choose(0);
    assert(commands==before && gb.page==GB_SET);
    choose(0);choose(1);
    assert(!strcmp(last,"!squad ruleset 1 17"));
    mates();
    choose(1);choose(5);choose(1);
    assert(strstr(last,"!gsq prs ")==last&&strstr(last," 1 5"));
    packet("pr|1|Alice|WHM|32|5|MC|1|5");
    packet("end|1");
    assert(gb.page==GB_STATUS&&strstr(gb.message,"confirmed"));
    mates();choose(2);
    assert(!strcmp(last,"!squad plan ui members"));
    assert(!recv_line(6,"Other","squadpanel:almbs|1"));
    assert(!recv_line(0,"Player","squadpanel:almbs|1"));
    assert(recv_line(6,"Player","squadpanel:almbs|1"));
    assert(recv_line(6,"Player","squadpanel:almb|1|1|Alice|m|19|out|WHM|32|BLM|16|17|3|4|-|50|j|safe|H/C|-|-|out"));
    assert(recv_line(6,"Player","squadpanel:alok|members|1"));
    assert(gb.page==GB_PLAN&&!strcmp(gb.plan[1],"far")&&!strcmp(gb.plan[2],"ranged"));
#ifdef GB_RENDER
    g_main_at=1;
    capture("XIFO-Gambits-plan.trace");
#endif
    choose(1);choose(4);
    before=commands;
    gb_touch(65,62);
    assert(commands==before);
    gb_touch(65,62);
    assert(!strcmp(last,"!squad plan member Alice range close"));
    assert(recv_line(6,"Player","squadpanel:alok|member|1"));
    assert(gb.page==GB_STATUS);
    mates();choose(3);
    packet("rst|1:1:0:2:Bob;2:7:1;3:20");
    packet("end|1|17|3|1");
    assert(gb.page==GB_LIVE&&gb.n==3&&strstr(gb.list[1].left,"Condition"));
    mates();choose(0);packet("set|5|WAR|3|o|1|x|Wrong job");
    assert(gb.page==GB_STATUS);
    gb_open();packet("mate|1|1|Name;bad|WAR|3|-|0|1|-");
    assert(gb.page==GB_STATUS&&gb.members==0);
    gb_open();packet("mate|1|1|Alice|WAR|3|-|0|1|-");packet("end|2");
    assert(gb.page==GB_STATUS&&gb.members==0);
    mates();catalog();choose(2);packet("rule|1|2/3|bad");
    assert(gb.page==GB_STATUS);
    mates();choose(1);choose(3);now+=120001;before=commands;choose(1);
    assert(commands==before&&gb.page==GB_STATUS);
    gb_open();now+=22000;gb_tick();assert(gb.page==GB_STATUS);
    gb_open();
    for (int k=1;k<=18;k++){
        char line[124];snprintf(line,sizeof(line),"mate|%d|%d|Alice|WAR|35|-|0|1|-",k,k+100);
        packet(line);
    }
    packet("end|18");assert(gb.members==18&&gb_rows()==19);
    gb_touch(196,223);gb_draw();assert(g_main_top==8);
    gb_touch(196,223);gb_draw();assert(g_main_top==16);
    gb_touch(122,223);gb_draw();assert(g_main_top==8);
    gb_touch(11,223);assert(g_main==MAIN_TOP && g_cmd==CMD_XGAMBIT && !gb.members);
    assert(pixels>0 && labels>0);
    printf("PASS Gambits: 18 slots, GSQ, plans, live rules, confirmation, spoof and timeout checks; %d draw calls\n",pixels+labels);
    return 0;
}
'''


DRAW = r'''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$scale = 3
$small = [System.Drawing.Font]::new('Consolas',10.7*$scale,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$big = [System.Drawing.Font]::new('Segoe UI',13*$scale,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
foreach($file in Get-ChildItem -File -Filter 'XIFO-*.trace') {
    $image = [System.Drawing.Bitmap]::new(320*$scale,240*$scale)
    $g = [System.Drawing.Graphics]::FromImage($image)
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    foreach ($line in [System.IO.File]::ReadAllLines($file.FullName)) {
        $fields = $line -split ' ',5
        $rgba = $fields[1]
        $brush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(
            [Convert]::ToInt32($rgba.Substring(6,2),16),[Convert]::ToInt32($rgba.Substring(0,2),16),
            [Convert]::ToInt32($rgba.Substring(2,2),16),[Convert]::ToInt32($rgba.Substring(4,2),16)))
        $x = [int]$fields[2] * $scale
        $y = [int]$fields[3] * $scale
        if ($fields[0] -eq 'F') {
            $size = $fields[4].Split(' ')
            $g.FillRectangle($brush, $x, $y, [int]$size[0]*$scale, [int]$size[1]*$scale)
        } else {
            $font = if ($fields[0] -eq 'H') { $big } else { $small }
            $g.DrawString($fields[4],$font,$brush,[float]$x,[float]$y,[System.Drawing.StringFormat]::GenericTypographic)
        }
        $brush.Dispose()
    }
    $image.Save((Join-Path $env:GB_PREVIEWS ($file.BaseName + '.png')),[System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose()
    $image.Dispose()
}
$small.Dispose()
$big.Dispose()
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("upstream", nargs="?", type=Path)
    parser.add_argument("--screens", type=Path,
                        help="Draw synthetic menu previews on a Windows host")
    options = parser.parse_args()
    source = Path(__file__).resolve().parent.parent
    if options.upstream:
        sys.path.insert(0, str(source))
        import apply
        import gambits
        path = options.upstream / "platforms/3ds/zone_main.c"
        text = path.read_text(encoding="utf-8")
        if '#include "fox_gambits.inc"' not in text:
            text = apply.zone(text)
        if '#include "fox_gambits.inc"' not in text:
            text = gambits.customize(text)
        assert text.count('#include "fox_gambits.inc"') == 1
        assert 'MAIN_XCOOP, MAIN_XGAMBIT' in text
    with tempfile.TemporaryDirectory(prefix="xifo-gambits-") as folder:
        temp = Path(folder)
        (temp / "test.c").write_text(HARNESS, encoding="utf-8")
        if os.name == "nt":
            from test_client import compiler_env
            env = compiler_env()
            command = [shutil.which("cl.exe", path=env["PATH"]), "/nologo",
                       "/std:c11", "/utf-8", "/W3", "/WX", "/D_CRT_SECURE_NO_WARNINGS",
                       f"/I{source}", "test.c", "/Fe:check.exe"]
            if options.screens:
                command.insert(1, "/DGB_RENDER")
            exe = temp / "check.exe"
        else:
            if options.screens:
                raise SystemExit("Optional host rendering needs Windows.")
            env = os.environ.copy()
            command = [env.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra",
                       "-Werror", f"-I{source}", "test.c", "-o", "check"]
            exe = temp / "check"
        subprocess.run(command, cwd=temp, env=env, check=True)
        subprocess.run([exe], cwd=temp, timeout=30, check=True)
        if options.screens:
            options.screens.mkdir(parents=True, exist_ok=True)
            env["GB_PREVIEWS"] = str(options.screens.resolve())
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                            "-Command", DRAW], cwd=temp, env=env, check=True)


if __name__ == "__main__":
    main()
