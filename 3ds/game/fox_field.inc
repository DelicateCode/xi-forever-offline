/* Preflight controls tour. The tour itself only needs the libctru BGR8
 * buffers and SD metadata. Only a confirmed install opens the network.
 * The small bitmap alphabet is shared with the XIFO companion. */
#if FOX_DATA_PORT
#include "fox_data.h"
#endif

static const u8 *field_letter(char c) {
    static const u8 letters[][5]={
        {126,9,9,9,126},{127,73,73,73,54},{62,65,65,65,34},{127,65,65,34,28},
        {127,73,73,73,65},{127,9,9,9,1},{62,65,73,73,122},{127,8,8,8,127},
        {0,65,127,65,0},{32,64,65,63,1},{127,8,20,34,65},{127,64,64,64,64},
        {127,2,12,2,127},{127,4,8,16,127},{62,65,65,65,62},{127,9,9,9,6},
        {62,65,81,33,94},{127,9,25,41,70},{38,73,73,73,50},{1,1,127,1,1},
        {63,64,64,64,63},{31,32,64,32,31},{127,32,24,32,127},{99,20,8,20,99},
        {3,4,120,4,3},{97,81,73,69,67}
    };
    static const u8 numbers[][5]={
        {62,81,73,69,62},{0,66,127,64,0},{98,81,73,73,70},{34,65,73,73,54},
        {24,20,18,127,16},{39,69,69,69,57},{62,73,73,73,48},{1,113,9,5,3},
        {54,73,73,73,54},{6,73,73,73,62}
    };
    static const u8 symbols[][5]={
        {0,0,0,0,0},{0,0,95,0,0},{35,19,8,100,98},{0,0,3,0,0},{0,62,65,0,0},
        {0,0,65,62,0},{8,8,62,8,8},{0,64,32,0,0},{8,8,8,8,8},{0,96,96,0,0},
        {64,32,16,8,4},{0,54,54,0,0},{8,20,34,65,0},{0,65,34,20,8},{2,1,81,9,6},
        {20,127,20,127,20},{64,64,64,64,64},{0,0,127,0,0}
    };
    if (c>='a' && c<='z') c=(char)(c-32);
    if (c>='A' && c<='Z') return letters[c-'A'];
    if (c>='0' && c<='9') return numbers[c-'0'];
    const char *chars=" !%'()+,-./:<>?#_|";
    const char *p=strchr(chars,c);
    return symbols[p && c ? p-chars : 14];
}

struct field_screen { u8 *pixels; int width; };
static const struct {
	const char *name;
	long bytes;
} field_file[] = {
	{ "xizone/zone.xz3", 68 }, { "xinet/compress.dat", 2048 },
	{ "xinet/ui.pak", 116 }, { "xinet/tables.bin", 3500 }, { "xinet/gear.pak", 16 }
};

static const struct {
	const char *title, *note, *how[3];
} field_guide[] = {
	{ "Squad", "Mates and gear", {
		"Open Squad to review your own roster of up to 18 mates.",
		"Choose a job and name to create a mate on the Hub.",
		"Pick a mate to call them or review their equipment." } },
	{ "Camp", "Pull and rest", {
		"Choose a puller and range before setting up camp.",
		"Check the pull count while the camp is running.",
		"Pause between fights or stop camp when you move on." } },
	{ "Help", "Field guide", {
		"Open Help while connected to request the Hub topic list.",
		"Choose a topic and press A to read the server guide.",
		"Press B to return to the list and X to close the menu." } },
	{ "Orders", "Battle orders", {
		"Select a target before choosing Attack target.",
		"Use Follow close or Follow far to adjust spacing.",
		"Orders send immediately in game. Check before pressing A." } },
	{ "Gambits", "Rules and plans", {
		"Select a mate, then open Rule sets or Member plan.",
		"Check compatibility or inspect Live rules on a called mate.",
		"Confirm a change to apply it. Press Y to refresh the roster." } },
	{ "SD check", "Startup data", { NULL, NULL, NULL } }
};

static void field_box(struct field_screen s, int x, int y, int w, int h, u32 color)
{
	if (x < 0 || y < 0 || x + w > s.width || y + h > 240)
		return;
	for (int i = x; i < x + w; i++) {
		u8 *p = s.pixels + 3 * (i * 240 + 240 - y - h);
		for (int j = 0; j < h; j++) {
			*p++ = (u8)color;
			*p++ = (u8)(color >> 8);
			*p++ = (u8)(color >> 16);
		}
	}
}

static void field_type(struct field_screen s, int x, int y, const char *t, int z, u32 color)
{
	for (; *t; t++, x += 6*z) {
		const u8 *g = field_letter(*t);
		for (int i = 0; i < 5; i++)
			for (int j = 0; j < 7; j++)
				if ((g[i] >> j) & 1)
					field_box(s, x + i*z, y + j*z, z, z, color);
	}
}

static void field_glint(struct field_screen s, int x, int y, int radius)
{
	field_box(s, x-radius, y, radius*2+1, 1, 0xffdb77);
	field_box(s, x, y-radius, 1, radius*2+1, 0xffdb77);
	field_box(s, x-1, y-1, 3, 3, 0xffefb0);
	field_box(s, x, y, 1, 1, 0xffffff);
}

