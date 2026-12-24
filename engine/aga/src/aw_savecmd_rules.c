/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console save commands' rules (aw_savecmd.h, DBG-SAVE-LOAD-CONSOLE-75): a slot from its number or its label, the
 * manual slot dbg savegame writes, and the commands' fixed lines. No engine dependencies (tests/aga_savecmd_test.c). */
#include <stdio.h>
#include <string.h>
#include <limits.h>
#include "aw_savecmd.h"

static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
/* WORD's digits as a number 0..99 in *OUT (all of WORD digits, one or two of them); 0 when it is not */
static int small_number(const char *word,int *out)
{
    int n=0,digits=0;
    if(!word || !*word)return 0;
    for(;*word;word++){
        if(*word<'0' || *word>'9' || ++digits>2)return 0;
        n=n*10+*word-'0';
    }
    *out=n;return 1;
}
/* 1 when the first N characters of TEXT are NAME, any case */
static int starts(const char *text,const char *name,int n)
{
    int k;
    for(k=0;k<n;k++)if(!text[k] || lower((unsigned char)text[k])!=name[k])return 0;
    return 1;
}
int AW_SaveCmdSlot(const char *const *words,int count)
{
    char text[40];int used=0,i,k,n,number;
    if(!words || count<1 || count>2)return -1;
    /* the words joined without their space: "manual 2", "Manual2" and "MANUAL 2" read alike */
    for(i=0;i<count;i++){
        if(!words[i])return -1;
        for(k=0;words[i][k];k++){
            if(used>=(int)sizeof(text)-1)return -1;
            if(words[i][k]!=' ')text[used++]=words[i][k];
        }
    }
    text[used]=0;
    if(!used)return -1;
    if(small_number(text,&number))return number<AW_SAVE_SLOTS && count==1?number:-1;
    if(used==9 && starts(text,"quicksave",9))return 0;
    n=(int)strlen("manual");
    if(used>n && starts(text,"manual",n) && small_number(text+n,&number))
        return number>=AW_SAVE_MANUAL_FIRST && number<=AW_SAVE_MANUAL_LAST?number:-1;
    n=(int)strlen("autosave");
    if(used>n && starts(text,"autosave",n) && small_number(text+n,&number))
        return number>=1 && number<=AW_SAVE_SLOTS-AW_SAVE_AUTOSAVE_FIRST?number+AW_SAVE_AUTOSAVE_FIRST-1:-1;
    return -1;
}
int AW_SaveCmdFileWord(const char *word){return word && strlen(word)==4 && starts(word,"file",4);}
int AW_SaveCmdManualSlot(int asked,const unsigned char *used)
{
    int s;
    if(asked>=0)return asked>=AW_SAVE_MANUAL_FIRST && asked<=AW_SAVE_MANUAL_LAST?asked:-2;
    for(s=AW_SAVE_MANUAL_FIRST;s<=AW_SAVE_MANUAL_LAST;s++)if(!used || !used[s])return s;
    return -1;
}
int AW_SaveCmdManualLeft(const unsigned char *used)
{
    int s,left=0;
    for(s=AW_SAVE_MANUAL_FIRST;s<=AW_SAVE_MANUAL_LAST;s++)if(!used || !used[s])left++;
    return left;
}
/* TEXT added at OUT's end; 0 when it does not fit (OUT then holds what fitted, never cut in the middle of a write) */
static int add(char *out,int size,int *at,const char *text)
{
    int n=(int)strlen(text);
    if(*at+n>=size)return 0;
    memcpy(out+*at,text,(size_t)n+1);*at+=n;
    return 1;
}
int AW_SaveCmdDescribe(char *out,int size,const aw_slot_info_t *info)
{
    char part[160],label[16],file[40];int at=0,ok;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!info)return 0;
    if(info->slot<0){   /* a named file's save */
        if(!info->file[0])return 0;
        snprintf(part,sizeof(part),"file %.47s",info->file);ok=add(out,size,&at,part);
    }else{
        AW_SaveSlotLabel(info->slot,label,sizeof(label));
        if(!label[0])return 0;
        snprintf(part,sizeof(part),"slot %d (%s)",info->slot,label);ok=add(out,size,&at,part);
        if(info->generation>=0 && AW_SaveSlotFile(file,sizeof(file),info->profile,info->slot,info->generation)){
            snprintf(part,sizeof(part)," file %s",file);ok=ok && add(out,size,&at,part);
        }
    }
    if(info->character[0]){
        if(info->level>0)snprintf(part,sizeof(part),"; character %.31s, level %d",info->character,info->level);
        else snprintf(part,sizeof(part),"; character %.31s",info->character);
        ok=ok && add(out,size,&at,part);
    }
    if(info->has_time){
        if(info->date[0])snprintf(part,sizeof(part),"; game %.47s (%02d:%02d, day %ld)",info->date,info->hour,info->minute,
                                  info->days+1);
        else snprintf(part,sizeof(part),"; game %02d:%02d, day %ld",info->hour,info->minute,info->days+1);
        ok=ok && add(out,size,&at,part);
    }else ok=ok && add(out,size,&at,"; game time unknown");
    if(info->map[0]){
        if(info->title[0])snprintf(part,sizeof(part),"; map %.15s (%.63s)",info->map,info->title);
        else snprintf(part,sizeof(part),"; map %.15s",info->map);
        ok=ok && add(out,size,&at,part);
    }
    if(info->cell[0]){snprintf(part,sizeof(part),"; cell %.95s",info->cell);ok=ok && add(out,size,&at,part);}
    if(info->region[0]){snprintf(part,sizeof(part),"; region %.63s",info->region);ok=ok && add(out,size,&at,part);}
    if(info->map[0]){
        snprintf(part,sizeof(part),"; local XYZ %ld %ld %ld",(long)info->position[0],(long)info->position[1],
                 (long)info->position[2]);
        ok=ok && add(out,size,&at,part);
    }
    if(!ok){out[0]=0;return 0;}
    return at;
}
int AW_SaveCmdLine(char *out,int size,const char *command,const char *what,const aw_slot_info_t *info,const char *tail)
{
    char head[48];int at=0,n;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!command || !info)return 0;
    snprintf(head,sizeof(head),"dbg %.20s: %.12s%s",command,what?what:"",what?" ":"");
    if(!add(out,size,&at,head))return 0;
    n=AW_SaveCmdDescribe(out+at,size-at,info);
    if(!n){out[0]=0;return 0;}
    at+=n;
    if(tail && !add(out,size,&at,tail)){out[0]=0;return 0;}
    return at;
}

