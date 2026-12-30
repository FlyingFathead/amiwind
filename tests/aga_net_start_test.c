/* SPDX-License-Identifier: GPL-2.0-or-later
 * NET-UDP-INIT-CRASH-32, NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77 (NET-FIXES-SERIAL-AND-TCPIP-78): the engine's network layer
 * on the host. The real net_main.c, net_dgrm.c, net_bsd.c, net_loop.c, net_vcr.c and the Amiga UDP driver
 * net_amigaudp.c, with common.c's messages, run over a stand-in bsdsocket.library (tests/aga_net_socket_stub.h) that
 * counts every call (OpenLibrary, gethostname, gethostbyname, socket, bind, CloseSocket and the rest), refuses any call
 * made without the library open, and at CloseLibrary any socket not given back. One case a run, by its name (CASES in
 * tests/test_net_start.py):
 * - nothing of the network through start-up, the map's own "connect local", a local game's frames and the commands
 *   that only look or change nothing (listen, listen 0, port, maxplayers, net_stats), with a TCP/IP stack there and
 *   without one; with -noudp or -nolan nothing even after a request, which is answered with the reason;
 * - the requests that start it, each the first call of the run (the controls): an address to connect to, listen 1, a
 *   dedicated server (at start-up);
 * - no stack, a machine name the stack cannot resolve, a socket that cannot be bound, a port in use: console lines, the
 *   library given back, the local game goes on, and the same request works once the cause is gone;
 * - the shutdown closes every active connection once, before the drivers and the library go, and leaves every socket
 *   on the free list once; a second shutdown calls nothing.
 * Sys_Error ends the run as it ends the game (exit 3).
 */
#include "quakedef.h"
#include "aga_net_socket_stub.h"
#include <assert.h>
#include <errno.h>
#include <sys/ioctl.h>

extern qsocket_t *loop_client, *loop_server;	/* net_loop.c */
extern short ShortSwap (short l);			/* common.c's byte order (COM_Init sets it in the game) */
extern short ShortNoSwap (short l);
extern int LongSwap (int l);
extern int LongNoSwap (int l);
extern float FloatSwap (float f);
extern float FloatNoSwap (float f);

/* ---- the stand-in bsdsocket.library ---- */
enum {C_OPENLIB, C_CLOSELIB, C_HOSTNAME, C_BYNAME, C_SOCKET, C_BIND, C_CLOSE, C_IOCTL, C_SEND, C_RECV, C_OTHER, C_N};
static const char *const call_name[C_N] = {"OpenLibrary", "CloseLibrary", "gethostname", "gethostbyname", "socket",
                                         "bind", "CloseSocket", "IoctlSocket", "sendto", "recvfrom", "other"};
static int calls[C_N];
static int all_calls (void) {int i, n = 0; for (i = 0; i < C_N; i++) n += calls[i]; return n;}
static void print_calls (const char *when)
{
    int i;
    printf ("%s:", when);
    for (i = 0; i < C_N; i++)
        if (calls[i])
            printf (" %s %d", call_name[i], calls[i]);
    printf (all_calls () ? "\n" : " none\n");
}
/* what a case changes: no stack (no library), the machine's own name unknown to it, every bind refused, a port already
 * taken by another program, the peer answering a connection request */
static int no_stack, name_unknown, bind_refused, busy_port, peer_answers;
static struct Library library;
static int library_open;
static int discovery_count, discovery_port, discovery_fd;
static int fail_next_local_address;
#define SOCKETS 16
static struct
{
    int open, port, length;
    struct sockaddr_in from;
    unsigned char packet[64];
} sock_of[SOCKETS];
/* connection requests waiting at the listening port, from other machines */
static struct {struct sockaddr_in from; unsigned char packet[64]; int length;} incoming[4];
static int incoming_n, incoming_at;
static struct in_addr self_addr, peer_addr;
static char *self_list[2], *peer_list[2];
static struct hostent self_host, peer_host;