static void field_trim(struct field_screen s, int x, int y, int w, int h, int on)
{
	/* A rolled metal rim, capped with little stepped brass flourishes. */
	for (int i=0; i<2; ++i) {
		int edge = i ? h-1 : 0, d = i ? -1 : 1;
		u32 high = on ? 0xffffbc : 0xeee5d2;
		u32 low = on ? 0xb67936 : 0x666979;
		field_box(s,x+4,y+edge,w-8,1,i ? low : high);
		field_box(s,x+3,y+edge+d,w-6,1,on ? 0xeeb357 : 0xbab5af);
		field_box(s,x+3,y+edge+d*2,w-6,1,i ? high : low);
		field_box(s,x+(i ? w-1 : 0),y+4,1,h-8,i ? low : high);
		field_box(s,x+(i ? w-2 : 1),y+3,1,h-6,on ? 0xf4c764 : 0xaaa7a3);
		field_box(s,x+(i ? w-3 : 2),y+3,1,h-6,i ? high : low);
		for (int j=0; j<2; ++j) {
			int xx=x+(j?w-1:0), dx=j?-1:1, yy=y+edge;
			for (int k=0; k<=4; ++k)
				field_box(s,xx+dx*k,yy+d*(4-k),1,1,0xffdf99);
			field_box(s,xx+dx*3-1,yy+d*3-1,3,3,0xd39748);
			field_box(s,xx+dx*3,yy+d*3,1,1,0xfff6c6);
			for (int k=6; k<13; ++k)
				field_box(s,xx+dx*k,yy+d*(k==12?5:4),1,1,0xb78e57);
			field_box(s,xx+dx*5,yy+d*6,1,1,0xe7bd75);
			field_box(s,xx+dx*4,yy+d*8,1,1,0xb78e57);
		}
	}
}

static void field_stone(struct field_screen s, int x, int y, int n, u32 a, u32 b)
{
	for (int j = -n; j <= n; j++) {
		int depth=n-abs(j), w=depth*5/6, bevel=n*3/5;
		if (w>bevel) w=bevel;
		int cut=depth*2/7;
		u32 shade=((b & 0xfefefe)>>1)+((b & 0xfcfcfc)>>2);
		field_box(s,x-w-1,y+j,w*2+3,1,0x09132b);
		field_box(s,x-w,y+j,w*2+1,1,j<0 ? b : shade);
		field_box(s,x-w,y+j,w-cut+1,1,j<0 ? a : b);
		field_box(s,x-cut,y+j,cut*2+1,1,j<-n/3 ? 0xffffff : j<n/3 ? a : b);
		field_box(s,x-cut,y+j,1,1,j<0 ? 0xffffff : a);
		if (j<0)
			field_box(s,x+w,y+j,1,1,a);
		if (j>0)
			field_box(s,x-w,y+j,1,1,a);
	}
}

/* The production unit includes fox_crystal.inc before this tour. In a
 * standalone framebuffer test the emblem sheet is the only dependency. */
#ifndef FOX_TILE_H
#include "fox_badges.h"
#endif

/* Interpolate two RGB colors in 256 steps. Red and blue share a multiply. */
static u32 field_mix(u32 a, u32 b, int amount)
{
	u32 m = (u32)amount, n = 256u-m;
	return ((((a & 0xff00ff)*n + (b & 0xff00ff)*m) >> 8) & 0xff00ff) |
	       ((((a & 0x00ff00)*n + (b & 0x00ff00)*m) >> 8) & 0x00ff00);
}

/* The little engraved capitals are only used for this wordmark. Column
 * zero stores width. Each remaining value describes one row, low bit left. */
static void field_wordmark(struct field_screen s)
{
	static const unsigned short letters[][18] = {
		/* F */ {12, 4095,3086,2060,2060,12,524,780,1020,780,524,12,12,12,12,12,14,63},
		/* O */ {14, 1008,3612,7182,6150,14343,12291,12291,12291,12291,12291,12291,12291,14343,6150,7182,3612,1008},
		/* R */ {14, 1023,1806,3596,3084,3084,3084,3596,1804,1020,460,396,780,1804,1548,3084,7198,14399},
		/* E */ {12, 4095,3086,2060,2060,12,524,780,1020,780,524,12,12,12,2060,2060,3086,4095},
		/* V */ {14, 15423,6174,6158,2060,2076,1048,1048,1080,560,560,624,352,352,480,192,192,64},
		/* L */ {12, 63,30,12,12,12,12,12,12,12,12,12,12,12,2060,2060,3086,4095},
		/* I */ {6, 63,30,12,12,12,12,12,12,12,12,12,12,12,12,12,30,63},
		/* N */ {15, 31759,14350,4124,4156,4148,4196,4292,4548,4484,4996,4868,5636,7684,7172,6148,6158,4127}
	};
	static const char title[] = "FOREVER OFFLINE";
	const char *alphabet = "FOREVLIN";
	for (int pass=0; pass<2; ++pass) {
		int x = 17;
		for (int i=0; title[i]; ++i) {
			if (title[i]==' ') {
				x+=11;
				continue;
			}
			const unsigned short *g = letters[strchr(alphabet,title[i])-alphabet];
			int large = i==0 || i==8;
			int h = large ? 23 : 17, w = g[0]+large*3;
			for (int j=0; j<h; ++j) {
				int v = j*16/(h-1), y = 32+j-4*large;
				u32 ink = v<8 ? field_mix(0xffe5a8,0xfffff7,v*36)
				              : field_mix(0xffcb77,0xfff0b9,(v-8)*32);
				for (int k=0; k<w; ++k) {
					int bit = 1 << (k*(g[0]-1)/(w-1));
					if (!(g[1+v]&bit))
						continue;
					if (!pass)
						field_box(s,x+k-1,y-1,3,5,0x100e33);
					else
						field_box(s,x+k,y,1,1,v && (g[v]&bit) ? ink : 0xfffdd4);
				}
			}
			x+=w+3;
		}
	}
}

