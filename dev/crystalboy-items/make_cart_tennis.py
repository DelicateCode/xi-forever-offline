"""Generate the two 32 px Rally Recollection game icons with Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
COLORS = {
    "o": "#141332", "b": "#423277", "n": "#2551a3", "v": "#7373e8",
    "y": "#fddd55", "g": "#efff54", "t": "#2acb99", "w": "#fff9df",
    "r": "#ff385b", "d": "#a4105a", "p": "#ff9190", "h": "#ffee9e",
    "s": "#c7acdb", "a": "#fffffd", "l": "#a7ecff", "c": "#73ffec"
}

def cartridge():
    im = Image.new('RGBA',(32,32))
    ink = ImageDraw.Draw(im)
    box = lambda x,y,w,h,col: ink.rectangle((x,y,x+w-1,y+h-1),fill=col)
    # A ridged turquoise case with a pair of gold shoulders.
    for x,y,w,h,c in (
        (5,6,23,24,'#111023'), (6,4,21,26,'#111023'), (7,3,18,2,'#111023'),
        (6,6,20,22,'#0f425b'), (7,4,18,23,'#39cabc'), (7,4,17,1,'#c5fff5'),
        (6,7,1,19,'#8bffdc'), (25,7,1,20,'#08718a'), (7,27,18,1,'#19828d'),
        (9,5,14,3,'#0e6375'), (10,5,12,2,'#178a96'), (10,7,12,1,'#94f8df'),
        (8,9,16,14,'#122147'), (8,23,16,3,'#147889'), (9,23,14,1,'#60e0c8'),
        (12,25,8,1,'#81f7d2'), (14,26,4,1,'#81f7d2')):
        box(x,y,w,h,c)
    for x in (6,24):
        for j in range(4):
            box(x,7+2*j,2,1,'#176989')
            box(x,8+2*j,2,1,'#8fefd7')
    for x in (7,24):
        box(x,5,1,2,'#fff8a6')
    for x in range(11,22,2):
        box(x,5,1,2,'#ffcf52')
    # The band, pom, strings and lemon ball stay distinct at native size.
    art = [
        "nbbrrrnnnngggn",
        "nbrprrdnngawgg",
        "nlbrrdnvngggyn",
        "nbwbdbbwbnnyyn",
        "vlpwwwwpvbrrrb",
        "vwwwwwwwwrwlwr",
        "rrrrhhrrrblwlr",
        "swwwwwwwsrlwlr",
        "wwoowwoowbrrrb",
        "wpwwrdwwpshybt",
        "tswwddwwshyctt",
        "ttsswwssyctttt",
    ]
    for y,row in enumerate(art):
        assert len(row)==14
        for x,k in enumerate(row):
            box(9+x,10+y,1,1,COLORS[k])
    return im

if __name__=='__main__':
    for folder in ('assets/crystalboy','dev/armory/static/cb'):
        out=ROOT/folder/'cart_tennis.png'
        out.parent.mkdir(parents=True,exist_ok=True)
        cartridge().save(out,optimize=True)