struct Library *OpenLibrary (const char *name, unsigned long version)
{
    (void)version;
    calls[C_OPENLIB]++;
    assert (!strcmp (name, "bsdsocket.library"));
    assert (!library_open);	/* never opened twice */
    if (no_stack)
        return NULL;
    library_open = 1;
    return &library;
}
void CloseLibrary (struct Library *opened)
{
    int i;
    calls[C_CLOSELIB]++;
    assert (opened == &library && library_open);
    for (i = 0; i < SOCKETS; i++)
        assert (!sock_of[i].open);	/* every socket given back before the library */
    library_open = 0;
}
static void in_library (int call) {calls[call]++; assert (library_open);}
static void a_socket (long s) {assert (s >= 0 && s < SOCKETS && sock_of[s].open);}
static int bound (int port)
{
    int s;
    for (s = 0; s < SOCKETS; s++)
        if (sock_of[s].open && sock_of[s].port == port)
            return 1;
    return 0;
}
static int open_sockets (void) {int s, n = 0; for (s = 0; s < SOCKETS; s++) n += sock_of[s].open; return n;}
int aga_net_gethostname (char *name, unsigned long length)
{
    in_library (C_HOSTNAME);
    snprintf (name, length, "amiga1");
    return 0;
}
struct hostent *aga_net_gethostbyname (const char *name)
{
    in_library (C_BYNAME);
    if (!strcmp (name, "amiga1"))
        return name_unknown ? NULL : &self_host;
    if (!strcmp (name, "arena.example"))
        return &peer_host;
    return NULL;
}
struct hostent *aga_net_gethostbyaddr (const void *address, int length, int type)
{
    (void)address; (void)length; (void)type;
    in_library (C_OTHER);
    return NULL;
}
int aga_net_socket (int domain, int type, int protocol)
{
    int s;
    in_library (C_SOCKET);
    assert (domain == PF_INET && type == SOCK_DGRAM && protocol == IPPROTO_UDP);
    for (s = 0; s < SOCKETS && sock_of[s].open; s++)
        ;
    assert (s < SOCKETS);
    memset (&sock_of[s], 0, sizeof (sock_of[s]));
    sock_of[s].open = 1;
    return s;
}
int aga_net_bind (int s, const void *address, unsigned long length)
{
    const struct sockaddr_in *a = address;
    int port = ntohs (a->sin_port);
    in_library (C_BIND);
    a_socket (s);
    assert (length == sizeof (*a) && a->sin_family == AF_INET);
    if (bind_refused)
        return -1;
    if (port && (port == busy_port || bound (port)))
        return -1;
    sock_of[s].port = port ? port : 40000 + s;
    return 0;
}
LONG CloseSocket (LONG s)
{
    in_library (C_CLOSE);
    a_socket (s);	/* never closed twice */
    sock_of[s].open = 0;
    return 0;
}
LONG IoctlSocket (LONG s, ULONG request, char *argp)
{
    in_library (C_IOCTL);
    a_socket (s);
    if (request == FIONREAD)
        *(long *)argp = sock_of[s].port == net_hostport && incoming_at < incoming_n;
    return 0;
}
LONG Errno (void) {in_library (C_OTHER); return EWOULDBLOCK;}
int aga_net_setsockopt (int s, int level, int name, const void *value, unsigned long length)
{
    (void)level; (void)name; (void)value; (void)length;
    in_library (C_OTHER);
    a_socket (s);
    return 0;
}
int aga_net_getsockname (int s, struct sockaddr *address, socklen_t *size)
{
    struct sockaddr_in *a = (struct sockaddr_in *)address;
    (void)size;
    in_library (C_OTHER);
    a_socket (s);
    if (fail_next_local_address)
    {
        fail_next_local_address = 0;
        return -1;
    }
    a->sin_family = AF_INET;
    a->sin_addr.s_addr = 0;
    a->sin_port = htons (sock_of[s].port);
    return 0;
}
in_addr_t aga_net_inet_addr (const char *text)
{
    in_library (C_OTHER);
    assert (!strcmp (text, "127.0.0.1"));
    return htonl (0x7f000001);
}
/* a control message as net_dgrm.c writes one: the length word (big-endian), then the command and its fields */
static int control (unsigned char *packet, const unsigned char *body, int n)
{
    int length = n + 4;
    packet[0] = 0x80; packet[1] = 0; packet[2] = (unsigned char)(length >> 8); packet[3] = (unsigned char)length;
    memcpy (packet + 4, body, n);
    return length;
}
static struct sockaddr_in address_of (struct in_addr host, int port)
{
    struct sockaddr_in a;
    memset (&a, 0, sizeof (a));
    a.sin_family = AF_INET;
    a.sin_addr = host;
    a.sin_port = htons (port);
    return a;
}
long aga_net_sendto (int s, const void *buffer, unsigned long length, int flags, const struct sockaddr *to,
                     unsigned long size)
{
    const struct sockaddr_in *a = (const struct sockaddr_in *)to;
    const unsigned char *p = buffer;
    (void)flags; (void)size;
    in_library (C_SEND);
    a_socket (s);
    if (length > 4 && p[4] == CCREQ_SERVER_INFO && a->sin_addr.s_addr == INADDR_BROADCAST)
    {
        discovery_count++;
        discovery_port = ntohs (a->sin_port);
        discovery_fd = s;
        assert (discovery_port == net_hostport);
    }
    if (peer_answers && a->sin_addr.s_addr == peer_addr.s_addr && length > 4 && p[4] == CCREQ_CONNECT)
    {
        /* the peer's server accepts: CCREP_ACCEPT and the port of the connection it made (little-endian) */
        int port = 26100 + s;
        unsigned char body[5];
        body[0] = CCREP_ACCEPT;
        body[1] = (unsigned char)port; body[2] = (unsigned char)(port >> 8); body[3] = 0; body[4] = 0;
        sock_of[s].length = control (sock_of[s].packet, body, sizeof (body));
        sock_of[s].from = address_of (peer_addr, ntohs (a->sin_port));
    }
    return (long)length;
}
long aga_net_recvfrom (int s, void *buffer, unsigned long length, int flags, struct sockaddr *from, socklen_t *size)
{
    (void)flags; (void)size;
    in_library (C_RECV);
    a_socket (s);
    if (sock_of[s].length)
    {
        int n = sock_of[s].length;
        assert ((unsigned long)n <= length);
        memcpy (buffer, sock_of[s].packet, n);
        memcpy (from, &sock_of[s].from, sizeof (sock_of[s].from));
        sock_of[s].length = 0;
        return n;
    }
    if (sock_of[s].port == net_hostport && incoming_at < incoming_n)
    {
        int n = incoming[incoming_at].length;
        assert ((unsigned long)n <= length);
        memcpy (buffer, incoming[incoming_at].packet, n);
        memcpy (from, &incoming[incoming_at].from, sizeof (incoming[incoming_at].from));
        incoming_at++;
        return n;
    }
    return -1;	/* nothing waiting: Errno says EWOULDBLOCK */
}
/* another machine asks the listening server for a connection (net_dgrm.c CCREQ_CONNECT), from HOST:PORT */
static void connection_request (unsigned long host, int port)
{
    unsigned char body[8];
    struct in_addr a;
    assert (incoming_n < 4);
    body[0] = CCREQ_CONNECT;
    memcpy (body + 1, "QUAKE", 6);
    body[7] = NET_PROTOCOL_VERSION;
    a.s_addr = htonl (host);
    incoming[incoming_n].length = control (incoming[incoming_n].packet, body, sizeof (body));
    incoming[incoming_n].from = address_of (a, port);
    incoming_n++;
}