/* A hand-shaped mountain range. Peaks are lit from the moon on the east
 * side. Shorter ridges in front have deeper shadows and no snow. */
struct field_peak { int x,y; };
static void field_ridge(struct field_screen s, const struct field_peak *p,
                        u32 light, u32 dark, int snow)
{
	for (; p[0].x < 400; ++p) {
		int width = p[1].x-p[0].x, rise = p[1].y-p[0].y;
		for (int k=0; k<width; ++k) {
			int x = p[0].x+k;
			int y = p[0].y + rise*k/width + (x*7%13)/5;
			int edge = rise>0 ? k : width-k;
			int flank = (rise>0) == (x<322);
			int cap = snow && edge<8 && flank;
			field_box(s,x,y,1,100-y,flank ? light : dark);
		if (flank)
			field_box(s,x,y,1,1+(x*13%17)/6,cap ? 0xe5cef9 :
			          snow ? 0xa08ad9 : 0x6b5a9b);
		}
	}
}

static void field_pine(struct field_screen s, int x, int y, u32 color)
{
	field_box(s,x,y,1,99-y,color);
	for (int j=2; j<99-y; ++j) {
		int w = j/6+(j%5)/2;
		field_box(s,x-w,y+j,2*w+1,1,color);
	}
}

/* Lanterns, copper roof highlights, and pointed spires. */
static void field_tower(struct field_screen s, int x, int y, int w, int h, int tick)
{
	int side = x<326 ? 1 : -1;
	field_box(s,x-w,y,2*w+1,95-y,0x191c47);
	field_box(s,x-w/2,y,w+1,95-y,0x282655);
	field_box(s,x+side*(w-1),y,1,95-y,0x8d73a2);
	for (int j=0; j<h; ++j) {
		int half = (j*j*(w+2))/(h*h);
		field_box(s,x-half,y-h+j,2*half+1,1,0x19183e);
		field_box(s,x+side*half,y-h+j,1,1,j<h/2 ? 0x614b80 : 0x9e7896);
	}
	field_box(s,x,y-h-4,1,7,0x29183f);
	field_box(s,x-1,y-h-2,3,1,0xffcf83);
	field_box(s,x-w-2,y,2*w+5,2,0x0a1032);
	field_box(s,x-w-1,y,2*w+3,1,0xaf7690);
	field_box(s,x-w-1,y+8,2*w+3,2,0x0e1237);
	for (int j=y+3; j<87; j+=10) {
		for (int col=x-w+2; col<=x+w-1; col+=3) {
			int lit = (j+col*7)%5;
			field_box(s,col,j,1,4,lit ? 0xd98955 : 0x10132c);
			if (lit)
				field_box(s,col,j+1,1,2,(tick/3+col+j)%6 ? 0xffe69d : 0xffb55c);
		}
	}
}

