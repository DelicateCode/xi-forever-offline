"""Draw launcher frames and labels. Run through valkurm.ps1 to add the actual in-game photos."""
import argparse
import json
import ast
import functools
import math
import random
import runpy
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageColor

S = 4
BG = "#081f29"
PAPER = "#fff6d5"
GOLD = "#ffdb8b"
SEA = "#89ece1"
INK = "#061f2a"


def rgb(col):
    return ImageColor.getrgb(col) if isinstance(col, str) else col


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


@functools.lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(FONTS / (name + ".ttf")), size)


def xy(points):
    return [(round(x*S), round(y*S)) for x, y in points]


class Plate:
    def __init__(self, size, state):
        self.w, self.h = size
        self.img = Image.new("RGBA", (self.w*S, self.h*S))
        self.pen = ImageDraw.Draw(self.img)
        self.lit, self.off = state == "_hover", state == "_off"
        self.gold = "#fff4b6" if self.lit else GOLD

    def line(self, pts, col, width=1):
        self.pen.line(xy(pts), col, max(1, round(width*S)), joint="curve")

    def poly(self, pts, col):
        self.pen.polygon(xy(pts), col)

    def disc(self, x, y, r, fill, edge=None, lw=1):
        self.pen.ellipse(xy([(x-r, y-r), (x+r, y+r)]), fill, edge, max(1, round(lw*S)))

    def star(self, x, y, r, c, n=4):
        self.poly([(x+math.sin(i*math.pi/n)*r*(.28 if i%2 else 1),
                    y-math.cos(i*math.pi/n)*r*(.28 if i%2 else 1)) for i in range(2*n)], c)

    def label(self, text, cx, cy, width, size, face="Cinzel-Bold", col=PAPER, shadow=True):
        for px in range(round(size*S), 5*S, -1):
            f = font(face, px)
            l, t, r, b = f.getbbox(text)
            if r-l <= width*S:
                break
        x, y = round(cx*S - (l+r)/2), round(cy*S - (b+t)/2)
        if shadow:
            self.pen.text((x, y+round(S*1.25)), text, INK, font=f, stroke_width=round(.55*S), stroke_fill=INK)
        self.pen.text((x, y), text, col, font=f)

    def plate(self, hot=False, hero=False, cut=8, small=False):
        w, h = self.w, self.h

        def hull(n):
            a = cut + n*.48
            return [(n, a), (a, n), (w-a, n), (w-n, a), (w-n, h-a), (w-a, h-n),
                    (a, h-n), (n, h-a), (n, a)]

        self.poly(hull(.6), "#041722")
        self.poly(hull(1.5), self.gold if self.lit else "#c4995a")
        self.poly(hull(2.6), "#523e2b")
        self.line(hull(1.7)[:4], "#fff3b2" if self.lit else "#ffe8a9", 1)
        field = Image.new("RGB", self.img.size)
        d = ImageDraw.Draw(field)
        base, top = ("#351e2a", "#8f3d33") if hot else ("#092938", "#1e6570")
        if hero and not hot:
            base, top = "#074855", "#269c99"
        if self.lit:
            base, top = (("#642537", "#d56e48") if hot else ("#0a4d60", "#27a39b"))
            if hero:
                base, top = "#07636d", "#44cbb0"
        for j in range(h*S):
            u = j/(h*S)
            c = mix(base, top, .09 + .84 * (1-u)**1.28)
            d.line([(0,j), (w*S,j)], fill=c)
        # Fine wind-driven ripples along the bottom of each enamel plate.
        rng = random.Random(w*71 + h)
        for k in range(5):
            amp = 2.2 if hero else 1.1
            y0 = h*(.74+k*.047)
            pts = [(x, y0+amp*math.sin(.082*x + .6*k)+amp*.62*math.cos(.13*x)) for x in range(w+1)]
            d.line(xy(pts), fill=mix(base, top, [.37,.26,.46,.2,.54][k]), width=2)
        if not small:
            for _ in range(int(w*h/46)):
                x, y = rng.random()*w, rng.random()*h
                d.line(xy([(x,y),(x+rng.random()*1.7,y)]), fill=mix(base,top,.98-.9*(y/h)), width=1)
        mask = Image.new("L", self.img.size)
        ImageDraw.Draw(mask).polygon(xy(hull(3.1)), fill=255)
        self.img.paste(field, (0,0), mask)
        self.line(hull(4.6), "#fbffdc" if self.lit else ("#cf8b69" if hot else "#68b7b1"), .62)
        inset = cut*.5+4
        for x in (inset, w-inset):
            for y in (inset, h-inset):
                self.disc(x,y,1.4, "#694d2a")
                self.disc(x-.2,y-.35,1, self.gold)
        if self.lit:
            self.star(w-13,4.6,4.6,PAPER)
            self.star(14,h-4.6,3.4,PAPER)

    def mount(self, cx, cy, r):
        # Empty brass bezel. The cropper seats an in-game screenshot here.
        self.disc(cx,cy,r,"#443328","#9a784a",.45)
        self.disc(cx,cy-.15,r*.966,INK,self.gold,max(1,r*.062))
        self.disc(cx,cy,r*.873,None,"#ffefc5",.6)
        self.slot = [round(cx, 2), round(cy, 2), round(.859*r, 2)]

    def save(self, out):
        image = self.img.resize((self.w,self.h),Image.Resampling.LANCZOS)
        if self.off:
            alpha = image.getchannel("A")
            image = image.convert("L").convert("RGB")
            image = Image.blend(image,Image.new("RGB",image.size,"#163744"),.52)
            image.putalpha(alpha)
        image.save(out, optimize=True)


