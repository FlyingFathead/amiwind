/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SCRIPTPATH_H
#define AW_SCRIPTPATH_H
#include "aw_editdisk.h"
/* Shared file rules for editor and explicit run/loadfile/call. */
static inline const char *leaf_of(const char *path)
{
    const char *p=strrchr(path,'/');
    if(!p)p=strchr(path,':');
    return p?p+1:path;
}
static inline int path_ok(const char *path)
{
    const char *p,*colon=strchr(path,':');
    if(!*path || *path=='/' || *path==':' || strstr(path,"//") || strstr(path,".."))return 0;
    if(colon && (colon[1]=='/' || strchr(colon+1,':') || strchr(path,'/')!=strchr(colon+1,'/')))return 0;
    for(p=path;*p;p++){
        if((unsigned char)*p<32 || strchr("\\\"*?#|;<>",*p))return 0;
        if(*p=='.' && (p==path || p[-1]=='/' || p[-1]==':'))return 0;
    }
    return 1;
}
static inline void drive_case(char *name)
{
    if(!Q_strncasecmp(name,"df",2) && name[2]>='0' && name[2]<='9' && name[3]==':'){
        name[0]='D';name[1]='F';
    }
}
static inline int script_suffix(const char *s)
{
    const char *dot=strrchr(s,'.');
    return dot && (!Q_strcasecmp((char *)dot,".awdbg") || !Q_strcasecmp((char *)dot,".txt"));
}
static inline const char *disk_error(const char *fallback)
{
    int code=errno;
#ifdef AMIGA
    LONG dos=IoErr();
    if(dos==ERROR_NO_DISK || dos==ERROR_DEVICE_NOT_MOUNTED)return "No disk or volume not mounted";
    if(dos==ERROR_NOT_A_DOS_DISK)return "Not an AmigaDOS disk";
    if(dos==ERROR_DISK_FULL)return "Disk full";
    if(dos==ERROR_DISK_WRITE_PROTECTED || dos==ERROR_WRITE_PROTECTED)return "Disk write-protected";
    if(dos==ERROR_DISK_NOT_VALIDATED)return "Disk not validated";
#else
    if(code==ENODEV || code==ENXIO || code==ENOMEDIUM)return "No disk or volume not mounted";
#endif
    if(code==ENOSPC)return "Disk full";
    if(code==EROFS || code==EACCES)return "Disk write-protected";
    return fallback;
}
static inline int filesystem_path(const char *path)
{
#ifdef AMIGA
    const char *sep=strchr(path,':');
    if(sep){
        char root[MAX_OSPATH];int n=(int)(sep+1-path);
        memcpy(root,path,n);root[n]=0;
        if(!IsFileSystem((CONST_STRPTR)root))return 0;
    }
#else
    (void)path;
#endif
    return 1;
}
/* An explicit device name is never searched for in the library or remote
 * folder. Keep the complete name for every subsequent part of the script. */
static inline const char *volume_name(const char *input,char *out,int size)
{
    const char *leaf=leaf_of(input),*dot=strrchr(leaf,'.'),*p,*q;
    int n;
    if(!path_ok(input) || !*leaf || !strchr(input,':'))return "Use NAME or VOLUME:NAME";
    if(dot && !script_suffix(leaf))return "Use .awdbg or .txt";
    n=snprintf(out,size,"%s%s",input,dot?"":".awdbg");
    if(n<0 || n>=size)return "Path too long";
    for(p=strchr(out,':')+1;(q=strchr(p,'/'))!=NULL;p=q+1)
        if(q-p>30)return "Folder name over 30";
    if(strlen(leaf_of(out))>30)return "Name over 30 including suffix";
    drive_case(out);
    return NULL;
}
#endif