static void field_skyline(struct field_screen s, int tick, const char *label)
{
	static const struct field_peak far[] = {
		{0,55},{19,69},{30,66},{58,76},{70,72},{86,79},{137,68},{166,77},
		{188,61},{194,65},{222,51},{235,57},{263,33},{276,46},{282,42},
		{300,58},{320,53},{345,60},{372,38},{378,43},{400,25}
	};
	static const struct field_peak near[] = {
		{0,75},{34,89},{60,83},{101,91},{152,73},{174,81},{201,75},
		{210,78},{240,58},{251,64},{269,54},{300,75},{340,71},
		{370,63},{391,48},{400,56}
	};
	static const u32 sky[] = {0x070e35,0x10205b,0x293e8f,0x5666bf,0xa792df,0xf5b7bf,0xfedf9e};
	for (int y=0; y<96; ++y) {
		u32 c = field_mix(sky[y/16],sky[y/16+1],(y%16)*16);
		field_box(s,0,y,400,1,c);
		/* A blue haze rolling into the moonlight behind the title. */
		u32 shade = field_mix(c,0x050e30,153);
		field_box(s,0,y,159,1,shade);
		for (int x=159; x<283; x+=2)
			field_box(s,x,y,2,1,field_mix(shade,c,(x-159)*2));
	}
	for (int i=0; i<116; ++i) {
		int x=(i*157+23)%394+3, y=(i*i*23+i*37+17)%53+3;
		if (x<249 && ((y>24 && y<56) || (y>8 && y<21 && x<193)))
			continue;
		int pulse = (3*i+tick)%37;
		field_box(s,x,y,1,1,pulse<3 ? 0xffe5ae : i%3 ? 0x7795d6 : 0xb5ddff);
		if (!pulse && (x>167 || y<8))
			field_glint(s,x,y,2);
	}
	/* Concentric aureole, then the pale face and its shaded basalt plains. */
	for (int y=-30; y<=30; ++y) {
		for (int x=-30; x<=30; ++x) {
			int d=x*x+y*y;
			if (d>900)
				continue;
			u32 c;
			if (d<=400) {
				c = d>=370 ? 0xffffff : field_mix(0xfff4c7,0xffefed,(y+20)*6);
				if ((x-9)*(x-9)+(y-4)*(y-4)<41 ||
				    (x-14)*(x-14)+(y+3)*(y+3)<15 ||
				    (x+10)*(x+10)+(y+10)*(y+10)<11)
					c=0xfde6cf;
			} else {
				int row=y+32;
				u32 back=field_mix(sky[row/16],sky[row/16+1],(row%16)*16);
				c=field_mix(back,0xffe0f3,(900-d)/3);
			}
			field_box(s,x+326,y+32,1,1,c);
		}
	}
	for (int i=0; i<6; ++i) {
		int x=249+(i*29)%138, y=28+(i*11)%26;
		int travel=(tick/4+i*3)%24;
		x+=abs(travel-12)-6;
		for (int k=0; k<3; ++k) {
			int w=6+(i*11+k*7)%28;
			int start=x-k*7;
			if (start<252)
				continue;
			if (start+w>400)
				w=400-start;
			int row=y+k*2;
			u32 back=field_mix(sky[row/16],sky[row/16+1],(row%16)*16);
			for (int j=0; j<w; ++j) {
				int xx=start+j;
				if ((xx-326)*(xx-326)+(row-32)*(row-32)<900)
					continue;
				int haze=(w-abs(2*j-w))*(k==1 ? 5 : 3);
				field_box(s,xx,row,1,1,field_mix(back,0xffcceb,haze));
			}
		}
	}
	field_ridge(s,far,0x8875bd,0x504f9a,1);
	field_ridge(s,near,0x51407f,0x2d3169,0);

	/* Distant viaduct. Each arched opening retains the mountain behind it. */
	field_box(s,166,77,143,3,0x282144);
	field_box(s,166,77,143,1,0xfdba7d);
	for (int i=0; i<9; ++i) {
		int x=168+i*16;
		for (int k=-8; k<=7; ++k) {
			int depth=abs(k)>6 ? 12 : (k*k)/10;
			field_box(s,x+k,80,1,depth+1,0x26203f);
		}
		field_box(s,x+7,74,1,3,0x161739);
		field_box(s,x+7,73,1,2,0xffda7e);
	}
	for (int x=265; x<394; x+=6) {
		int y=68+(x*53)%13;
		field_box(s,x,y,6,93-y,0x242052);
		field_box(s,x+1,y+2,2,2,0xffc573);
	}
	field_tower(s,285,61,4,15,tick);
	field_tower(s,368,58,5,16,tick);
	field_tower(s,305,43,5,21,tick);
	field_tower(s,348,39,5,24,tick);
	field_tower(s,295,65,6,14,tick);
	field_tower(s,359,66,6,14,tick);
	field_box(s,308,65,37,29,0x14143c);
	for (int i=0; i<9; ++i) {
		field_box(s,310+i*4,68,2,8,0xb76545);
		field_box(s,310+i*4,69,2,4,0xffdb88);
	}
	field_tower(s,315,57,4,12,tick);
	field_tower(s,337,57,4,12,tick);
	field_box(s,320,54,13,30,0x242350);
	field_box(s,318,53,17,3,0x0d1033);
	field_box(s,318,53,17,1,0xffd898);
	for (int i=-1; i<=1; ++i)
		field_box(s,325+i*4,58,2,12,0x9af2ff);
	field_box(s,321,74,11,13,0x090f28);
	field_box(s,323,72,7,2,0x090f28);
	field_box(s,325,71,3,1,0x090f28);
	for (int x=0; x<400; ++x) {
		int edge = abs(x-328);
		int line = (edge<71 ? 78+edge/5 : 87)+(x*121%13)/4;
		if (x<46)
			line = 72+x/3;
		if (x>367)
			line = 84-(x-367)/2;
		field_box(s,x,line,1,100-line,0x0a112b);
	}
	for (int i=0; i<14; ++i) {
		field_pine(s,8+6*i,(i*7)%13+54+2*i,0x0a112b);
		field_pine(s,392-4*i,(i*5)%9+43+3*i,0x0a112b);
	}
	int bob = abs(8 - tick%16)/2;
	field_stone(s,326,31+bob,14,0x83f6ff,0x2588e7);
	field_glint(s,322,25+bob,3);
	field_type(s,31,12,"XIFO  /  NEW NINTENDO 3DS",1,0xb9e6ff);
	field_stone(s,21,15,6,0xc7f8ff,0x4d94ed);
	field_wordmark(s);
	field_box(s,17,55,225,1,0xad814e);
	field_glint(s,241,55,3);
	field_box(s,15,59,170,11,0x211e45);
	field_box(s,13,61,174,7,0x211e45);
	field_type(s,19,62,label,1,0x100f35);
	field_type(s,19,61,label,1,0xffdb8a);
}

