/* SPDX-License-Identifier: GPL-2.0-or-later
 * Bounded single-skin aliases stream into the final relocatable cache block.
 * Multiple ordinary frames are supported. Other legal formats retain the
 * generic loader. With aw_alias_single_pass 0 the complete member is validated
 * in a first pass before a cache is admitted. With 1 (default) only the header
 * and skin kind are read first; the decoding pass performs the same checks,
 * so each file is read once. A frame group found while decoding releases the
 * cache block and falls back to the generic loader, as the first pass would.
 * Loading callbacks may move/evict cache blocks: use offsets across reads and
 * abort cleanly on eviction, never retain a pointer across a callback. */
/* Registered in Host_InitLocal; 0 restores the separate validation pass. */
cvar_t aw_alias_single_pass = {"aw_alias_single_pass","1",true};
typedef struct {
    FILE *file,*held;   /* held: the member while file is a shared skin's file (AW_AliasStreamSharedSkin) */
    long left;
    model_t *mod;
    int allocated, total, used;
    int crc_on;         /* the decoding pass of an extended model (past AW_ALIAS_NORMAL_VERTS): CRC-32 of the member */
    unsigned int crc;
    int packed;         /* the member's bytes behind its header are packed (aw_blockfile.h aw_modelpack_t) */
    long at;            /* packed: the next of them */
    jmp_buf *unpack;    /* where the load ends when they cannot be had (AW_AliasStreamUnpack) */
} aw_alias_stream_t;

static void AW_AliasStreamClose(aw_alias_stream_t *s) {
    if(s->packed)aw_modelpack->close();
    s->packed=0;fclose(s->file);s->file=NULL;
}
/* everything the load holds given back; the model still needs loading */
static void AW_AliasStreamDrop(aw_alias_stream_t *s) {
    if(s->packed){aw_modelpack->close();s->packed=0;}
    if(s->held){fclose(s->held);s->held=NULL;}
    if(s->file){fclose(s->file);s->file=NULL;}
    if(s->allocated && s->mod->cache.data)Cache_Free(&s->mod->cache);
    s->allocated=0;s->mod->needload=NL_NEEDS_LOADED;
}
/* The packed bytes cannot be had: no memory for the unpacker, a damaged or cut file, a failed read. A good file meets the first of
 * them too, so this never ends the program: Mod_TryStreamAlias returns -1. */
static void AW_AliasStreamUnpack(aw_alias_stream_t *s) {
    AW_AliasStreamDrop(s);
    longjmp(*s->unpack,1);
}
/* What the model says of itself does not hold. On a packed one that may be the file's damage (its true length stands outside the
 * checksums, and shows here first), so it ends as one that cannot be unpacked. */
static void AW_AliasStreamError(aw_alias_stream_t *s, const char *why) {
    if(s->packed){Con_Printf("Model %s: %s\n",s->mod->name,why);AW_AliasStreamUnpack(s);}
    AW_AliasStreamDrop(s);
    Sys_Error("Mod_TryStreamAlias: %s: %s",s->mod->name,why);
}
static byte *AW_AliasStreamData(aw_alias_stream_t *s) {
    if(!s->mod->cache.data)AW_AliasStreamError(s,"cache evicted during load");
    return (byte *)s->mod->cache.data;
}
static void AW_AliasStreamRead(aw_alias_stream_t *s, void *out, size_t n) {
    if(n<=(size_t)s->left && s->packed && !s->held){    /* held: a shared file is read now, never packed */
        if(!aw_modelpack->read(s->at,out,(long)n))AW_AliasStreamUnpack(s);
        s->at+=(long)n;aw_load_disk_bytes+=(long)n;aw_load_disk_calls++;
    }else if(n>(size_t)s->left || AW_LoadRead(out,n,s->file)!=n)
        AW_AliasStreamError(s,"truncated member");
    s->left-=(long)n;
    if(s->crc_on)s->crc=AW_AliasCrcAdd(s->crc,(const byte *)out,n);
}
/* offset < 0 validates/skips data without retaining it. The scratch buffer
 * also prevents a loading callback from invalidating fread's destination. */