/* ---- what the network layer reaches of the rest of the engine ---- */
server_static_t svs;
server_t sv;
client_static_t cls;
client_t *host_client;
double host_time, realtime;
keydest_t key_dest;
int m_state, m_return_state;
qboolean m_return_onerror;
char m_return_reason[32];
static char console[65536];
static int console_length;
void Con_Printf (char *fmt, ...)
{
    va_list a;
    int left = (int)sizeof (console) - 1 - console_length;
    va_start (a, fmt);
    if (left > 0)
    {
        int n = vsnprintf (console + console_length, left + 1, fmt, a);
        console_length += n < left ? n : left;
    }
    va_end (a);
}
void Con_DPrintf (char *fmt, ...) {(void)fmt;}
static int said_since (int at, const char *text) {return strstr (console + at, text) != NULL;}
static int said (const char *text) {return said_since (0, text);}
void Sys_Error (char *error, ...)
{
    va_list a;
    va_start (a, error);
    fprintf (stderr, "Sys_Error, the game ends here: ");
    vfprintf (stderr, error, a);
    va_end (a);
    fprintf (stderr, "\nconsole:\n%s\n", console);
    exit (3);
}
void Host_Error (char *error, ...)	/* the game would drop to the console; no case here may reach it */
{
    va_list a;
    va_start (a, error);
    fprintf (stderr, "Host_Error: ");
    vfprintf (stderr, error, a);
    va_end (a);
    fprintf (stderr, "\nconsole:\n%s\n", console);
    exit (4);
}
static double clock_now = 100;
double Sys_FloatTime (void) {return clock_now += 0.01;}	/* a search's and a connection's waits end */
int Sys_FileRead (int handle, void *dest, int count) {(void)handle; (void)dest; (void)count; abort (); return 0;}
int Sys_FileWrite (int handle, void *data, int count) {(void)handle; (void)data; (void)count; abort (); return 0;}
void Sys_FileClose (int handle) {(void)handle; abort ();}
void SCR_UpdateScreen (void) {}
void *Hunk_AllocName (int size, char *name) {void *p = calloc (1, size); (void)name; assert (p); return p;}
cvar_t *cvar_vars;
cvar_t *Cvar_FindVar (char *name)
{
    cvar_t *v;
    for (v = cvar_vars; v; v = v->next)
        if (!strcmp (v->name, name))
            return v;
    return NULL;
}
void Cvar_RegisterVariable (cvar_t *v)
{
    assert (!Cvar_FindVar (v->name));
    v->value = (float)atof (v->string);
    v->next = cvar_vars;
    cvar_vars = v;
}
void Cvar_Set (char *name, char *value)
{
    cvar_t *v = Cvar_FindVar (name);
    assert (v);
    v->string = strdup (value);
    v->value = (float)atof (value);
}
/* the console: commands by name, a line split at spaces, the command buffer run after the line (Cbuf_Execute) */
static struct {char *name; xcommand_t run;} commands[32];
static int ncommands, argc_now;
static char words[8][64];
static char *argv_now[8];
static char stuffed[1024];
void Cmd_AddCommand (char *name, xcommand_t run)
{
    assert (ncommands < 32);
    commands[ncommands].name = name;
    commands[ncommands].run = run;
    ncommands++;
}
int Cmd_Argc (void) {return argc_now;}
char *Cmd_Argv (int arg) {return arg < argc_now ? argv_now[arg] : "";}
void Cbuf_AddText (char *text) {assert (strlen (stuffed) + strlen (text) < sizeof (stuffed)); strcat (stuffed, text);}
static void command (const char *line)
{
    char text[256];
    char *word;
    int i;
    snprintf (text, sizeof (text), "%s", line);
    argc_now = 0;
    for (word = strtok (text, " \n"); word && argc_now < 8; word = strtok (NULL, " \n"))
    {
        snprintf (words[argc_now], sizeof (words[argc_now]), "%s", word);
        argv_now[argc_now] = words[argc_now];
        argc_now++;
    }
    for (i = 0; i < ncommands && strcmp (commands[i].name, argv_now[0]); i++)
        ;
    assert (i < ncommands);	/* a command the network layer registered */
    commands[i].run ();
    while (stuffed[0])
    {
        char next[256];
        int n = (int)strcspn (stuffed, "\n");
        snprintf (next, sizeof (next), "%.*s", n, stuffed);
        memmove (stuffed, stuffed + n + (stuffed[n] == '\n'), strlen (stuffed + n + (stuffed[n] == '\n')) + 1);
        command (next);
    }
}