/* Each command shares its 15-pixel stamp with the in-game Hub menu.
 * Faceted enamel backings keep the emblems legible on both displays. */
static void field_badge(struct field_screen s, int x, int y, int id, int on)
{
	static const u32 gems[] = {
		0x7fdcff,0x7efcc5,0xffcf7d,0xff919f,0xe6a4ff,0xa8e8ff
	};
	u32 ink = gems[id];
	for (int j=-17; j<=17; ++j) {
		int a=abs(j), w=a<10 ? 12 : 12-(a-9)*3/2;
		int rim = a>=9 ? 2 : 1;
		u32 edge = on ? (j<0 ? 0xfff9be : 0xffc656) : (j<0 ? 0xb4caed : 0x6782a6);
		field_box(s,x-w-1,y+j,2*w+3,1,0x040b25);
		field_box(s,x-w,y+j,2*w+1,1,edge);
		if (w>=rim)
			field_box(s,x-w+rim,y+j,2*(w-rim)+1,1,0x101234);
		if (w>rim)
			field_box(s,x-w+rim+1,y+j,2*(w-rim)-1,1,field_mix(0x030925,ink,(16-j)*3));
	}
	field_box(s,x-1,y-13,3,1,ink);
	field_box(s,x-1,y+13,3,1,ink);
	for (int pass=0; pass<2; ++pass)
		for (int row=0; row<15; ++row)
			for (int col=0; col<15; ++col)
				if (fox_badges[id][row]&(1u<<col)) {
					u32 c = field_mix(0xffffff,ink,64+row*13);
					if (!pass)
						field_box(s,x+col-8,y+row-8,3,4,0x060b23);
					else
						field_box(s,x+col-7,y+row-7,1,1,c);
				}
}

static void field_panel(struct field_screen s, int tick, const char *label)
{
	const u32 gold = 0xffd887;
	field_box(s, 0, 96, 400, 144, 0x08152f);
	field_skyline(s,tick,label);
	for (int j=2; j<117; ++j) {
		u32 c=j<35 ? field_mix(0x354e91,0x152756,j*7) :
			field_mix(0x182d61,0x081432,(j-35)*3);
		field_box(s,10,91+j,380,1,c);
	}
	field_trim(s,8,91,384,119,0);
	field_box(s,17,125,366,1,0xb69563);
	field_box(s,17,126,366,1,0x071537);
	field_stone(s,17,125,3,gold,0xa9743f);
	field_stone(s,383,125,3,gold,0xa9743f);
	field_glint(s,38+tick%322,92,3);
}

static void field_top(struct field_screen s, int tab, const int *check, int ready, int tick)
{
	const u32 gold = 0xffd887, snow = 0xe1f0ff;
	field_panel(s, tick, "CONTROLS TOUR   /   OFFLINE");
	if (tab == 5) {
		field_type(s, 25, 104, ready ? "SD files found" : "SD setup needed", 2, 0x07132c);
		field_type(s, 24, 103, ready ? "SD files found" : "SD setup needed", 2, gold);
		field_type(s, 292, 109, "SDMC / 3DS /", 1, 0x93d6fc);
		for (int i = 0; i < 5; i++) {
			int y = 131 + i*14;
			u32 tint = check[i]==1 ? 0x81f1d6 : check[i] ? 0xffcf7c : 0xffa1a0;
			if (i%2==0)
				field_box(s,17,y-3,366,13,0x162854);
			field_type(s, 25, y, field_file[i].name, 1, snow);
			for (int x=150; x<265; x+=5)
				field_box(s,x,y+5,1,1,0x4b6091);
			for (int j=0; j<7; ++j) {
				if (check[i]==1)
					field_box(s,277+j,y+4-abs(j-2),1,2,tint);
				else if (check[i]==0) {
					field_box(s,277+j,y+j,1,1,tint);
					field_box(s,283-j,y+j,1,1,tint);
				} else if (j!=5)
					field_box(s,280,y+j,2,1,tint);
			}
			field_type(s, 295, y, check[i] == 1 ? "Ready" :
				check[i] ? "Too short" : "Missing", 1, tint);
		}
	} else {
		field_type(s, 25, 104, field_guide[tab].title, 2, 0x07132c);
		field_type(s, 24, 103, field_guide[tab].title, 2, gold);
		field_type(s, 275, 109, "IN-GAME CONTROLS", 1, 0x93d6fc);
		for (int k = 0; k < 3; k++) {
			field_stone(s, 18, 140+23*k, 4, gold, 0xbb8342);
			field_type(s, 25, 137+23*k, field_guide[tab].how[k], 1, snow);
		}
	}
#if FOX_DATA_PORT
	field_type(s, 17, 217, ready ? "A starts the game. X checks for game data over Wi-Fi." :
		"Press X to download or resume the 3DS game data.", 1, gold);
	field_type(s, 17, 229, ready ? "Hold Y at boot to return to this menu." :
		"Complete setup before playing. Exit before removing the SD.", 1, snow);
#else
	field_type(s, 17, 217, ready ? "Startup file sizes checked. Press A to start the game." :
		"Build the packs from your own install and copy them to SD.", 1, gold);
	field_type(s, 17, 229, ready ? "Hold Y at boot to revisit the controls tour." :
		"Exit before changing the SD card, then restart the game.", 1, snow);
#endif
}