static void AW_AliasStreamCopy(aw_alias_stream_t *s, int offset, size_t n) {
    byte scratch[4096];size_t take;
    while(n){
        take=n>sizeof(scratch)?sizeof(scratch):n;
        AW_AliasStreamRead(s,scratch,take);
        if(offset>=0){
            if(offset>s->total || take>(size_t)(s->total-offset))AW_AliasStreamError(s,"cache extent");
            memcpy(AW_AliasStreamData(s)+offset,scratch,take);offset+=(int)take;
        }
        n-=take;
    }
}
static int AW_AliasStreamAlloc(aw_alias_stream_t *s,size_t n) {
    size_t block=0;int offset=s->used;
    if(!AW_AliasBlock(&block,n) || block>(size_t)(s->total-s->used))AW_AliasStreamError(s,"cache size mismatch");
    s->used+=(int)block;return offset;
}
static void AW_AliasStreamTriangle(aw_alias_stream_t *s,dtriangle_t *tri,int vertices) {
    int i;
    tri->facesfront=LittleLong(tri->facesfront);
    for(i=0;i<3;i++){
        tri->vertindex[i]=LittleLong(tri->vertindex[i]);
        if(tri->vertindex[i]<0 || tri->vertindex[i]>=vertices)AW_AliasStreamError(s,"triangle vertex");
    }
}
static void AW_AliasStreamTriangles(aw_alias_stream_t *s,int count,int vertices,int offset) {
    dtriangle_t batch[64];int take,i;
    while(count){
        take=count>64?64:count;AW_AliasStreamRead(s,batch,(size_t)take*sizeof(batch[0]));
        for(i=0;i<take;i++)AW_AliasStreamTriangle(s,&batch[i],vertices);
        if(offset>=0){memcpy(AW_AliasStreamData(s)+offset,batch,(size_t)take*sizeof(batch[0]));offset+=take*sizeof(batch[0]);}
        count-=take;
    }
}
/* A shared skin (model.c AW_SKIN_SHARED): its pixels from progs/skins/<REF>.awk into OFFSET (< 0: only
 * checked). The member's own read position and remaining bytes are kept. */
static void AW_AliasStreamSharedSkin(aw_alias_stream_t *s,const byte *ref,int offset,size_t n) {
    char path[48];FILE *skin=NULL;long left=s->left;int size,crc_on=s->crc_on;
    if(!AW_SharedSkinPath(ref,path,sizeof(path)))AW_AliasStreamError(s,"shared skin name");
    size=COM_FOpenFile(path,&skin);
    if(!skin)AW_AliasStreamError(s,"shared skin file missing");
    s->held=s->file;s->file=skin;s->left=size;
    if(size<0 || (size_t)size!=n)AW_AliasStreamError(s,"shared skin size");
    s->crc_on=0;                        /* the member's CRC covers its own bytes, not the shared skin's */
    AW_AliasStreamCopy(s,offset,n);
    s->crc_on=crc_on;
    fclose(skin);s->file=s->held;s->held=NULL;s->left=left;
}
/* A shared shape (model.c AW_SHAPE_SHARED): the member's reference is read (and must equal REF), then the ST and
 * triangle blocks from progs/shapes/<hex>.aws1 into UVOFF and TRIOFF (< 0: only checked). The member's CRC covers
 * the blocks, as the whole model's would, and not the reference; its read position and remaining bytes are kept. */
