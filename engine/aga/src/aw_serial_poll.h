/* SPDX-License-Identifier: GPL-2.0-or-later */
/* A slow reader leaves a single write pending. Keep its buffer immutable.
 * One completion per frame. No read for more than the reported byte count.
 * An I/O error (a failed request, a short write, a read past its buffer) closes the link and cancels the run it
 * started (serial_stop); it is not opened again until it is armed again. */
static void serial_poll(void)
{
    aw_serial_t *s=serial_link;
    struct IORequest *req;
    if(!s)return;
    if(aw_remote.value>0){serial_stop("serial debug stopped");return;}
    req=(struct IORequest *)s->io;
    if(s->pending){
        int cmd=s->pending;
        unsigned long done;
        if(!CheckIO(req))return;
        s->pending=0;
        if(WaitIO(req))goto failed;
        done=s->io->IOSer.io_Actual;
        if(cmd==CMD_WRITE){
            if(done!=(unsigned long)s->wire.send)goto failed;
            s->wire.send=0;
        }else if(cmd==CMD_READ){
            if(done>sizeof(s->bytes))goto failed;
            s->n=(int)done;s->at=0;
        }else if(done){
            serial_start(s,CMD_READ,s->bytes,done>sizeof(s->bytes)?sizeof(s->bytes):done);
            return;
        }
    }
    while(s->at<s->n && !s->wire.send)link_byte(&s->wire,s->bytes[s->at++]);
    if(s->wire.send)serial_start(s,CMD_WRITE,s->wire.out,s->wire.send);
    else serial_start(s,SDCMD_QUERY,NULL,0);
    return;
failed:
    serial_stop("serial debug I/O error");
    Con_Printf("Serial debug stopped after I/O error\n");
}
