/* SPDX-License-Identifier: GPL-2.0-or-later
 * Included by aw_remote.c and the native fixture. One outstanding reply.
 * @ SSSSSSSS OP hex(data) * CRC32 LF. CRC covers sequence through data.
 * A fresh @ abandons a torn frame. Invalid frames get no reply.
 */
#ifndef AW_SERIAL_WIRE_H
#define AW_SERIAL_WIRE_H
#include <stdio.h>
#include <string.h>
#include "aw_exec.h"

#define LINK_CHUNK 256
#define LINK_REPLY 512
#define LINK_LOG 448
#define LINK_HISTORY 16384
typedef struct {
    char in[18+2*LINK_CHUNK],out[22+2*LINK_REPLY];
    int receiving,n,send;
    unsigned long next,upload,expected,checksum;
    char draft[AW_EXEC_POOL+1];
    unsigned long used,crc;
    char log[LINK_HISTORY];
    unsigned long logged,read;   /* bytes ever logged; how far of them the PC has asked for (L, D) */
    int index,count,lost,partial,readonly;
    unsigned long lines,discarded;
    FILE *file;
    int file_script;
    unsigned long file_size,file_at,file_crc;
    char *script;
} aw_link_t;

#include "aw_serial_files.h"
static void link_discard(aw_link_t *w)
{
    free(w->script);w->script=NULL;w->upload=0;
}

static unsigned long link_crc(unsigned long c,const char *s,int size)
{
    int k;
    while(size-->0){
        c^=(unsigned char)*s++;
        for(k=0;k<8;k++)c=(c>>1)^((c&1)?0xedb88320UL:0);
    }
    return c;
}

static int link_hex(const char *s,int n,unsigned long *out)
{
    unsigned long v=0;
    while(n-->0){
        int x=*s++;
        if(x>='0' && x<='9')x-='0';
        else if(x>='a' && x<='f')x=x-'a'+10;
        else return 0;
        v=(v<<4)+x;
    }
    *out=v;
    return 1;
}

static void link_log(aw_link_t *w,const char *s)
{
    while(*s){
        if(w->count==LINK_HISTORY){
            w->partial=w->log[w->index]!='\n';
            if(!w->partial)w->discarded=(w->discarded+1)&0xffffffffUL;
        }
        if(*s=='\n')w->lines=(w->lines+1)&0xffffffffUL;
        w->log[w->index]=*s++;
        w->index=(w->index+1)%LINK_HISTORY;
        w->logged=(w->logged+1)&0xffffffffUL;
        if(w->count<LINK_HISTORY)w->count++;
        else w->lost=1;
    }
}

/* the PC read the log up to END (modulo 2^32); an older part read again takes nothing back */
static void link_read(aw_link_t *w,unsigned long end)
{
    end&=0xffffffffUL;
    if(((end-w->read)&0xffffffffUL)<0x80000000UL)w->read=end;
}

static void link_reply(aw_link_t *w,unsigned long seq,char op,const char *s,int n)
{
    static const char digits[]="0123456789abcdef";
    int i,k=10;
    sprintf(w->out,"@%08lx%c",seq,op);
    for(i=0;i<n;i++){
        unsigned char x=s[i];
        w->out[k++]=digits[x>>4];
        w->out[k++]=digits[x&15];
    }
    sprintf(w->out+k,"*%08lx\n",link_crc(0xffffffffUL,w->out+1,k-1)^0xffffffffUL);
    w->send=k+10;
}

/* link_state fills one bounded snapshot, link_busy also checks the recorder, link_owned records the run an R or X
 * request started (1 for a script), outside the link. */
