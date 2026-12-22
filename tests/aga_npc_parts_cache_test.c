/* SPDX-License-Identifier: GPL-2.0-or-later
 * Residents drawn from parts (aw_npc_parts.c, with the recipe tables of aw_player_parts.c), the assembled residents'
 * table (ENGINE-STATIC-BUFFER-AUDIT-75): taken when dbg camera npcs switches them on and given back when it switches
 * them off; without the memory the switch says so and they stay off (fused); a new map empties it and keeps it. The
 * fixture sees malloc, calloc and free (linked with --wrap=malloc,--wrap=calloc,--wrap=free). */
#include "quakedef.h"
#include "aw_inventory.h"
#include <assert.h>
#include <stdarg.h>
server_t sv;entity_t *cl_visedicts[MAX_VISEDICTS];int cl_numvisedicts;
int AW_AreaPlaceKeys(unsigned long *keys,int max,unsigned long *generation){(void)keys;(void)max;*generation=0;return 0;}
int COM_FOpenFile(char *filename,FILE **file){(void)filename;*file=NULL;return -1;}
void *Cache_Check(cache_user_t *c){return c->data;}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,count);if(count>0)dest[count-1]=0;}

void *__real_malloc(size_t n);void *__real_calloc(size_t c,size_t n);void __real_free(void *p);
static void *held[8];static size_t held_size[8];static int live,asked,refusing;
static void note(void *p,size_t n){int i;for(i=0;p && i<8;i++)if(!held[i]){held[i]=p;held_size[i]=n;live++;return;}}
void *__wrap_malloc(size_t n){void *p;if(n<4096)return __real_malloc(n);asked++;if(refusing)return NULL;p=__real_malloc(n);note(p,n);return p;}
void *__wrap_calloc(size_t c,size_t n){void *p;if(c*n<4096)return __real_calloc(c,n);asked++;if(refusing)return NULL;
    p=__real_calloc(c,n);note(p,c*n);return p;}
void __wrap_free(void *p){int i;for(i=0;p && i<8;i++)if(held[i]==p){held[i]=NULL;live--;}__real_free(p);}

static char said[4096];
void Con_Printf(char *fmt,...){va_list ap;size_t n=strlen(said);va_start(ap,fmt);vsnprintf(said+n,sizeof said-n,fmt,ap);va_end(ap);}

int main(void)
{
    sv.active=0;
    said[0]=0;AW_NpcPartsStatus();assert(strstr(said,"off (fused models)") && strstr(said,"kept 0 with parts and 0 fused"));
    assert(live==0 && asked==0);                       /* off: nothing held */
    AW_NpcPartsSet(1);
    assert(live==1 && asked==1 && held_size[0]%96==0);  /* on: the one table of 96 residents */
    said[0]=0;AW_NpcPartsStatus();assert(strstr(said,"Residents from parts: on;"));
    AW_NpcPartsReset();assert(live==1 && asked==1);     /* a new map empties it and keeps it */
    AW_NpcPartsSet(1);assert(live==1 && asked==1);      /* on again: the same table */
    AW_NpcPartsSet(0);assert(live==0);                  /* off: given back */
    said[0]=0;AW_NpcPartsStatus();assert(strstr(said,"off (fused models)") && strstr(said,"kept 0 with parts"));
    AW_NpcPartsReset();AW_NpcPartsSet(0);assert(live==0 && asked==1);   /* a new map or off again: nothing taken */
    refusing=1;said[0]=0;AW_NpcPartsSet(1);refusing=0;
    assert(live==0 && asked==2 && strstr(said,"no memory for the table of 96 residents") && strstr(said,"stay fused"));
    said[0]=0;AW_NpcPartsStatus();assert(strstr(said,"off (fused models)"));   /* refused: it stays off */
    AW_NpcPartsSet(1);assert(live==1 && asked==3);AW_NpcPartsSet(0);assert(live==0);
    puts("residents from parts: the table held only while on, refused without memory");
    return 0;
}