static void field_backdrop(struct field_screen s)
{
	for (int j=0; j<240; ++j) {
		u32 c = j<26 ? field_mix(0x2c407c,0x0c173e,j*10) :
			field_mix(0x080f2a,0x1e2654,abs(j-119)*2);
		field_box(s,0,j,320,1,c);
		if (j>=26 && j<213)
			for (int x=0; x<320; x+=20) {
				field_box(s,x+abs(j%20-10),j,1,1,0x212c54);
				field_box(s,x+20-abs(j%20-10),j,1,1,0x212c54);
			}
	}
	field_box(s,10,26,300,1,0x796447);
	field_stone(s,16,14,9,0xb3f5ff,0x409fef);
	field_box(s, 10, 213, 300, 1, 0x34537b);
}

static void field_bottom(struct field_screen s, int tab, int ready, int tick)
{
	const u32 gold = 0xffd887, snow = 0xe1f0ff;
	field_backdrop(s);
	field_type(s, 29, 8, "Controls tour", 2, 0x040c21);
	field_type(s, 28, 7, "Controls tour", 2, gold);
	field_type(s, 218, 12, "Touch or D-pad", 1, snow);
	for (int i = 0; i < 6; i++) {
		int x = 10+154*(i%2), y = 32+60*(i/2);
		int on = i == tab;
		if (i == 5) {
			for (int j = 4; j < 49; j++)
				field_box(s,x+4,y+j,138,1,field_mix(0xffebbd,0xc48952,abs(j-26)*9));
			field_box(s,x+7,y+6,1,39,0xa77438);
			field_box(s,x+138,y+6,1,39,0xa77438);
			for (int k = 1; k < 50; k += 45) {
				field_box(s, x, y+k, 146, 5, 0x915331);
				field_box(s, x+2, y+k+1, 142, 2, on ? 0xffefab : 0xe0b055);
			}
			field_type(s, x+38, y+12, "SD check", 2, 0x402718);
			field_type(s, x+38, y+32, ready ? "Files found" : "Setup needed", 1, 0x402718);
			field_stone(s,x+21,y+25,12,0xbbf6ff,0x3389df);
			for (int j=0; j<2; ++j) {
				int yy=y+(j?45:0);
				field_box(s,x+4,yy,3,7,0xbc8039);
				field_box(s,x+139,yy,3,7,0xbc8039);
				field_box(s,x+5,yy,1,7,0xffdf89);
				field_box(s,x+140,yy,1,7,0xffdf89);
			}
			if (on) {
				field_box(s,x,y+6,2,39,0xffdd87);
				field_box(s,x+144,y+6,2,39,0xffdd87);
				field_glint(s,x+116-tick%86,y+2,4);
			}
			continue;
		}
		for (int j = 2; j < 50; j++) {
			u32 base = field_mix(on ? 0x416cba : 0x293f7f,
			                    on ? 0x1b326d : 0x0c1635,j*5);
			field_box(s, x+2, y+j, 142, 1, base);
			if (j<27)
				field_box(s,x+4,y+j,138-(j*j/6),1,field_mix(base,0xabcfff,18));
		}
		field_trim(s,x,y,146,52,on);
		field_badge(s,x+20,y+25,i,on);
		if (on) {
			field_glint(s,x+116-tick%86,y+1,4);
			field_glint(s,x+10,y+13,2);
		}
		field_type(s,x+40,y+11,field_guide[i].title,2,0x050923);
		field_type(s, x+39, y+10, field_guide[i].title, 2, on ? gold : snow);
		field_box(s,x+39,y+28,96,1,on ? 0xb4976b : 0x4c6297);
		field_type(s, x+39, y+33, field_guide[i].note, 1, 0xcde3ff);
	}
#if FOX_DATA_PORT
	field_type(s, 11, 222, ready ? "A Start game    X Wi-Fi setup" : "X  Wi-Fi setup", 1, gold);
#else
	field_type(s, 11, 222, ready ? "A  Start game" : "Tour only / No connection", 1, gold);
#endif
	field_type(s, 219, 222, "B / START  Exit", 1, snow);
}

static int field_check(int *check)
{
	int ready = 1;
	for (int i = 0; i < 5; i++) {
		struct stat st;
		char path[64];
		snprintf(path, sizeof(path), "sdmc:/3ds/%s", field_file[i].name);
		if (stat(path, &st) || !S_ISREG(st.st_mode))
			check[i] = 0;
		else
			check[i] = st.st_size >= field_file[i].bytes ? 1 : -1;
		if (check[i] != 1)
			ready = 0;
	}
#if FOX_DATA_PORT
	/* An interrupted update may have all five startup files, even at
	 * their expected sizes. Do not start with a partially updated set. */
	if (fox_data_pending())
		ready = 0;
#endif
	return ready;
}

