
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
#include <stdbool.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef struct {int px,py;} touchPosition;
struct stat {int st_mode,st_size;};
#define S_ISREG(n) (n)
enum { GFX_TOP,GFX_BOTTOM,GFX_LEFT };
enum {KEY_Y=1,KEY_B=2,KEY_A=4,KEY_START=8,KEY_DLEFT=16,KEY_DRIGHT=32,KEY_DUP=64,KEY_DDOWN=128,KEY_TOUCH=256,KEY_X=512};
static const int tour[]={0,KEY_TOUCH,KEY_DLEFT,KEY_DDOWN,KEY_A,KEY_B};
static const int *scripted_keys=tour;
static int mode,frame,frames=6,busy;
static int stat(const char*path,struct stat*m) {
 assert(!busy);
 assert(!strncmp(path,"sdmc:/3ds/",10));m->st_mode=1;m->st_size=5000;
 if(mode==1 && strstr(path,"compress"))return -1;
 if(mode==1 && strstr(path,"zone.xz3"))m->st_size=67;
 return 0;}
static void hidScanInput(void){}
static int hidKeysHeld(void){return mode==2 ? KEY_Y : 0;}
static int aptMainLoop(void){return frame<frames;}
static int hidKeysDown(void){return scripted_keys[frame];}
static void hidTouchRead(touchPosition *p){p->px=60;p->py=184;}
static unsigned char top_buffer[400*240*3],lower_buffer[320*240*3];
static unsigned char *gfxGetFramebuffer(int screen, int eye,void *w,void *h){(void)eye;(void)w;(void)h;return screen==GFX_TOP ? top_buffer : lower_buffer;}
static void gfxFlushBuffers(void){}
static void gfxSwapBuffers(void) {
    assert(top_buffer[0] || top_buffer[1] || top_buffer[2]);
    assert(lower_buffer[0] || lower_buffer[1] || lower_buffer[2]);
}
static void gspWaitForVBlank(void){frame++;}

#if FOX_DATA_PORT
/* No sockets, files or threads. Complete a job on the first join poll and
 * report completion on the second, so input can overlap a pending join. */
typedef int LightLock;
typedef int s32;
typedef struct fake_thread { void (*fn)(void *); void *ctx; int ran; } *Thread;
#define U64_MAX UINT64_MAX
#define R_FAILED(n) ((n)<0)
#define CUR_THREAD_HANDLE 0
static int ps,soc_active,fail_thread,fail_ps,fail_soc,fail_install;
static int pending,attempts,installs,leave_marker,missing;
static void LightLock_Init(LightLock *lock){*lock=0;}
static void LightLock_Lock(LightLock *lock){assert(!*lock);*lock=1;}
static void LightLock_Unlock(LightLock *lock){assert(*lock);*lock=0;}
static void svcGetThreadPriority(s32 *pri,s32 handle){assert(!handle);*pri=0x30;}
static int psInit(void){assert(!ps&&!soc_active);if(fail_ps)return -1;ps=1;return 0;}
static void psExit(void){assert(ps&&!soc_active);ps=0;}
static void *fake_memalign(size_t align,size_t n){assert(align==4096&&n==0x100000);return malloc(4);}
#define memalign fake_memalign
static int socInit(u32 *ptr,u32 n){
    assert(ps&&!soc_active&&ptr&&n==0x100000);
    if(fail_soc)return -1;
    soc_active=1;
    return 0;
}
static int socExit(void){assert(ps&&soc_active);soc_active=0;return 0;}
static Thread threadCreate(void (*fn)(void *),void *ctx,size_t size,s32 pri,int cpu,bool detached){
    static struct fake_thread t;
    assert(!busy&&size>=96*1024&&pri>=0x30&&cpu==-2&&!detached);
    attempts++;
    if(fail_thread)return NULL;
    t.fn=fn;t.ctx=ctx;t.ran=0;busy=1;
    return &t;
}
static int threadJoin(Thread t,uint64_t timeout);
static void threadFree(Thread t){assert(busy&&t->ran&&!ps&&!soc_active);busy=0;}
#endif
#include "../fox_field.inc"

