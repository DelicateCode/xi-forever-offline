
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef struct {int px,py;} touchPosition;
struct stat {int st_mode,st_size;};
#define S_ISREG(n) (n)
enum { GFX_TOP,GFX_BOTTOM,GFX_LEFT };
enum {KEY_Y=1,KEY_B=2,KEY_A=4,KEY_START=8,KEY_DLEFT=16,KEY_DRIGHT=32,KEY_DUP=64,KEY_DDOWN=128,KEY_TOUCH=256};
static int mode,frame;
static int stat(const char*path,struct stat*m) {
 assert(!strncmp(path,"sdmc:/3ds/",10));m->st_mode=1;m->st_size=5000;
 if(mode==1 && strstr(path,"compress"))return -1;
 if(mode==1 && strstr(path,"zone.xz3"))m->st_size=67;
 return 0;}
static void hidScanInput(void){}
static int hidKeysHeld(void){return mode==2 ? KEY_Y : 0;}
static int aptMainLoop(void){return frame<6;}
static int hidKeysDown(void){const int keys[]={0,KEY_TOUCH,KEY_DLEFT,KEY_DDOWN,KEY_A,KEY_B};return keys[frame];}
static void hidTouchRead(touchPosition *p){p->px=60;p->py=184;}
static unsigned char top[400*240*3],lower[320*240*3];
static unsigned char *gfxGetFramebuffer(int screen, int eye,void *w,void *h){(void)eye;(void)w;(void)h;return screen==GFX_TOP ? top : lower;}
static void gfxFlushBuffers(void){}
static void gfxSwapBuffers(void) {
    assert(top[0] || top[1] || top[2]);
    assert(lower[0] || lower[1] || lower[2]);
}
static void gspWaitForVBlank(void){frame++;}
#include "../fox_field.inc"
int main(void){
assert(fox_field()==1&&frame==0);
mode=1;assert(fox_field()==0&&frame==5);
mode=2;frame=0;assert(fox_field()==1&&frame==4);
puts("PASS normal, missing and short SD, A blocked, navigation, Y tour, B exit, A proceed");
return 0;
}