/* ---- the game's steps ---- */
static char *params[4] = {"amiwind"};
/* start-up as host.c Host_Init runs it: the player limits (Host_FindMaxClients), then NET_Init */
static void boot (const char *option, int dedicated)
{
    com_argc = 1;
    if (option)
        params[com_argc++] = (char *)option;
    com_argv = params;
    cls.state = dedicated ? ca_dedicated : ca_disconnected;
    svs.maxclients = dedicated ? 4 : 1;
    svs.maxclientslimit = 4;
    svs.clients = calloc (svs.maxclientslimit, sizeof (client_t));
    NET_Init ();
}
/* a map in a local game: the server up, host_cmd.c Host_Map_f's "connect local" (cl_main.c CL_EstablishConnection,
 * NET_Connect), the server taking its client (sv_main.c SV_CheckForNewClients, every frame), a message each way, and
 * the frames' polls; the local connection stays as the game keeps it */
static void local_game (void)
{
    qsocket_t *client, *server;
    sizebuf_t message;
    byte data[16];
    int frame;
    sv.active = true;
    client = NET_Connect ("local");
    assert (client && client->driver == 0 && client == loop_client);
    server = NET_CheckNewConnections ();
    assert (server && server->driver == 0 && server == loop_server);
    message.data = data;
    message.maxsize = sizeof (data);
    message.cursize = 4;
    memcpy (data, "abcd", 4);
    assert (NET_SendMessage (server, &message) == 1 && NET_GetMessage (client) == 1 && net_message.cursize == 4);
    assert (NET_SendMessage (client, &message) == 1 && NET_GetMessage (server) == 1 && net_message.cursize == 4);
    for (frame = 0; frame < 50; frame++)
    {
        NET_Poll ();
        assert (!NET_CheckNewConnections ());
        assert (NET_GetMessage (client) == 0 && NET_GetMessage (server) == 0);
    }
}
/* the requests in a local game that change nothing of the network */
static void looks (void)
{
    command ("listen");
    command ("listen 0");
    command ("port 26000");
    command ("maxplayers");
    command ("maxplayers 1");
}
static void search (const char *line)
{
    command (line);
    while (slistInProgress)
        NET_Poll ();
}
/* after a shutdown: no active connection, every socket on the free list once and closed */
static void lists_whole (void)
{
    qsocket_t *s;
    int n = 0;
    assert (!net_activeSockets);
    for (s = net_freeSockets; s; s = s->next)
    {
        assert (s->disconnected);
        assert (++n <= net_numsockets);
    }
    assert (n == net_numsockets);
}
static void shutdown_twice (void)
{
    int before;
    NET_Shutdown ();
    lists_whole ();
    assert (!library_open && !open_sockets ());
    before = all_calls ();
    NET_Shutdown ();		/* a second shutdown: nothing called, nothing changed */
    lists_whole ();
    assert (all_calls () == before);
}
static int at;	/* the console's length before a step */