static void AW_AliasStreamSharedShape(aw_alias_stream_t *s,const byte *ref,int uvoff,int trioff,int nv,int nt) {
    char path[48];FILE *shape=NULL;byte again[AW_SHAPE_SHARED_REF];long left;int size,crc_on=s->crc_on;
    s->crc_on=0;AW_AliasStreamRead(s,again,sizeof(again));s->crc_on=crc_on;
    if(memcmp(ref,again,sizeof(again)))AW_AliasStreamError(s,"shape changed");
    if(!AW_SharedShapePath(ref+4,path,sizeof(path)))AW_AliasStreamError(s,"shared shape name");
    left=s->left;size=COM_FOpenFile(path,&shape);
    if(!shape)AW_AliasStreamError(s,"shared shape file missing");
    s->held=s->file;s->file=shape;s->left=size;
    if(size<0 || (size_t)size!=(size_t)nv*sizeof(stvert_t)+(size_t)nt*sizeof(dtriangle_t))
        AW_AliasStreamError(s,"shared shape size");
    AW_AliasStreamCopy(s,uvoff,(size_t)nv*sizeof(stvert_t));
    AW_AliasStreamTriangles(s,nt,nv,trioff);
    fclose(shape);s->file=s->held;s->held=NULL;s->left=left;
}
static int __attribute__((noinline)) AW_StreamAlias(model_t *mod,jmp_buf *unpack) {   /* apart from the setjmp */
    aw_alias_stream_t s;mdl_t disk,check,*m;daliasskintype_t kind;
    daliasframetype_t framekind;daliasframe_t frame;byte ref[AW_SKIN_SHARED_REF],again[AW_SKIN_SHARED_REF];
    int shared=0,shaped=0;byte shaperef[AW_SHAPE_SHARED_REF];size_t blocks;
    aliashdr_t *h;maliasskindesc_t *skin;stvert_t *uv;
    long base;int bytes,nv,nt,nf,width,height,i,j,headeroff,modeloff,uvoff,trioff,skinoff,pixeloff,frameoff,kindread=0;
    size_t total=0,head=0,skinbytes=0,standard,skelbytes=0;int skelframes=0;
    memset(&s,0,sizeof(s));s.mod=mod;s.unpack=unpack;
    if(r_pixbytes!=1 || strlen(mod->name)<4 || strcmp(mod->name+strlen(mod->name)-4,".mdl"))return 0;
    bytes=COM_FOpenFile(mod->name,&s.file);
    if(!s.file)return 0;
    base=ftell(s.file);s.left=bytes;
    if(base<0 || bytes<(int)sizeof(disk) || bytes>AW_ALIAS_STREAM_LIMIT){fclose(s.file);return 0;}
    AW_AliasStreamRead(&s,&disk,sizeof(disk));
    if(LittleLong(disk.ident)!=IDPOLYHEADER){fclose(s.file);return 0;}
    /* A packed model (aw_blockfile.h): its mark stands in the skin type's place. From here BYTES and the bytes left are
     * the model's true ones and every read behind the header goes through the unpacker; nothing else below differs.
     * Without an unpacker the mark is seen all the same: it is no skin type. */
    if(s.left>=(long)sizeof(kind)){
        AW_AliasStreamRead(&s,&kind,sizeof(kind));kindread=1;
        if(sizeof(disk)==AW_MODELPACK_HEAD && sizeof(kind)==4 && AW_MODELPACK_IS((const byte *)&kind)){
            aw_alias_stream_packed=1;           /* known for this whole load, whoever reads it on (model.c) */
            s.left=aw_modelpack?aw_modelpack->open(s.file,base+(long)sizeof(disk),bytes-(long)sizeof(disk)):0;
            if(!s.left)AW_AliasStreamUnpack(&s);
            s.packed=1;kindread=0;bytes=(int)sizeof(disk)+(int)s.left;
            if(bytes>AW_ALIAS_STREAM_LIMIT){AW_AliasStreamClose(&s);return 0;}
        }
    }
    nv=LittleLong(disk.numverts);nt=LittleLong(disk.numtris);nf=LittleLong(disk.numframes);
    width=LittleLong(disk.skinwidth);height=LittleLong(disk.skinheight);
    /* Extended models (past AW_ALIAS_NORMAL_VERTS, up to MAXALIASVERTS: a skeletal actor with whole hair or a
     * full-detail head, SKEL-VERTEX-LIMIT-52) are read here too, only within the renderer's allowance; the decoding
     * pass checks the member's byte-matching model-budgets.txt line (CRC-32 over every byte it reads), as the
     * generic loader does. */
    if(LittleLong(disk.numskins)!=1 || nv>MAXALIASVERTS ||
       (nv>AW_ALIAS_NORMAL_VERTS && !AW_AliasBudgetAllows(nv,LittleLong(disk.numtris)))){AW_AliasStreamClose(&s);return 0;}
    if(LittleLong(disk.version)!=ALIAS_VERSION || nv<1 || nt<1 || nf<1 ||
       width<1 || (width&3) || height<1 || height>MAX_LBM_HEIGHT ||
       !AW_AliasSum(&skinbytes,height,(size_t)width))AW_AliasStreamError(&s,"invalid header");
    if(!AW_AliasSum(&head,1,sizeof(aliashdr_t)) || !AW_AliasSum(&head,nf-1,sizeof(maliasframedesc_t)) ||
       !AW_AliasSum(&head,1,sizeof(mdl_t)) || !AW_AliasSum(&head,nv,sizeof(stvert_t)) ||
       !AW_AliasSum(&head,nt,sizeof(mtriangle_t)) || !AW_AliasBlock(&total,head) ||
       !AW_AliasBlock(&total,sizeof(maliasskindesc_t)) || !AW_AliasBlock(&total,skinbytes))
        AW_AliasStreamError(&s,"size overflow");
    /* A frame consumes at least 28 + 4*nv bytes. Bound loops before parsing. */
    if((size_t)nf>(size_t)bytes/(28+(size_t)nv*4))AW_AliasStreamError(&s,"frame count");
    for(i=0;i<nf;i++)if(!AW_AliasBlock(&total,(size_t)nv*sizeof(trivertx_t)))AW_AliasStreamError(&s,"size overflow");
    if(total>AW_ALIAS_STREAM_LIMIT){AW_AliasStreamClose(&s);return 0;}
    s.total=(int)total;
    if(!kindread)AW_AliasStreamRead(&s,&kind,sizeof(kind));
    /* A tiled skin (model.c AW_SKIN_TILED) is rebuilt by the file loader (AW_AliasFile, AW_TiledSkinExpand). */
    if(LittleLong(kind.type)==ALIAS_SKIN_GROUP || (unsigned int)LittleLong(kind.type)==AW_SKIN_TILED){AW_AliasStreamClose(&s);return 0;}
    if(LittleLong(kind.type)==AW_SKIN_SHARED){
        shared=1;AW_AliasStreamRead(&s,ref,sizeof(ref));
        if((size_t)(ref[16]|(ref[17]<<8)|(ref[18]<<16)|((unsigned long)ref[19]<<24))!=skinbytes)
            AW_AliasStreamError(&s,"shared skin size");
    }else if(LittleLong(kind.type)!=ALIAS_SKIN_SINGLE)AW_AliasStreamError(&s,"skin type");
    /* A shared shape (model.c AW_SHAPE_SHARED): its reference sits right after the skin. Looked at here and the
     * read position put back, so both passes below read the member in order. */
    blocks=(size_t)nv*sizeof(stvert_t)+(size_t)nt*sizeof(dtriangle_t);
    if((size_t)s.left>=(shared?0:skinbytes)+sizeof(shaperef)){
        long here=s.packed?0:ftell(s.file);
        if(s.packed){
            if(!aw_modelpack->read(s.at+(long)(shared?0:skinbytes),shaperef,(long)sizeof(shaperef)))
                AW_AliasStreamUnpack(&s);
        }else if(here<0 || fseek(s.file,here+(long)(shared?0:skinbytes),SEEK_SET) ||
           AW_LoadRead(shaperef,sizeof(shaperef),s.file)!=sizeof(shaperef) || fseek(s.file,here,SEEK_SET))
            AW_AliasStreamError(&s,"member seek");
        if(AW_Le32(shaperef)==AW_SHAPE_SHARED){
            if(!AW_SharedShapeRef(shaperef,nv,nt))AW_AliasStreamError(&s,"shared shape size");
            shaped=1;
        }
    }
    /* AmiWind skeletal block (aw_skel.h, docs/MODULAR_NPCS.md method C) after the frames: the bytes past an
     * ordinary MDL of this header must be exactly one block for nv vertices and the model one rest frame;
     * any other trailing data is refused, as before. */
    standard=sizeof(disk)+sizeof(kind)+(shared?sizeof(ref):skinbytes)+(shaped?sizeof(shaperef):blocks)+
             (size_t)nf*(sizeof(daliasframetype_t)+sizeof(daliasframe_t)+(size_t)nv*sizeof(trivertx_t));
    if((size_t)bytes>standard){
        skelbytes=(size_t)bytes-standard;
        if(skelbytes!=AW_SKEL_BLOCK_HEAD+(size_t)nv*AW_SKEL_VERT_BYTES || nf!=1)AW_AliasStreamError(&s,"trailing member data");
        if(!AW_AliasBlock(&total,skelbytes) || total>AW_ALIAS_STREAM_LIMIT)AW_AliasStreamError(&s,"size overflow");
        s.total=(int)total;
    }
    if(!aw_alias_single_pass.value){
    if(shared)AW_AliasStreamSharedSkin(&s,ref,-1,skinbytes);else AW_AliasStreamCopy(&s,-1,skinbytes);
    if(shaped)AW_AliasStreamSharedShape(&s,shaperef,-1,-1,nv,nt);
    else{AW_AliasStreamCopy(&s,-1,(size_t)nv*sizeof(stvert_t));AW_AliasStreamTriangles(&s,nt,nv,-1);}
    for(i=0;i<nf;i++){
        AW_AliasStreamRead(&s,&framekind,sizeof(framekind));
        if(LittleLong(framekind.type)==ALIAS_GROUP){AW_AliasStreamClose(&s);return 0;}
        if(LittleLong(framekind.type)!=ALIAS_SINGLE)AW_AliasStreamError(&s,"frame type");
        AW_AliasStreamRead(&s,&frame,sizeof(frame));
        if(!memchr(frame.name,0,sizeof(frame.name)))AW_AliasStreamError(&s,"frame name");
        AW_AliasStreamCopy(&s,-1,(size_t)nv*sizeof(trivertx_t));
    }
    if(skelbytes)AW_AliasStreamCopy(&s,-1,skelbytes);
    if(s.left)AW_AliasStreamError(&s,"trailing member data");
    }
    if(!s.packed && fseek(s.file,base,SEEK_SET))AW_AliasStreamError(&s,"member rewind");
    s.left=bytes;s.crc=0xffffffffU;s.crc_on=nv>AW_ALIAS_NORMAL_VERTS;
    if(s.packed){                       /* the header is in hand; the file stays where the unpacker left it */
        s.at=0;s.left-=(long)sizeof(disk);
        if(s.crc_on)s.crc=AW_AliasCrcAdd(s.crc,(const byte *)&disk,sizeof(disk));
    }else{
        AW_AliasStreamRead(&s,&check,sizeof(check));
        if(memcmp(&disk,&check,sizeof(disk)))AW_AliasStreamError(&s,"header changed");
    }
    COM_FileBase(mod->name,loadname);
    Cache_Alloc(&mod->cache,s.total,loadname);s.allocated=1;
    memset(AW_AliasStreamData(&s),0,(size_t)s.total);
    headeroff=AW_AliasStreamAlloc(&s,head); /* zero, same padding as generic */
    modeloff=headeroff+sizeof(aliashdr_t)+(nf-1)*sizeof(maliasframedesc_t);
    uvoff=modeloff+sizeof(mdl_t);trioff=uvoff+nv*sizeof(stvert_t);
    h=(aliashdr_t *)AW_AliasStreamData(&s);m=(mdl_t *)((byte *)h+modeloff);
    h->model=modeloff;h->stverts=uvoff;h->triangles=trioff;
    m->boundingradius=LittleFloat(disk.boundingradius);m->numskins=1;m->skinwidth=width;m->skinheight=height;
    m->numverts=nv;m->numtris=nt;m->numframes=nf;m->size=LittleFloat(disk.size)*ALIAS_BASE_SIZE_RATIO;
    for(i=0;i<3;i++){m->scale[i]=LittleFloat(disk.scale[i]);m->scale_origin[i]=LittleFloat(disk.scale_origin[i]);m->eyeposition[i]=LittleFloat(disk.eyeposition[i]);}
    skinoff=AW_AliasStreamAlloc(&s,sizeof(maliasskindesc_t));pixeloff=AW_AliasStreamAlloc(&s,skinbytes);
    h->skindesc=skinoff;skin=(maliasskindesc_t *)((byte *)h+skinoff);skin->type=ALIAS_SKIN_SINGLE;skin->skin=pixeloff;
    AW_AliasStreamRead(&s,&kind,sizeof(kind));
    if(LittleLong(kind.type)!=(shared?AW_SKIN_SHARED:ALIAS_SKIN_SINGLE))AW_AliasStreamError(&s,"skin changed");
    if(shared){
        AW_AliasStreamRead(&s,again,sizeof(again));
        if(memcmp(ref,again,sizeof(ref)))AW_AliasStreamError(&s,"skin changed");
        AW_AliasStreamSharedSkin(&s,ref,pixeloff,skinbytes);
    }else AW_AliasStreamCopy(&s,pixeloff,skinbytes);
    if(shaped)AW_AliasStreamSharedShape(&s,shaperef,uvoff,trioff,nv,nt);   /* the ST block, then the triangles */
    else AW_AliasStreamCopy(&s,uvoff,(size_t)nv*sizeof(stvert_t));
    uv=(stvert_t *)(AW_AliasStreamData(&s)+uvoff);
    for(i=0;i<nv;i++){
        uv[i].onseam=LittleLong(uv[i].onseam);
        uv[i].s=(int)((unsigned int)LittleLong(uv[i].s)<<16);uv[i].t=(int)((unsigned int)LittleLong(uv[i].t)<<16);
    }
    if(!shaped)AW_AliasStreamTriangles(&s,nt,nv,trioff);
    for(i=0;i<nf;i++){
        AW_AliasStreamRead(&s,&framekind,sizeof(framekind));
        if(LittleLong(framekind.type)==ALIAS_GROUP && aw_alias_single_pass.value){
            if(mod->cache.data)Cache_Free(&mod->cache);
            AW_AliasStreamClose(&s);mod->needload=NL_NEEDS_LOADED;return 0;
        }
        AW_AliasStreamRead(&s,&frame,sizeof(frame));
        if(LittleLong(framekind.type)!=ALIAS_SINGLE || !memchr(frame.name,0,sizeof(frame.name)))AW_AliasStreamError(&s,"frame changed");
        frameoff=AW_AliasStreamAlloc(&s,(size_t)nv*sizeof(trivertx_t));
        h=(aliashdr_t *)AW_AliasStreamData(&s);h->frames[i].type=ALIAS_SINGLE;h->frames[i].frame=frameoff;
        strcpy(h->frames[i].name,frame.name);
        for(j=0;j<3;j++){h->frames[i].bboxmin.v[j]=frame.bboxmin.v[j];h->frames[i].bboxmax.v[j]=frame.bboxmax.v[j];}
        AW_AliasStreamCopy(&s,frameoff,(size_t)nv*sizeof(trivertx_t));
    }
    if(skelbytes){
        aw_skel_block_t block;int skeloff=AW_AliasStreamAlloc(&s,skelbytes);
        AW_AliasStreamCopy(&s,skeloff,skelbytes);
        if(!AW_SkelBlockParse(AW_AliasStreamData(&s)+skeloff,(long)skelbytes,nv,&block))AW_AliasStreamError(&s,"skeletal block");
        {
            /* the table may read a file, and a loading callback may move this cache block: take the block's
             * address again after it */
            const aw_skel_table_t *table=AW_SkelTableFor(block.table);
            h=(aliashdr_t *)AW_AliasStreamData(&s);
            if(table && table->frames==block.frames &&
               AW_SkelBlockHead((byte *)h+skeloff,(long)skelbytes,nv,&block) && AW_SkelBlockFits(&block,table->bones)){
                h->aw_skel=skeloff;h->aw_skel_table=table;skelframes=block.frames;
            }else{
                /* said once per model, not on every load of it from the cache (SDK-MALLOC-TRAPS-52: at 16 MB the
                 * refused beast table repeated it 11 times); mod_known entries live for the session */
                static const model_t *told[64];static int told_count;int k,seen=0;
                for(k=0;k<told_count;k++)if(told[k]==mod)seen=1;
                if(!seen){
                    if(told_count<64)told[told_count++]=mod;
                    Con_Printf("Skeletal model %s: animation table %s missing or not matching, rest pose\n",mod->name,block.table);
                }
                skelframes=nf;
            }
        }
    }
    if(s.left || s.used!=s.total)AW_AliasStreamError(&s,"decoded size mismatch");
    /* a shared shape: the allowance names the whole model's length (its CRC already covers the shape's blocks) */
    if(s.crc_on && !AW_AliasExceptionMatches(mod->name,nv,nt,shaped?bytes-(int)sizeof(shaperef)+(int)blocks:bytes,
                                             (unsigned long)(s.crc^0xffffffffU))){
        /* no byte-matching allowance: the model is not admitted (the generic loader refuses it the same way) */
        if(mod->cache.data)Cache_Free(&mod->cache);
        AW_AliasStreamClose(&s);mod->needload=NL_NEEDS_LOADED;return 0;
    }
    h=(aliashdr_t *)AW_AliasStreamData(&s);m=(mdl_t *)((byte *)h+modeloff);
    /* a skeletal model's frames are its animation table's (the kit's layouts index them); one is stored */
    mod->flags=LittleLong(disk.flags);mod->synctype=LittleLong(disk.synctype);mod->numframes=skelbytes?skelframes:nf;
    for(i=0;i<3;i++){mod->mins[i]=m->scale_origin[i];mod->maxs[i]=m->scale_origin[i]+m->scale[i]*255;}
    mod->radius=RadiusFromBounds(mod->mins,mod->maxs)+0.125f;
    mod->type=mod_alias;mod->needload=NL_PRESENT;AW_AliasStreamClose(&s);return 1;
}
/* 1: MOD is loaded. 0: no model for the stream, the other loaders read it. -1: a packed model whose bytes cannot be had
 * (AW_AliasStreamUnpack); nothing of it is held and it still needs loading. */
int Mod_TryStreamAlias(model_t *mod) {
    jmp_buf unpack;
    if(setjmp(unpack))return -1;
    return AW_StreamAlias(mod,&unpack);
}
