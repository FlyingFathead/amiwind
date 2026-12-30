/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Pit-only two-peer wire v1. No console command, script, chat or path opcodes.
 * One COBS frame per message. A CRC detects line noise, it is not authentication.
 * All integers little-endian. Use only on a dedicated local link. */
#include <string.h>
#include "aw_coord.h"
#include "aw_pit_wire.h"
#define TAG 0xd1
enum { OFFER=1, READY, CONTROL, SNAPSHOT, RESULT_ACK, TAUNT };
/* 12 header bytes, two 16-bit fields, CRC and COBS with its delimiter. */
enum { TAUNT_BYTES=20, TAUNT_SLOTS=20, TAUNT_SECONDS=3 };
static unsigned int get16(const unsigned char *b){return b[0]+256u*b[1];}
static unsigned long get32(const unsigned char *b){return get16(b)+65536UL*get16(b+2);}
static int signed16(const unsigned char *b){int n=(int)get16(b);return n>32767?n-65536:n;}
static void put16(unsigned char *b,unsigned int n){b[0]=(unsigned char)n;b[1]=(unsigned char)(n>>8);}
static void put32(unsigned char *b,unsigned long n){put16(b,(unsigned int)n);put16(b+2,(unsigned int)(n>>16));}
static unsigned int check(const unsigned char *b,int n){
    unsigned int x=0xffff;int j;
    while(n--){x^=(unsigned int)*b++<<8;
        for(j=0;j<8;j++)x=((x<<1)^((x&0x8000)?0x1021:0))&65535u;}
    return x;
}
static int write_frame(unsigned char *out,unsigned char *raw,int n){
    int mark=0,k=1,i;
    put16(raw+n,check(raw,n));
    for(i=0;i<n+2;i++){
        if(raw[i])out[k++]=raw[i];
        else{out[mark]=(unsigned char)(k-mark);mark=k++;}
    }
    out[mark]=(unsigned char)(k-mark);out[k++]=0;return k;
}
static int read_frame(unsigned char *b,const unsigned char *in,int n){
    int i=0,k=0,e;
    while(i<n){
        e=i+in[i];if(e>n || e<=i)return 0;
        ++i;while(i<e)b[k++]=in[i++];
        if(i<n)b[k++]=0;
    }
    return k>=14 && get16(b+k-2)==check(b,k-2)?k-2:0;
}
static int encode_player(unsigned char *b,const aw_duel_player_t *a){
    int i;
    for(i=0;i<3;i++){
        if(!(a->pos[i]>=-AW_COORD_BOUND && a->pos[i]<=AW_COORD_BOUND))return 0;
        AW_Coord24Encode(a->pos[i],b+3*i);
    }
    if(!(a->health>=0 && a->health<=4095 && a->fatigue>=-2047 && a->fatigue<=2047)
       || a->pitch < -16384 || a->pitch > 16384)return 0;
    put16(b+9,a->yaw);put16(b+11,(unsigned short)a->pitch);
    put16(b+13,(unsigned int)(a->health*16+0.5f));
    put16(b+15,(unsigned short)(int)(a->fatigue*16));
    b[17]=(unsigned char)((!!a->attacking)+2*(!!a->blocking)+4*(!!a->knocked)+8*(!!a->dead));
    return 1;
}
static int decode_player(aw_duel_player_t *a,const unsigned char *b){
    int i;
    for(i=0;i<3;i++){
        a->pos[i]=AW_Coord24Decode(b+3*i);
        if(a->pos[i]<-AW_COORD_BOUND || a->pos[i]>AW_COORD_BOUND)return 0;
    }
    a->yaw=(unsigned short)get16(b+9);a->pitch=(short)signed16(b+11);
    a->health=get16(b+13)/16.0f;a->fatigue=signed16(b+15)/16.0f;
    a->attacking=b[17]&1;a->blocking=(b[17]>>1)&1;
    a->knocked=(b[17]>>2)&1;a->dead=(b[17]>>3)&1;
    return b[17]<16 && a->pitch>=-16384 && a->pitch<=16384;
}
int AW_PitStart(aw_pit_link_t *p,int host,const char *scene,unsigned long nonce,
                unsigned long id,double now){
    if(!p)return 0;
    memset(p,0,sizeof(*p));
    if(!scene || strcmp(scene,"vai000") || !nonce || nonce>0xffffffffUL || !id ||
       id>0xffffffffUL || AW_COORD_BYTES!=3 || (host!=0 && host!=1))return 0;
    p->taunt_tx_at=p->taunt_rx_at=now;
    p->host=host;p->data=id;p->local=nonce;p->status=AW_PIT_WAIT;p->last=now;
    return 1;
}
int AW_PitPoll(aw_pit_link_t *p,double now){
    double dt=now-p->last;
    if(p->status==AW_PIT_WAIT || p->status==AW_PIT_PLAY){
        if(dt<0 || dt>=(p->status==AW_PIT_WAIT?30.0:2.0)){
            p->status=AW_PIT_LOST;p->have_input=0;p->remote_press=0;memset(&p->remote,0,sizeof(p->remote));
        }
    }
    return p->status;
}
int AW_PitTakeInput(aw_pit_link_t *p,aw_duel_input_t *out){
    if(!p || !out || !p->host || p->status!=AW_PIT_PLAY || !p->have_input)return 0;
    *out=p->remote;
    if(p->remote_press)out->held|=AW_DUEL_ATTACK;
    p->remote_press=0;
    return 1;
}
int AW_PitTaunt(aw_pit_link_t *p,const unsigned short voice[2],double now){
    if(!p || !voice || voice[0]>=TAUNT_SLOTS || p->status!=AW_PIT_PLAY ||
       p->taunt_queued || !(now>=p->taunt_tx_at))return 0;
    p->taunt_out[0]=voice[0];p->taunt_out[1]=voice[1];
    p->taunt_queued=1;p->taunt_tx_at=now+TAUNT_SECONDS;
    return 1;
}
int AW_PitTakeTaunt(aw_pit_link_t *p,unsigned short voice[2]){
    if(!p || !voice || p->status!=AW_PIT_PLAY || !p->taunt_ready)return 0;
    voice[0]=p->taunt_in[0];voice[1]=p->taunt_in[1];p->taunt_ready=0;
    return 1;
}
int AW_PitSend(aw_pit_link_t *p,const aw_duel_input_t *local,const aw_duel_state_t *s,
               unsigned char out[AW_PIT_FRAME]){
    unsigned char b[AW_PIT_FRAME];int n;
    if(p->status==AW_PIT_WAIT){
        if(!p->host && !p->peer)return 0;
        b[1]=p->host?OFFER:READY;
        put32(b+12,p->data);n=16;
    }else if(p->status==AW_PIT_PLAY || p->status==AW_PIT_RESULT){
        if(p->host){
            if(!s || s->phase<AW_DUEL_PLAY || s->phase>AW_DUEL_DRAW ||
               !encode_player(b+17,&s->player[0]) || !encode_player(b+35,&s->player[1]))return -1;
            b[1]=SNAPSHOT;put32(b+12,s->tick);b[16]=s->phase;n=53;
            if(s->phase!=AW_DUEL_PLAY){p->status=AW_PIT_RESULT;p->view=*s;}
        }else if(p->status==AW_PIT_RESULT){
            b[1]=RESULT_ACK;put32(b+12,p->view.tick);n=16;
        }else{
            if(!local || !AW_DuelInputValid(local))return -1;
            b[1]=CONTROL;b[12]=(unsigned char)(local->forward+127);b[13]=(unsigned char)(local->side+127);
            put16(b+14,local->yaw);put16(b+16,(unsigned short)local->pitch);
            b[18]=(unsigned char)local->held;n=19;
        }
    }else return 0;
    b[0]=TAG;put32(b+2,p->local);put32(b+6,p->peer);put16(b+10,++p->sent);
    n=write_frame(out,b,n);
    /* Append once. Same source, destination and sequence as the play frame.
     * Old peers ignore the extra frame. Never replace or retry gameplay. */
    if(p->taunt_queued){
        p->taunt_queued=0;
        if(p->status==AW_PIT_PLAY && n+TAUNT_BYTES<=AW_PIT_FRAME){
            b[1]=TAUNT;put16(b+12,p->taunt_out[0]);put16(b+14,p->taunt_out[1]);
            n+=write_frame(out+n,b,16);
        }
    }
    return n;
}
static void receive_one(aw_pit_link_t *p,double now){
    unsigned char b[AW_PIT_FRAME];unsigned long peer,to;unsigned int seq,delta;int n;
    int window=p->taunt_window;
    p->taunt_window=0;
    n=read_frame(b,p->wire,p->used);
    if(!n || b[0]!=TAG)return;
    peer=get32(b+2);to=get32(b+6);seq=get16(b+10);
    if(!peer || (p->peer && peer!=p->peer))return;
    if(b[1]==TAUNT){
        /* Only the immediately preceding accepted play packet opens this
         * window. No change to control, snapshot, sequence or timeout. */
        if(window && p->status==AW_PIT_PLAY && n==16 && to==p->local && seq==p->seen &&
           !p->taunt_ready && now>=p->taunt_rx_at && get16(b+12)<TAUNT_SLOTS){
            p->taunt_in[0]=(unsigned short)get16(b+12);p->taunt_in[1]=(unsigned short)get16(b+14);
            p->taunt_ready=1;p->taunt_rx_at=now+TAUNT_SECONDS;
        }
        return;
    }
    delta=(seq-p->seen)&65535u;
    if(p->received && (!delta || delta>=32768u))return;
    if(p->status==AW_PIT_WAIT && (p->host?b[1]==READY:b[1]==OFFER)){
        if(n!=16 || to!=(p->host?p->local:0))return;
        if(get32(b+12)!=p->data){p->status=AW_PIT_MISMATCH;return;}
        p->peer=peer;
        if(p->host)p->status=AW_PIT_PLAY;
    }else if(!p->peer || to!=p->local)return;
    else if(p->host && p->status==AW_PIT_PLAY && b[1]==CONTROL && n==19){
        aw_duel_input_t m;
        if(b[12]==255 || b[13]==255)return;
        m.forward=(signed char)(b[12]-127);m.side=(signed char)(b[13]-127);
        m.yaw=(unsigned short)get16(b+14);m.pitch=(short)signed16(b+16);m.held=b[18];m.tap=0;
        if(!AW_DuelInputValid(&m))return;
        /* A later packet replaces the input, so a press released before the host's next step would vanish.
         * Keep the press until the host takes it (AW_PitTakeInput). */
        if(m.held&AW_DUEL_ATTACK)p->remote_press=1;
        p->remote=m;p->have_input=1;
    }else if(!p->host && (p->status==AW_PIT_WAIT || p->status==AW_PIT_PLAY)
             && b[1]==SNAPSHOT && n==53){
        aw_duel_state_t s;
        s.tick=get32(b+12);s.phase=b[16];
        if(s.phase<AW_DUEL_PLAY || s.phase>AW_DUEL_DRAW || s.tick<p->view.tick ||
           !decode_player(&s.player[0],b+17) || !decode_player(&s.player[1],b+35))return;
        p->view=s;p->status=s.phase==AW_DUEL_PLAY?AW_PIT_PLAY:AW_PIT_RESULT;
    }else if(p->host && p->status==AW_PIT_RESULT && b[1]==RESULT_ACK &&
             n==16 && get32(b+12)==p->view.tick)p->confirmed=1;
    else return;
    p->taunt_window=(b[1]==CONTROL || b[1]==SNAPSHOT) && p->status==AW_PIT_PLAY;
    p->seen=(unsigned short)seq;p->received=1;p->last=now;
}
void AW_PitFeed(aw_pit_link_t *p,const unsigned char *data,int bytes,double now){
    int i;
    if(AW_PitPoll(p,now)==AW_PIT_LOST)return;
    for(i=0;i<bytes;i++){
        if(!data[i]){
            if(!p->bad && p->used)receive_one(p,now);
            else p->taunt_window=0;
            p->used=p->bad=0;
        }else if(p->used>=AW_PIT_FRAME)p->bad=1;
        else if(!p->bad)p->wire[p->used++]=data[i];
    }
}