#if FOX_DATA_PORT
enum field_step { FIELD_CONFIRM, FIELD_BUSY, FIELD_STOPPING, FIELD_PAUSED, FIELD_ERROR, FIELD_DONE };
struct field_meter {
	char phase[24];
	unsigned long long done, total;
};
struct field_job {
	LightLock lock;
	struct field_meter meter;
	int stop;
	/* Read by the tour only after the worker has joined. */
	int installed;
	char error[47]; /* One line on the lower screen. */
};

static int field_progress(void *ctx, const char *phase, unsigned long long done,
                          unsigned long long total)
{
	struct field_job *job = ctx;
	LightLock_Lock(&job->lock);
	int keep = !job->stop;
	if (keep) {
		snprintf(job->meter.phase, sizeof(job->meter.phase), "%s", phase);
		job->meter.done = done;
		job->meter.total = total;
	}
	LightLock_Unlock(&job->lock);
	return keep;
}

static void field_stop(struct field_job *job)
{
	LightLock_Lock(&job->lock);
	job->stop = 1;
	LightLock_Unlock(&job->lock);
}

/* net_ready also opens compress.dat, which might not exist yet. Release
 * both services before the game can acquire them for its own session. */
static void field_worker(void *ctx)
{
	struct field_job *job = ctx;
	if (!field_progress(ctx, "Starting Wi-Fi", 0, 0))
		return;
	if (R_FAILED(psInit())) {
		snprintf(job->error, sizeof(job->error), "Cannot start secure network services.");
		return;
	}
	u32 *soc = memalign(0x1000, 0x100000);
	if (!soc || R_FAILED(socInit(soc, 0x100000))) {
		snprintf(job->error, sizeof(job->error), "Cannot start sockets. Restart and try again.");
	} else {
		if (field_progress(ctx, "Connecting", 0, 0))
			job->installed = fox_data_install(field_progress, ctx, job->error, sizeof(job->error));
		/* SOC owns the buffer until it has released the mapping. */
		if (R_FAILED(socExit()))
			soc = NULL;
	}
	free(soc);
	psExit();
}

static void field_status(enum field_step step, struct field_job *job, int tick)
{
	struct field_screen top = { gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), 400 };
	struct field_screen low = { gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL), 320 };
	const u32 gold = 0xffd887, snow = 0xe1f0ff, mint = 0x81f1d6;
	const char *heading[] = { "Get game data", "Updating game data", "Stopping safely",
		"Download paused", "Setup incomplete", "Game data ready" };
	const char *action[] = { "A  Download / resume", "B  Stop download", "Please wait...",
		"A  Resume", "A  Retry", "A  Start game" };
	int active = step == FIELD_BUSY || step == FIELD_STOPPING;
	field_panel(top, tick, "WI-FI SETUP   /   GAME DATA");
	field_type(top, 24, 103, heading[step], 2, gold);
	field_type(top, 289, 109, "3DS / WI-FI", 1, snow);
	field_type(top, 24, 139, "3DS game files only. Music and profiles stay unchanged.", 1, snow);
	field_type(top, 24, 162, "XI Forever Offline skips matching files and checks", 1, snow);
	field_type(top, 24, 178, "each download before replacing a file on your SD card.", 1, snow);
	field_type(top, 17, 220, active ? "Keep the system open, plugged in and connected to Wi-Fi." :
		"Hold Y at boot and press X to revisit Wi-Fi setup.", 1, gold);

	field_backdrop(low);
	field_type(low, 28, 7, "Wi-Fi setup", 2, gold);
	field_type(low, 227, 12, "SDMC / 3DS", 1, snow);
	field_box(low, 10, 41, 300, 98, 0x101f49);
	field_trim(low, 10, 41, 300, 98, 0);
	if (active) {
		char bytes[64], pct[8];
		struct field_meter meter;
		LightLock_Lock(&job->lock);
		meter = job->meter;
		LightLock_Unlock(&job->lock);
		field_type(low, 23, 56, meter.phase, 2, snow);
		field_box(low, 23, 84, 274, 13, 0x050d21);
		if (meter.total) {
			int percent = meter.done >= meter.total ? 100 :
				(int)(100.0 * (double)meter.done / (double)meter.total);
			snprintf(pct, sizeof(pct), "%d%%", percent);
			const unsigned long long mib = 1024 * 1024;
			if (meter.total >= mib)
				snprintf(bytes, sizeof(bytes), "%llu.%llu / %llu.%llu MiB",
					meter.done / mib, meter.done % mib * 10 / mib,
					meter.total / mib, meter.total % mib * 10 / mib);
			else
				snprintf(bytes, sizeof(bytes), "%llu / %llu bytes", meter.done, meter.total);
			field_type(low, 247, 56, pct, 2, mint);
			field_box(low, 25, 86, 270 * percent / 100, 9, mint);
			field_type(low, 23, 111, bytes, 1, snow);
		} else {
			field_box(low, 25 + abs(116 - (tick * 8) % 232), 86, 38, 9, mint);
			field_type(low, 23, 111, "Waiting for progress...", 1, snow);
		}
	} else {
		const char *status = step == FIELD_CONFIRM ? "Ready to connect" :
			step == FIELD_ERROR ? "Check setup" : step == FIELD_PAUSED ? "Stopped" : "SD check passed";
		const char *note = step == FIELD_CONFIRM ? "Connect to Wi-Fi and plug in the charger." :
			step == FIELD_ERROR ? job->error : step == FIELD_PAUSED ? "Resume now or return later with X." :
			"Your game data is ready to use.";
		field_type(low, 23, 64, status, 2, step == FIELD_ERROR ? 0xffa1a0 : mint);
		field_type(low, 23, 104, note, 1, snow);
	}
	field_box(low, 10, 152, 300, 48, 0x203969);
	field_trim(low, 10, 152, 300, 48, 1);
	field_type(low, 25, 169, action[step], 2, gold);
	field_type(low, 11, 222, active ? "Wait for a safe stop before removing power." :
		"B  Back to tour                   START  Exit", 1, snow);
	gfxFlushBuffers();
	gfxSwapBuffers();
}