static void link_request(aw_link_t *w,unsigned long seq,char op,const char *data,int n)
{
    unsigned long a,b;
    int i,len;
    char value[LINK_REPLY+1];
    const char *error="bad request",*failure;
    char *draft=w->script?w->script:w->draft;
    value[0]=0;
    if(!seq && op=='?' && !n){
        sprintf(value,"%08lx",w->next);
    }else if(!w->next || seq!=w->next){
        error="sequence";goto refuse;
    }else{
        w->next=(seq+1)&0xffffffffUL; /* fail closed at wrap */
        if(op!='J' && op!='K')link_file_close(w);
        if(w->readonly && op!='S' && op!='L' && op!='D' && op!='F' && op!='J' && op!='K'){
            error="read only";goto refuse;
        }
        switch(op){
        case 'U': /* whole .awdbg in RAM */
        case 'B': /* invalidate any previous draft before accepting a replacement */
            link_discard(w);
            if(n!=16 || !link_hex(data,8,&a) || !link_hex(data+8,8,&b)
               || !a || a>(op=='U'?65536UL:AW_EXEC_POOL))goto refuse;
            if(op=='U' && !(w->script=AW_TryCalloc(1,a+1))){error="script allocation";goto refuse;}
            w->expected=a;w->checksum=b;w->used=0;w->crc=0xffffffffUL;
            w->upload=seq;
            break;
        case 'P':
            if(!w->upload || !n || w->used+n>w->expected || memchr(data,0,n))goto refuse;
            memcpy(draft+w->used,data,n);
            w->used+=n;draft[w->used]=0;
            w->crc=link_crc(w->crc,data,n);
            if(w->used==w->expected && (w->crc^0xffffffffUL)!=w->checksum){
                link_discard(w);error="draft checksum";goto refuse;
            }
            sprintf(value,"%08lx",w->used);
            break;
        case 'H': /* A complete staged script only. Leaves the draft in RAM. */
            if(n || !w->script || !w->upload || w->used!=w->expected)goto refuse;
            sprintf(value,"%08lx%08lx",w->used,w->checksum);
            break;
        case 'G':
            if(!w->upload || w->used!=w->expected || n!=8 ||
               !link_hex(data,8,&a) || a>w->used)goto refuse;
            i=(int)(w->used-a);
            link_reply(w,seq,'A',draft+a,i>LINK_CHUNK?LINK_CHUNK:i);
            return;
        case 'X':
            if(n!=8 || !link_hex(data,8,&a) || !a || a!=w->upload || !w->script ||
               w->used!=w->expected){error="wrong or incomplete script";goto refuse;}
            if(link_busy()){error="busy";goto refuse;}
            w->script=NULL;w->upload=0;
            if(!AW_ScriptFromSerial(draft,(long)w->used,a,value,sizeof(value))){error=value;goto refuse;}
            link_owned(1);
            sprintf(value,"accepted serial-%08lx.awdbg",a);
            break;
        case 'R': {
            aw_exec_batch_t *batch;
            if(w->script || n!=8 || !link_hex(data,8,&a) || !a || a!=w->upload ||
               w->used!=w->expected){error="wrong or incomplete draft";goto refuse;}
            if(link_busy()){error="busy";goto refuse;}
            w->upload=0; /* single use, including parser and executor refusals */
            batch=AW_ExecStage("","serial");
            if(!AW_ExecParseBatch(w->draft,0,batch,value,sizeof(value))){
                error=value;goto refuse;
            }
            strcpy(batch->source,"serial");
            if(!AW_ExecSubmit(batch)){error="executor refused";goto refuse;}
            link_owned(0);link_started(batch->id);
            sprintf(value,"accepted %s",batch->id);
            break;
        }
        case 'S':
            if(n)goto refuse;
            link_state(value,sizeof(value));
            break;
        case 'L':
            if(n)goto refuse;
            sprintf(value,"%08lx\n",w->logged);
            len=w->count<LINK_LOG?w->count:LINK_LOG;
            for(i=0;i<len;i++)
                value[9+i]=w->log[(w->index+LINK_HISTORY-len+i)%LINK_HISTORY];
            value[9+len]=0;link_read(w,w->logged);
            break;
        case 'M': /* explicit script export, separate from the log key space */
        case 'F':
            failure=op=='M'?link_macro_open(w,data,n):link_file_open(w,data,n);
            if(failure){error=failure;goto refuse;}
            sprintf(value,"%08lx",w->file_size);
            break;
        case 'J':
            if(!w->file || n!=8 || !link_hex(data,8,&a) || a!=w->file_at || a>=w->file_size)
                goto refuse;
            if(w->file_script && link_macro_busy()){
                link_file_close(w);error="recorder or executor busy";goto refuse;
            }
            b=w->file_size-a;
            if(b>LINK_REPLY)b=LINK_REPLY;
            if(fread(value,1,b,w->file)!=b){
                link_file_close(w);error="short file read";goto refuse;
            }
            if(w->file_script && memchr(value,0,b)){
                link_file_close(w);error="binary macro";goto refuse;
            }
            w->file_crc=link_crc(w->file_crc,value,(int)b);
            w->file_at+=b;
            link_reply(w,seq,'A',value,(int)b);
            return;
        case 'K':
            if(!w->file || n || w->file_at!=w->file_size)goto refuse;
            if(w->file_script && (link_macro_busy() || fseek(w->file,0,SEEK_END) || ftell(w->file)!=(long)w->file_size)){
                link_file_close(w);error="macro changed or busy";goto refuse;
            }
            link_file_close(w);
            sprintf(value,"%08lx",w->file_crc^0xffffffffUL);
            break;
        case 'D':
            if(!n){
                sprintf(value,"%08lx%08lx%08lx%08lx%d%d",w->logged,(unsigned long)w->count,
                        w->lines,w->discarded,w->lost,w->partial);
                break;
            }
            /* Absolute byte cursor, modulo 2^32. Never silently substitute
             * newer bytes if a slow client falls behind the ring. */
            if(n!=16 || !link_hex(data,8,&a) || !link_hex(data+8,8,&b)
               || !b || b>LINK_REPLY)goto refuse;
            a=(w->logged-a)&0xffffffffUL;
            if(a>(unsigned long)w->count || a<b){error="log range expired";goto refuse;}
            for(i=0;i<(int)b;i++)
                value[i]=w->log[(w->index+LINK_HISTORY-(int)a+i)%LINK_HISTORY];
            link_read(w,w->logged-a+b);
            link_reply(w,seq,'A',value,(int)b);
            return;
        default:goto refuse;
        }
    }
    link_reply(w,seq,'A',value,(int)strlen(value));
    return;
refuse:
    link_reply(w,seq,'E',error,(int)strlen(error));
}

static void link_byte(aw_link_t *w,char ch)
{
    unsigned long seq,check,v;
    int i,end;
    char *s=w->in;
    if(ch=='@'){w->receiving=1;w->n=0;return;}
    if(!w->receiving)return;
    if(ch!='\n'){
        if(w->n<(int)sizeof(w->in))s[w->n++]=ch;
        else w->receiving=0;
        return;
    }
    w->receiving=0;
    end=w->n-9;
    if(end<9 || (end-9)%2 || s[end]!='*' || !link_hex(s,8,&seq)
       || !link_hex(s+end+1,8,&check)
       || (link_crc(0xffffffffUL,s,end)^0xffffffffUL)!=check)return;
    for(i=9;i<end;i+=2){
        if(!link_hex(s+i,2,&v))return;
        s[9+(i-9)/2]=(char)v;
    }
    link_request(w,seq,s[8],s+9,(end-9)/2);
}
#endif
