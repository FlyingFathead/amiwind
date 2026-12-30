/* SPDX-License-Identifier: GPL-2.0-or-later
 * Declarations for a host build of the Amiga UDP driver (engine/aga/src/net_amigaudp.c): the exec and bsdsocket.library
 * calls it makes, as plain C. tests/test_net_start.py writes exec/exec.h, proto/exec.h and proto/socket.h, each of them
 * including this file. The host's own sys/socket.h, netinet/in.h and netdb.h give the driver its types; its calls are
 * renamed here to the counted stand-ins of tests/aga_net_start_test.c, so nothing reaches the host's network. */
#ifndef AGA_NET_SOCKET_STUB_H
#define AGA_NET_SOCKET_STUB_H
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netdb.h>
typedef char *STRPTR;
typedef long LONG;
typedef unsigned long ULONG;
struct Library {int version;};
struct Library *OpenLibrary(const char *name, unsigned long version);
void CloseLibrary(struct Library *library);
LONG IoctlSocket(LONG sock, ULONG request, char *argp);
LONG CloseSocket(LONG sock);
LONG Errno(void);
/* function-like, so a member of the same name (qsocket_t's socket) stays as it is */
#define socket(d, t, p) aga_net_socket(d, t, p)
#define bind(s, a, l) aga_net_bind(s, a, l)
#define gethostname(n, l) aga_net_gethostname(n, l)
#define gethostbyname(n) aga_net_gethostbyname(n)
#define gethostbyaddr(a, l, t) aga_net_gethostbyaddr(a, l, t)
#define recvfrom(s, b, l, f, a, z) aga_net_recvfrom(s, b, l, f, a, z)
#define sendto(s, b, l, f, a, z) aga_net_sendto(s, b, l, f, a, z)
#define setsockopt(s, v, n, p, l) aga_net_setsockopt(s, v, n, p, l)
#define getsockname(s, a, z) aga_net_getsockname(s, a, z)
#define inet_addr(t) aga_net_inet_addr(t)
int aga_net_socket(int domain, int type, int protocol);
int aga_net_bind(int sock, const void *address, unsigned long length);
int aga_net_gethostname(char *name, unsigned long length);
struct hostent *aga_net_gethostbyname(const char *name);
struct hostent *aga_net_gethostbyaddr(const void *address, int length, int type);
long aga_net_recvfrom(int sock, void *buffer, unsigned long length, int flags, struct sockaddr *from, socklen_t *size);
long aga_net_sendto(int sock, const void *buffer, unsigned long length, int flags, const struct sockaddr *to,
                    unsigned long size);
int aga_net_setsockopt(int sock, int level, int name, const void *value, unsigned long length);
int aga_net_getsockname(int sock, struct sockaddr *address, socklen_t *size);
in_addr_t aga_net_inet_addr(const char *text);
#endif