/* 1 starts the game, 0 exits, -1 returns to the tour. The worker owns
 * the SD card until joined, including after B, START or APT shutdown. */
static int field_download(int *check, int *ready)
{
	struct field_job job = {0};
	Thread worker = NULL;
	enum field_step step = FIELD_CONFIRM;
	int exiting = 0, tick = 1;
	/* Always show confirmation before accepting a fresh A press. */
	field_status(FIELD_CONFIRM, &job, 0);
	gspWaitForVBlank();
	while (aptMainLoop()) {
		hidScanInput();
		u32 keys = hidKeysDown();
		if (worker) {
			if (keys & (KEY_B | KEY_START)) {
				if (keys & KEY_START)
					exiting = 1;
				field_stop(&job);
				step = FIELD_STOPPING;
			}
			/* A kernel timeout can be informational, not a negative Result.
			 * Only a zero result establishes that the worker has exited. */
			if (threadJoin(worker, 0) == 0) {
				threadFree(worker);
				worker = NULL;
				if (exiting)
					return 0;
				*ready = field_check(check);
				if (job.installed && *ready) {
					step = FIELD_DONE;
				} else if (!job.installed && step == FIELD_STOPPING) {
					step = FIELD_PAUSED;
				} else {
					step = FIELD_ERROR;
					if (!job.error[0] || job.installed)
						snprintf(job.error, sizeof(job.error), "Setup incomplete. Check SD and Wi-Fi.");
				}
				tick = 0;
			}
		} else if (keys & KEY_START) {
			return 0;
		} else if (keys & KEY_B) {
			return -1;
		} else if (keys & KEY_A) {
			if (step == FIELD_DONE)
				return 1;
			s32 priority = 0x30;
			memset(&job, 0, sizeof(job));
			LightLock_Init(&job.lock);
			snprintf(job.meter.phase, sizeof(job.meter.phase), "Starting Wi-Fi");
			svcGetThreadPriority(&priority, CUR_THREAD_HANDLE);
			worker = threadCreate(field_worker, &job, 96 * 1024,
			                      priority < 0x3f ? priority + 1 : priority, -2, false);
			step = worker ? FIELD_BUSY : FIELD_ERROR;
			if (!worker)
				snprintf(job.error, sizeof(job.error), "Cannot start download. Restart and try again.");
		}
		if (keys || tick % 6 == 0)
			field_status(step, &job, tick / 6);
		gspWaitForVBlank();
		tick = (tick + 1) % 2784;
	}
	if (worker) {
		field_stop(&job);
		threadJoin(worker, U64_MAX);
		threadFree(worker);
	}
	return 0;
}
#endif

static int fox_field(void)
{
	int check[5], ready = field_check(check), tab = 5, tick = 0;
	hidScanInput();
	if (ready && !(hidKeysHeld() & KEY_Y))
		return 1;
	while (aptMainLoop()) {
		hidScanInput();
		u32 keys = hidKeysDown();
		if (keys & (KEY_START | KEY_B))
			return 0;
#if FOX_DATA_PORT
		if (keys & KEY_X) {
			int result = field_download(check, &ready);
			if (result >= 0)
				return result;
			tab = 5;
			tick = 0;
			keys = 0;
		}
#endif
		if (ready && (keys & KEY_A))
			return 1;
		if (keys & (KEY_DLEFT | KEY_DRIGHT))
			tab ^= 1;
		if (keys & KEY_DUP)
			tab = (tab + 4) % 6;
		if (keys & KEY_DDOWN)
			tab = (tab + 2) % 6;
		if (keys & KEY_TOUCH) {
			touchPosition p;
			hidTouchRead(&p);
			for (int i = 0; i < 6; i++) {
				int x = p.px - 10 - 154*(i%2), y = p.py - 32 - 60*(i/2);
				if (x >= 0 && x < 146 && y >= 0 && y < 52)
					tab = i;
			}
		}
		if (keys || tick % 6 == 0) {
			struct field_screen top = { gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), 400 };
			struct field_screen lower = { gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL), 320 };
			field_top(top, tab, check, ready, tick/6);
			field_bottom(lower, tab, ready, tick/6);
			gfxFlushBuffers();
			gfxSwapBuffers();
		}
		gspWaitForVBlank();
		tick = (tick + 1) % 2784;
	}
	return 0;
}
