/* SPDX-License-Identifier: GPL-2.0-or-later
 * Logical log names only. No directory, device or filename supplied by a peer.
 * One bounded, explicit disk read per request. The live stream never calls this. */
static void link_file_close(aw_link_t *w)
{
    if(w->file)fclose(w->file);
    w->file=NULL;w->file_script=0;
}

static int link_macro_busy(void){return AW_RecorderActive() || link_busy();}

/* The local game launch must name this exact macro. No directory listing,
 * device paths, alternate suffixes, or recursive calls into nested files.
 * The operator keeps the game-owned awdbg tree on a trusted volume. */
static const char *link_macro_open(aw_link_t *w,const char *key,int n)
{
    char option[80],path[256];
    int i,k,folder=1,segment=0;
    long end;
    const char *sep;
    if(n<3 || n>57)return "bad macro name";
    for(i=0;i<n;i++){
        char c=key[i];
        if(c=='/'){
            if(!segment)return "bad macro name";
            folder=0;segment=0;continue;
        }
        if(!(c>='a' && c<='z') && (folder || (!(c>='A' && c<='Z') &&
           !(c>='0' && c<='9') && c!='_' && c!='-')))return "bad macro name";
        segment++;
    }
    if(folder || !segment)return "bad macro name";
    k=snprintf(option,sizeof(option),"-awserialexport=%.*s",n,key);
    if(k<1 || k>=(int)sizeof(option) || !COM_CheckParm(option))return "macro not enabled at startup";
    if(link_macro_busy())return "recorder or executor busy";
    if(!com_gamedir[0])return "no game folder";
    sep=com_gamedir[strlen(com_gamedir)-1]==':'?"":"/";
    k=snprintf(path,sizeof(path),"%s%sawdbg/%.*s.awdbg",com_gamedir,sep,n,key);
    if(k<1 || k>=(int)sizeof(path) || !(w->file=fopen(path,"rb")))return "macro unavailable";
    if(fseek(w->file,0,SEEK_END) || (end=ftell(w->file))<1 || end>65536L ||
       fseek(w->file,0,SEEK_SET)){
        link_file_close(w);return "macro unavailable or outside 1..65536 bytes";
    }
    w->file_size=(unsigned long)end;w->file_at=0;w->file_crc=0xffffffffUL;w->file_script=1;
    return NULL;
}

static const char *link_file_open(aw_link_t *w,const char *key,int n)
{
    char path[256],rel[64],name[27];
    int i,k;
    long end;
    size_t root=strlen(com_gamedir);
    const char *sep=root && com_gamedir[root-1]!=':'?"/":"";
    link_file_close(w);
    if(n==8 && !memcmp(key,"qconsole",8)){
        /* Match Con_DebugLog's spelling exactly. */
        k=snprintf(path,sizeof(path),"%s/qconsole.log",com_gamedir);
    }else if(n==7 && !memcmp(key,"profile",7)){
        k=snprintf(path,sizeof(path),"walk-profile.csv");
    }else{
        if(n<3 || n>28 || key[1]!=':')return "unknown log";
        for(i=2;i<n;i++){
            char c=key[i];
            if(!(c>='a' && c<='z') && !(c>='A' && c<='Z') &&
               !(c>='0' && c<='9') && c!='-' && c!='_')return "bad segment";
            name[i-2]=c;
        }
        name[n-2]=0;
        if(key[0]=='w'){
            if(aw_trail_on)return "stop writemap first";
            snprintf(rel,sizeof(rel),"logs/writemap/%s.csv",name);
        }else{
            if(aw_logtofile_open)return "close logtofile first";
            if(key[0]=='l')snprintf(rel,sizeof(rel),"logs/%s.log",name);
            else if(key[0]=='c')snprintf(rel,sizeof(rel),"logs/%s/combat.csv",name);
            else if(key[0]=='f')snprintf(rel,sizeof(rel),"logs/%s/frames.csv",name);
            else return "unknown log";
        }
        k=snprintf(path,sizeof(path),"%s%s%s",com_gamedir,sep,rel);
    }
    if(k<0 || k>=(int)sizeof(path) || !(w->file=fopen(path,"rb")))return "log unavailable";
    if(fseek(w->file,0,SEEK_END) || (end=ftell(w->file))<0 || end>0x7fffffffL ||
       fseek(w->file,0,SEEK_SET)){
        link_file_close(w);return "log seek failed";
    }
    w->file_size=(unsigned long)end;w->file_at=0;w->file_crc=0xffffffffUL;
    return NULL;
}