/* nothing of the network at start-up and in a local game, with a stack (STACK) or without */
static void case_quiet (int stack)
{
    no_stack = !stack;
    boot (NULL, 0);
    print_calls ("after start-up");
    assert (!all_calls ());
    local_game ();
    looks ();
    command ("net_stats");
    print_calls ("after connect local and a local game");
    assert (!all_calls ());
    shutdown_twice ();
    assert (!all_calls ());	/* nothing to give back */
}
/* -noudp or -nolan: nothing, even when asked, and the request says why */
static void case_off (const char *option)
{
    qsocket_t *c;
    peer_answers = 1;
    boot (option, 0);
    local_game ();
    looks ();
    at = console_length;
    command ("listen 1");
    c = NET_Connect ("arena.example");
    assert (!c);
    search ("slist");
    if (!strcmp (option, "-noudp"))
        command ("test arena.example");
    print_calls ("after listen 1, connect, slist");
    assert (!all_calls ());
    assert (said_since (at, "Not accepting players over the network"));
    if (!strcmp (option, "-noudp"))
        assert (said_since (at, "UDP disabled with -noudp"));
    local_game ();
    shutdown_twice ();
    assert (!all_calls ());
}
/* an address to connect to: the first call of the run; then the local game again */
static void case_connect (void)
{
    qsocket_t *c;
    boot (NULL, 0);
    local_game ();
    looks ();
    assert (!all_calls ());
    peer_answers = 1;
    c = NET_Connect ("arena.example");
    print_calls ("after connect arena.example");
    assert (calls[C_OPENLIB] == 1 && calls[C_BYNAME] >= 2 && calls[C_SOCKET] >= 2 && calls[C_BIND] >= 2);
    assert (c && c->driver == 1 && said ("UDP Initialized") && said ("Connection accepted"));
    NET_Close (c);
    local_game ();
    shutdown_twice ();
    assert (calls[C_CLOSELIB] == 1);
}
static void check_discovery (int port)
{
    int before = discovery_count;
    search ("slist");
    assert (discovery_count > before && discovery_port == port);
    assert (discovery_fd == 0 && calls[C_OPENLIB] == 1);
}
/* listen 1: the first call of the run; listen 0 closes the port, listen 1 opens it again, port moves it */
static void case_listen (void)
{
    boot (NULL, 0);
    local_game ();
    looks ();
    assert (!all_calls ());
    command ("listen 1");
    print_calls ("after listen 1");
    assert (calls[C_OPENLIB] == 1 && bound (26000));
    at = console_length;
    command ("listen");
    assert (said_since (at, "\"listen\" is \"1\"") && !said_since (at, "Not accepting"));
    command ("listen 0");
    assert (!bound (26000));
    command ("listen 1");
    assert (bound (26000) && calls[C_OPENLIB] == 1);
    check_discovery (26000);
    command ("port 26001");
    assert (bound (26001) && !bound (26000));
    check_discovery (26001);
    command ("listen 0");
    command ("port 26002");
    check_discovery (26002);
    assert (!bound (26001) && !bound (26002) && open_sockets () == 1);
    shutdown_twice ();
    assert (calls[C_CLOSELIB] == 1);
}
/* a dedicated server listens from start-up; two players join; the shutdown closes both before the library goes */
static void case_dedicated (void)
{
    qsocket_t *a, *b;
    boot (NULL, 1);
    print_calls ("after a dedicated server's start-up");
    assert (calls[C_OPENLIB] == 1 && bound (26000));
    sv.active = true;
    /* A new peer must never receive a successful accept with port zero. */
    fail_next_local_address = 1;
    connection_request (0x0a000013, 27000);
    assert (!NET_CheckNewConnections ());
    assert (!fail_next_local_address && open_sockets () == 2 && !net_activeSockets);
    assert (!calls[C_SEND]);
    connection_request (0x0a000014, 27001);
    connection_request (0x0a000015, 27002);
    a = NET_CheckNewConnections ();
    b = NET_CheckNewConnections ();
    assert (a && b && a != b && a->driver == 1 && b->driver == 1 && a->socket != b->socket);
    assert (sock_of[a->socket].open && sock_of[b->socket].open && !NET_CheckNewConnections ());
    shutdown_twice ();
    assert (calls[C_CLOSELIB] == 1);
}
/* a local game's two connections, one to another machine and the test command's socket: the shutdown closes each once,
 * before the library goes */
