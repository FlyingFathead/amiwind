/* SPDX-License-Identifier: GPL-2.0-or-later
 * A character's save slots: the file of a slot's generation and the slot's label, the one mapping the save writer and
 * reader (aw_save.c path, AW_SaveWrite), the save menu and the console's save commands (aw_savecmd.c,
 * DBG-SAVE-LOAD-CONSOLE-75) all take, so a line naming a slot's file names the file the game reads.
 *   slot 0       the quicksave            "Quicksave"     saves/pXXXXXXXX/m00a.aws, m00b.aws
 *   slots 1-4    the manual saves         "Manual N"      saves/pXXXXXXXX/m0Na.aws, m0Nb.aws
 *   slots 5-20   the autosaves            "Autosave N"    saves/pXXXXXXXX/a0Na.aws ... a16b.aws (N = slot - 4)
 * PROFILE is the character's folder number (aw_save.c make_profile), GENERATION 0 the a file and 1 the b file: a save
 * writes the generation not holding the newest save, so a failed write never touches the one before it. */
#ifndef AW_SAVESLOT_H
#define AW_SAVESLOT_H
#include <stdio.h>
#include <stdint.h>
#define AW_SAVE_SLOTS 21
#define AW_SAVE_MANUAL_FIRST 1
#define AW_SAVE_MANUAL_LAST 4
#define AW_SAVE_AUTOSAVE_FIRST 5
/* the slot's file under the game folder into OUT ("saves/p0000abcd/m02a.aws"); 0 for a slot or generation out of range,
 * no profile, or no room */
static __inline__ int AW_SaveSlotFile(char *out,int size,uint32_t profile,int slot,int generation)
{
    int n;
    if(size<1)return 0;
    out[0]=0;
    if(!profile || slot<0 || slot>=AW_SAVE_SLOTS || generation<0 || generation>1)return 0;
    n=snprintf(out,(size_t)size,"saves/p%08lx/%c%02ld%c.aws",(unsigned long)profile,slot<AW_SAVE_AUTOSAVE_FIRST?'m':'a',
               (long)(slot<AW_SAVE_AUTOSAVE_FIRST?slot:slot-(AW_SAVE_AUTOSAVE_FIRST-1)),generation?'b':'a');
    if(n<=0 || n>=size){out[0]=0;return 0;}
    return 1;
}
/* A save in a named file (the console's dbg savegame file NAME, DBG-SAVE-LOAD-CONSOLE-75): the same bytes as a slot's
 * save, in the game folder's saves/files/NAME.aws, to fetch from the emulator's disk and inspect. NAME is 1 to
 * AW_SAVE_FILE_NAME_MAX letters, digits, '-' and '_' (no dot, no slash, no colon, no space: never a path, never outside
 * that folder). The folder sits beside the characters' pXXXXXXXX folders, which the load menu reads (it lists only
 * names of a 'p' and eight hex digits). */
#define AW_SAVE_FILE_FOLDER "saves/files"
#define AW_SAVE_FILE_NAME_MAX 24
/* NAME's file under the game folder into OUT ("saves/files/run-12.aws"); 0 when NAME is not such a name or OUT is too
 * small */
static __inline__ int AW_SaveFileName(char *out,int size,const char *name)
{
    int n,k;
    if(size<1)return 0;
    out[0]=0;
    if(!name)return 0;
    for(k=0;name[k];k++){
        char c=name[k];
        if(k>=AW_SAVE_FILE_NAME_MAX)return 0;
        if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' || c=='_'))return 0;
    }
    if(!k)return 0;
    n=snprintf(out,(size_t)size,"%s/%s.aws",AW_SAVE_FILE_FOLDER,name);
    if(n<=0 || n>=size){out[0]=0;return 0;}
    return 1;
}
/* the slot's label as the save menu shows it ("Quicksave", "Manual 2", "Autosave 3"); "" out of range */
static __inline__ void AW_SaveSlotLabel(int slot,char *out,int size)
{
    if(size<1)return;
    out[0]=0;
    if(slot<0 || slot>=AW_SAVE_SLOTS || size<12)return;
    if(!slot)snprintf(out,(size_t)size,"Quicksave");
    else if(slot<AW_SAVE_AUTOSAVE_FIRST)snprintf(out,(size_t)size,"Manual %ld",(long)slot);
    else snprintf(out,(size_t)size,"Autosave %ld",(long)(slot-(AW_SAVE_AUTOSAVE_FIRST-1)));
}
#endif
