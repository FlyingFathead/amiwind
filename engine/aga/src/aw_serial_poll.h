/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Keep one request pending and its buffer immutable until CheckIO says ready.
 * Stop on a fresh empty query, an empty read or either frame budget. A read
 * never exceeds the reported byte count. On error close and cancel the run. */
static void serial_poll(void)
{
    aw_serial_t *s=serial_link;
    struct IORequest *req;
    int left=serial_poll_active==4?12:serial_poll_active==3?6:serial_poll_active==2?3:1;
    int legacy=left==1,bytes=512,first=1;
    if(!s)return;
    if(aw_remote.value>0){serial_stop("serial debug stopped");return;}
    req=(struct IORequest *)s->io;
    for(;;){
        int idle=0;
        if(s->pending){
            int cmd=s->pending;
            unsigned long done;
            if(!CheckIO(req))return;
            s->pending=0;
            if(WaitIO(req))goto failed;
            --left;
            done=s->io->IOSer.io_Actual;
            if(cmd==CMD_WRITE){
                if(done!=(unsigned long)s->wire.send)goto failed;
                s->wire.send=0;
            }else if(cmd==CMD_READ){
                if(done>sizeof(s->bytes))goto failed;
                s->n=(int)done;s->at=0;
            }else if(done){
                serial_start(s,CMD_READ,s->bytes,done>sizeof(s->bytes)?sizeof(s->bytes):done);
                if(!left)return;
                continue;
            }
            /* A query submitted last frame may predate newly arrived data.
             * Check one fresh query, then yield on an empty port. */
            idle=!done && (cmd==CMD_READ || !first);
        }
        while(s->at<s->n && !s->wire.send && bytes){
            link_byte(&s->wire,s->bytes[s->at++]);
            --bytes;
        }
        if(s->wire.send)serial_start(s,CMD_WRITE,s->wire.out,s->wire.send);
        else if(s->at==s->n)serial_start(s,SDCMD_QUERY,NULL,0);
        else return; /* Resume this buffer first next frame. */
        if(legacy || !left || !bytes || idle)return;
        first=0;
    }
failed:
    serial_stop("serial debug I/O error");
    Con_Printf("Serial debug stopped after I/O error\n");
}