static void case_shutdown (void)
{
    qsocket_t *c;
    int remote;
    boot (NULL, 0);
    local_game ();
    peer_answers = 1;
    c = NET_Connect ("arena.example");
    assert (c && c->driver == 1 && net_activeSockets == c);
    remote = c->socket;
    assert (sock_of[remote].open && loop_client && loop_server && open_sockets () == 2);
    command ("test arena.example");	/* the test command's own socket, on no list of connections, its poll running */
    assert (open_sockets () == 3);
    command ("test2 arena.example");
    assert (open_sockets () == 4);
    shutdown_twice ();
    assert (!sock_of[remote].open && !loop_client && !loop_server && calls[C_CLOSELIB] == 1);
}
/* no TCP/IP stack: the requests say so and the local game goes on; once a stack is there, the same requests work */
static void case_no_stack (void)
{
    qsocket_t *c;
    no_stack = 1;
    peer_answers = 1;
    boot (NULL, 0);
    local_game ();
    assert (!all_calls ());
    c = NET_Connect ("arena.example");
    assert (!c && calls[C_OPENLIB] == 1 && !calls[C_SOCKET] && said ("no networking available"));
    local_game ();
    at = console_length;
    command ("listen 1");
    assert (calls[C_OPENLIB] == 2 && said_since (at, "Not accepting players over the network"));
    local_game ();
    no_stack = 0;	/* a stack started since (an emulator's socket emulation, a stack run from the Workbench) */
    c = NET_Connect ("arena.example");
    assert (c && c->driver == 1 && calls[C_OPENLIB] == 3);
    command ("listen 1");
    assert (bound (26000));
    shutdown_twice ();
}
/* the machine's own name unknown to the stack: one line, the library given back, listen 1 again works once it is
 * known; a peer's name the stack does not know is no connection, nothing ends */