def button(p, name, label, stop):
    w,h = p.w,p.h
    p.plate(stop,name=="play",12 if h>65 else 8)
    radius = min(.375*h, w*.128)
    x = radius + (12 if h>65 else 8.5)
    y = h/2
    p.mount(x,y,radius)
    edge = x+radius+4
    room = w-edge-(14 if h>65 else 9)
    cx = edge+room/2
    size = h*(.515 if h>65 else .368)
    p.label(label,cx,y-.85,room-2,size,"Cinzel-Bold" if h>65 else "selawkb",PAPER if not p.lit else "#ffffff")
    if h>65:
        for j in (-1,1):
            v = h*(.5+j*.333)
            p.line([(edge+5,v),(cx-6,v)],p.gold,.7)
            p.line([(cx+6,v),(edge+room-5,v)],p.gold,.7)
            p.star(cx,v,3.25,p.gold)
            p.disc(cx-6,v,1,p.gold)
            p.disc(cx+6,v,1,p.gold)
    else:
        p.line([(edge+4,h-10),(w-13,h-10)],"#bdad76" if not p.lit else p.gold,.5)
        p.star(cx,h-10,2,p.gold)


def card(p, key, title):
    line = {"iron":"Hold your ground", "steel":"Weather the storm",
            "silver":"One last sunset", "random":"Follow the tide"}[key]
    p.plate(key=="silver",False,18)
    p.label(title,116,46,196,34)
    p.line([(23,77),(209,77)],p.gold,.65)
    p.star(116,77,5,p.gold)
    for n in range(32):
        a=math.pi*n/16
        r=92 if n%4==0 else 87 if n%2==0 else 81
        p.line([(116+math.sin(a)*76,175+math.cos(a)*76),
                (116+math.sin(a)*r,175+math.cos(a)*r)],p.gold,1)
    p.mount(116,175,71)
    p.label(line,116,284,194,18,"selawksb",PAPER)
    for x in (104,116,128):
        p.star(x,307,4 if x==116 else 2,p.gold)


def crystals(kit,folder):
    crystal=runpy.run_path(str(kit/"dev/launcher-tests/make_loader_crystals.py"))["crystal"]
    sheet=Image.new("RGB",(640,450),BG)
    for row,col in enumerate(["#fd8b61","#b8e8ff","#94ecc4","#efc082","#cca2ec",
                              "#56d3ee","#fff0cb","#8c96ce","#78fae2"]):
        for k in range(20):
            sheet.paste(crystal(rgb(col),32,50,(k%10)/9,float(k>=10),bg=rgb(BG)),(k*32,row*50))
    sheet.save(folder/"loader_crystals.png",optimize=True)


def build(kit,out):
    global FONTS
    FONTS = kit/"art-src/fonts"
    # Use the common button registry without importing other theme generators.
    spec=ast.parse((kit/"art-src/scripts/chron_buttons.py").read_text(encoding="utf-8-sig"))
    fields={n.targets[0].id:ast.literal_eval(n.value) for n in spec.body if isinstance(n,ast.Assign)
            and isinstance(n.targets[0],ast.Name) and n.targets[0].id in
            {"BUTTONS","HEADERS","BADGES","STOPPING","CARDS"}}
    labels={k:v[0] for k,v in fields["BUTTONS"].items()}
    labels["home"]="HOME"
    out.mkdir(parents=True,exist_ok=True)
    slots = {}
    for name in sorted((kit/"assets/press/plume-ui").glob("*.png")):
        if name.stem=="loader_crystals":
            continue
        state=next((s for s in ("_hover","_off") if name.stem.endswith(s)),"")
        key=name.stem.removesuffix(state)
        with Image.open(name) as ref:
            p=Plate(ref.size,state)
        if key in labels:
            button(p,key,labels[key],key in fields["STOPPING"])
        elif key.startswith("coop_badge_"):
            label,shade=fields["BADGES"][key[11:]]
            p.pen.rounded_rectangle((0,0,p.w*S-1,p.h*S-1),radius=S*6,
                                    fill=mix(INK,shade,.45),outline=p.gold,width=S)
            p.label(label,p.w/2,p.h/2,p.w-7,12,"selawkb",shadow=False)
        elif key.startswith("coop_head_"):
            p.plate()
            p.label(fields["HEADERS"][key],p.w/2,p.h/2,p.w-95,21)
            p.mount(29,22,14)
            p.star(p.w-26,22,8,p.gold)
        elif key.startswith("hc_card_"):
            mode=key[8:]
            card(p,mode,fields["CARDS"][mode][0])
        elif key=="logo_tile":
            p.plate(False,True,15)
            p.mount(86,93,69)
            p.label("XI",288,68,240,70)
            p.label("FOREVER OFFLINE",288,126,249,26,col=p.gold)
            p.line([(180,151),(395,151)],p.gold,1)
            p.star(288,151,6,p.gold)
        else:
            raise ValueError(key)
        if hasattr(p, "slot"):
            slots[name.name] = p.slot
        p.save(out/name.name)
    crystals(kit,out)
    (out/"mounts.json").write_text(json.dumps(slots, indent=2), encoding="ascii")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit",type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    build(args.kit,args.out)