/* ---- dbg savecheck's rules (aw_savecmd.h) */
const char *AW_SaveCheckPartName(int part)
{
    static const char *const names[AW_SAVECHECK_PARTS]={"place","bars","character","inventory","journal","globals",
        "objects","actors","levelled","packages","spells","effects","standing","clock"};
    return part>=0 && part<AW_SAVECHECK_PARTS?names[part]:"";
}
uint32_t AW_SaveCheckBytes(uint32_t h,const void *data,unsigned long n)
{
    const unsigned char *p=(const unsigned char *)data;
    while(n--){h^=*p++;h*=16777619U;}
    return h;
}
uint32_t AW_SaveCheckInt(uint32_t h,long value)
{
    unsigned char b[4];uint32_t v=(uint32_t)value;   /* the same bytes on the Amiga and the host */
    b[0]=(unsigned char)(v>>24);b[1]=(unsigned char)(v>>16);b[2]=(unsigned char)(v>>8);b[3]=(unsigned char)v;
    return AW_SaveCheckBytes(h,b,4);
}
uint32_t AW_SaveCheckText(uint32_t h,const char *text)
{
    if(!text)text="";
    return AW_SaveCheckBytes(h,text,strlen(text)+1);
}
long AW_SaveCheckRound(float value,float step)
{
    double q;
    if(value!=value || step<=0.0f)return LONG_MIN;
    q=(double)value/(double)step;
    if(q>2.0e9 || q<-2.0e9)return LONG_MIN;
    return q<0.0?-(long)(-q+0.5):(long)(q+0.5);
}
int AW_SaveCheckVerdict(char *out,int size,const aw_savecheck_t *mark,const aw_savecheck_t *now)
{
    char names[160],clock[96];int part,differ=0,at=0,clock_bad=0,n;long on=0;
    if(size<=0)return -1;
    if(!mark || !mark->valid || !now || !now->valid){
        snprintf(out,(size_t)size,"no mark to compare with (a console save marks its slot or file, its load compares "
                 "with it; dbg savecheck mark marks now)");
        return -1;
    }
    names[0]=0;
    for(part=0;part<AW_SAVECHECK_PARTS;part++){
        int bad;
        if(part==AW_SAVECHECK_CLOCK){
            if((mark->minutes<0)!=(now->minutes<0))bad=1;
            else if(mark->minutes<0)bad=0;
            else{on=now->minutes-mark->minutes;bad=on<0 || on>AW_SAVECHECK_CLOCK_MINUTES;}
            clock_bad=bad;
        }else bad=mark->hash[part]!=now->hash[part];
        if(!bad)continue;
        differ++;
        n=snprintf(names+at,sizeof(names)-(size_t)at,"%s%s",at?", ":"",AW_SaveCheckPartName(part));
        if(n<0 || at+n>=(int)sizeof(names))at=(int)sizeof(names)-1;else at+=n;
    }
    if(mark->minutes<0 || now->minutes<0)
        snprintf(clock,sizeof(clock),"the clock %s",mark->minutes<0 && now->minutes<0?"not started on either":
                 "known on one side only");
    else if(clock_bad && on<0)snprintf(clock,sizeof(clock),"the clock %ld game minutes BEFORE the mark",-on);
    else if(clock_bad)snprintf(clock,sizeof(clock),"the clock %ld game minutes on (more than %d)",on,
                               AW_SAVECHECK_CLOCK_MINUTES);
    else snprintf(clock,sizeof(clock),"the clock %ld game minutes on",on);
    if(!differ)snprintf(out,(size_t)size,"all %d parts equal to %.63s; %s",AW_SAVECHECK_PARTS,mark->what,clock);
    else snprintf(out,(size_t)size,"%d of %d parts differ from %.63s: %s; %s",differ,AW_SAVECHECK_PARTS,mark->what,names,
                  clock);
    return differ;
}
/* ---- dbg savecheck list's rules (aw_savecmd.h, SAVE-LOAD-EQUIVALENCE-REGRESSION-76) */
const char *AW_SaveCheckListPartName(int part)
{
    if(part==AW_SAVECHECK_LIST_LOCALS)return "locals";
    return part>=0 && part<AW_SAVECHECK_PARTS?AW_SaveCheckPartName(part):"";
}
static int same_word(const char *a,const char *b)
{
    for(;*a && *b;a++,b++){
        int x=*a>='A' && *a<='Z'?*a+32:*a,y=*b>='A' && *b<='Z'?*b+32:*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
int AW_SaveCheckListPart(const char *word)
{
    int part;
    if(!word || !*word)return -1;
    for(part=0;part<AW_SAVECHECK_LIST_PARTS;part++)if(same_word(word,AW_SaveCheckListPartName(part)))return part;
    return -1;
}
int AW_SaveCheckListLabel(const char *label)
{
    int n;
    if(!label)return 0;
    for(n=0;label[n];n++){
        char c=label[n];
        if(n>=AW_SAVECHECK_LABEL_MAX || !((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' ||
                                          c=='_'))return 0;
    }
    return n>0;
}
/* SEP (as it is) and TEXT (a '|' or a control character in it as '_') onto OUT at *AT; 0 when it did not fit (OUT
 * ended there) */
static int list_add(char *out,int size,int *at,const char *sep,const char *text)
{
    for(;*sep;sep++){
        if(*at>=size-1){out[size-1]=0;return 0;}
        out[(*at)++]=*sep;
    }
    for(;text && *text;text++){
        unsigned char c=(unsigned char)*text;
        if(*at>=size-1){out[size-1]=0;return 0;}
        out[(*at)++]=c=='|' || c<32 || c==127?'_':(char)c;
    }
    out[*at]=0;
    return 1;
}
int AW_SaveCheckListLine(char *out,int size,const char *part,const char *key,const char *fields)
{
    int at=0;
    if(!out || size<=0)return 0;
    out[0]=0;
    return list_add(out,size,&at,"sc|",part) && list_add(out,size,&at,"|",key) && list_add(out,size,&at,"|",fields);
}