static void case_unknown_name (void)
{
    qsocket_t *c;
    name_unknown = 1;
    boot (NULL, 0);
    local_game ();
    assert (!all_calls ());
    command ("listen 1");
    print_calls ("after listen 1 with the machine's name unknown");
    assert (calls[C_OPENLIB] == 1 && calls[C_BYNAME] == 1 && calls[C_CLOSELIB] == 1 && !library_open);
    assert (!calls[C_SOCKET] && said ("UDP disabled: no IPv4 address for this machine's name"));
    at = console_length;
    command ("listen");
    assert (said_since (at, "\"listen\" is \"1\"") && said_since (at, "Not accepting"));
    local_game ();
    name_unknown = 0;
    command ("listen 1");
    assert (calls[C_OPENLIB] == 2 && bound (26000));
    c = NET_Connect ("nowhere.example");
    assert (!c);
    local_game ();
    shutdown_twice ();
}
/* no socket can be bound: the control socket's failure is one line, the library given back; later the connection works */
static void case_bind_refused (void)
{
    qsocket_t *c;
    bind_refused = 1;
    peer_answers = 1;
    boot (NULL, 0);
    local_game ();
    assert (!all_calls ());
    c = NET_Connect ("arena.example");
    print_calls ("after connect arena.example with every bind refused");
    assert (!c && calls[C_OPENLIB] == 1 && calls[C_BIND] == 1 && calls[C_CLOSE] == 1 && calls[C_CLOSELIB] == 1);
    assert (said ("UDP disabled: cannot open the control socket") && !library_open && !open_sockets ());
    local_game ();
    bind_refused = 0;
    c = NET_Connect ("arena.example");
    assert (c && c->driver == 1 && calls[C_OPENLIB] == 2);
    shutdown_twice ();
}
/* the port in use by another program: not listening, said; the control socket and a connection out still work, the
 * server's frames accept nothing and nothing ends; listen 1 once the port is free listens */
static void case_port_busy (void)
{
    qsocket_t *c;
    int frame;
    busy_port = 26000;
    boot (NULL, 0);
    local_game ();
    assert (!all_calls ());
    command ("listen 1");
    print_calls ("after listen 1 with the port in use");
    assert (calls[C_OPENLIB] == 1 && library_open && !bound (26000) && open_sockets () == 1);
    assert (said ("cannot listen on port 26000") && said ("Not accepting players over the network"));
    at = console_length;
    command ("listen");
    assert (said_since (at, "\"listen\" is \"1\"") && said_since (at, "Not accepting"));
    for (frame = 0; frame < 10; frame++)
        assert (NET_CheckNewConnections () == NULL);
    peer_answers = 1;
    c = NET_Connect ("arena.example");
    assert (c && c->driver == 1);
    busy_port = 0;
    command ("listen 1");
    assert (bound (26000));
    at = console_length;
    command ("listen");
    assert (!said_since (at, "Not accepting"));
    shutdown_twice ();
}

int main (int argc, char **argv)
{
    const char *c = argc > 1 ? argv[1] : "";
    BigShort = ShortSwap; LittleShort = ShortNoSwap;
    BigLong = LongSwap; LittleLong = LongNoSwap;
    BigFloat = FloatSwap; LittleFloat = FloatNoSwap;
    self_addr.s_addr = htonl (0x0a000002);
    self_list[0] = (char *)&self_addr;
    self_host.h_name = "amiga1";
    self_host.h_addrtype = AF_INET;
    self_host.h_length = 4;
    self_host.h_addr_list = self_list;
    peer_addr.s_addr = htonl (0x0a000009);
    peer_list[0] = (char *)&peer_addr;
    peer_host = self_host;
    peer_host.h_name = "arena.example";
    peer_host.h_addr_list = peer_list;
    if (!strcmp (c, "quiet-stack"))
        case_quiet (1);
    else if (!strcmp (c, "quiet-no-stack"))
        case_quiet (0);
    else if (!strcmp (c, "noudp"))
        case_off ("-noudp");
    else if (!strcmp (c, "nolan"))
        case_off ("-nolan");
    else if (!strcmp (c, "connect"))
        case_connect ();
    else if (!strcmp (c, "listen"))
        case_listen ();
    else if (!strcmp (c, "dedicated"))
        case_dedicated ();
    else if (!strcmp (c, "shutdown"))
        case_shutdown ();
    else if (!strcmp (c, "no-stack"))
        case_no_stack ();
    else if (!strcmp (c, "unknown-name"))
        case_unknown_name ();
    else if (!strcmp (c, "bind-refused"))
        case_bind_refused ();
    else if (!strcmp (c, "port-busy"))
        case_port_busy ();
    else
    {
        fprintf (stderr, "unknown case %s\n", c);
        return 2;
    }
    print_calls ("at the end");
    printf ("net start %s: passed\n", c);
    return 0;
}