#if FOX_DATA_PORT
static int threadJoin(Thread t,uint64_t timeout){
    assert(busy);
    if(!t->ran){
        t->ran=1;
        t->fn(t->ctx);
        if(!timeout)return 0x09401bfe; /* Informational kernel timeout. */
    }
    return 0;
}
int fox_data_pending(void){assert(!busy);return pending;}
int fox_data_install(fox_progress progress,void *ctx,char *err,size_t n){
    assert(busy&&ps&&soc_active);
    installs++;
    assert(progress(ctx,"Checking list",0,0));
    pending=1;
    assert(progress(ctx,"Downloading",5ULL<<30,8ULL<<30));
    if(fail_install){
        snprintf(err,n,"Network interrupted.");
        return 0;
    }
    if(!missing)mode=0;
    pending=leave_marker;
    return 1;
}

static void play(int sd,int result,int last,const int *sequence,int count){
    mode=sd;frame=attempts=installs=0;
    scripted_keys=sequence;frames=count;
    assert(fox_field()==result);
    assert(frame==last&&!busy&&!ps&&!soc_active);
}
#define PLAY(sd,result,last,...) do { \
    const int seq[]={__VA_ARGS__}; \
    play(sd,result,last,seq,(int)(sizeof(seq)/sizeof(seq[0]))); \
} while(0)
static void downloads(void){
    /* Existing cards still boot directly. Y, X, B is safe offline. */
    PLAY(0,1,0,KEY_X);
    PLAY(2,1,2,KEY_X,KEY_B,KEY_A);
    assert(!attempts);
    PLAY(2,1,2,KEY_X|KEY_A,KEY_B,KEY_A);
    assert(!attempts);
    pending=1;
    PLAY(0,0,1,KEY_A,KEY_B);
    assert(!attempts);
    PLAY(0,1,4,KEY_X,KEY_A,KEY_A,KEY_A,KEY_A);
    assert(attempts==1&&installs==1&&!pending);

    /* A during a stop or completion cannot fall through to start. */
    PLAY(1,1,7,KEY_X,KEY_A,KEY_B,KEY_A,KEY_A,KEY_A,KEY_A,KEY_A);
    assert(attempts==2&&installs==1);
    PLAY(2,0,3,KEY_X,KEY_A,KEY_START,KEY_A);
    assert(attempts==1&&!installs);
    PLAY(1,0,2,KEY_X,KEY_A);
    assert(attempts==1&&!installs);

    /* A changed card can still pass all size checks after a failure. */
    fail_install=1;
    PLAY(2,0,6,KEY_X,KEY_A,0,0,KEY_B,KEY_A,KEY_B);
    assert(installs==1&&pending);
    fail_install=0;
    leave_marker=1;
    PLAY(0,0,6,KEY_X,KEY_A,0,0,KEY_B,KEY_A,KEY_B);
    assert(installs==1&&pending);
    leave_marker=0;
    missing=1;
    PLAY(1,0,6,KEY_X,KEY_A,0,0,KEY_B,KEY_A,KEY_B);
    assert(installs==1&&!pending);
    missing=0;

    fail_thread=1;
    PLAY(1,0,3,KEY_X,KEY_A,KEY_B,KEY_B);
    assert(attempts==1&&!installs);
    fail_thread=0;
    fail_ps=1;
    PLAY(1,0,4,KEY_X,KEY_A,0,0,KEY_START);
    assert(!installs);
    fail_ps=0;
    fail_soc=1;
    PLAY(1,0,4,KEY_X,KEY_A,0,0,KEY_START);
    assert(!installs);
    fail_soc=0;

    struct field_job job={0};
    LightLock_Init(&job.lock);
    assert(field_progress(&job,"Verifying",5ULL<<30,8ULL<<30));
    field_stop(&job);
    assert(!field_progress(&job,"Installing",1,2));
    assert(job.meter.done==(5ULL<<30));
    puts("PASS Wi-Fi confirmation, stop/resume, exit, pending guard, recheck and failures");
}
#endif
int main(void){
assert(fox_field()==1&&frame==0);
mode=1;assert(fox_field()==0&&frame==5);
mode=2;frame=0;assert(fox_field()==1&&frame==4);
puts("PASS normal, missing and short SD, A blocked, navigation, Y tour, B exit, A proceed");
#if FOX_DATA_PORT
downloads();
#endif
return 0;
}
