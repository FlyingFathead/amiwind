/* SPDX-License-Identifier: GPL-2.0-or-later
 * The top-level .awdbg reader. Nested macro files remain ordinary files.
 * Serial owns a separate immutable copy through the last checked part. */
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
static char *serial_text;
static long serial_size,serial_at;
static int serial_eof;
static char serial_path[]="<serial>";
static FILE *script_open(const char *path)
{
    if(path!=serial_path)return fopen(path,"rb");
    serial_at=0;serial_eof=0;
    return NULL; /* the RAM stream has no file handle */
}
static int script_missing(FILE *f,const char *path){return !f && (path!=serial_path || !serial_text);}
static char *script_gets(char *out,int size,FILE *f)
{
    int n=0;
    if(f)return fgets(out,size,f);
    while(n<size-1){
        if(serial_at==serial_size){serial_eof=1;break;}
        out[n++]=serial_text[serial_at++];
        if(out[n-1]=='\n')break;
    }
    out[n]=0;
    return n?out:NULL;
}
static int script_seek(FILE *f,long at,int origin)
{
    if(f)return fseek(f,at,origin);
    if(origin==SEEK_END)at+=serial_size;
    if(at<0 || at>serial_size)return -1;
    serial_at=at;serial_eof=0;return 0;
}
#define script_tell(f) ((f)?ftell(f):serial_at)
#define script_eof(f) ((f)?feof(f):serial_eof)
#define script_error(f) ((f)?ferror(f):0)
#define script_close(f) ((f)?fclose(f):0)
#else
#define script_open(path) fopen(path,"rb")
#define script_missing(f,path) (!(f))
#define script_gets fgets
#define script_seek fseek
#define script_tell ftell
#define script_eof feof
#define script_error ferror
#define script_close fclose
#endif
