// SPDX-License-Identifier: GPL-3.0-only
/* The BLAS shape census (tools/build.py --blas-shape-census, tools/blas_crash_check.py;
 * BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76): the shapes of the float64 BLAS and LAPACK calls NumPy makes in a
 * process, preloaded into the build's stages with LD_PRELOAD (Linux). AW_BLAS_SHAPE_LOG names the log.
 * Each call at or above the size lines below is written to the log BEFORE the real call runs (one write(), O_APPEND,
 * so the processes of a build share one file); a crash therefore leaves its shape as the process's last line.
 * At exit one summary line per process: the calls seen and the largest shapes. Results are untouched: the real
 * function runs with the same arguments (tests/test_blas_crash_check.py compares them). NumPy's matrix products go
 * through scipy_cblas_dgemm64_, its linear algebra through the LAPACK drivers below; calls OpenBLAS makes inside
 * itself are not seen. A line marked CRASH-REGION is a product of 24 or more rows with an inner length of 320 or
 * more, where the pinned kernel crashes on some processors. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <link.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef long blasint;
static int log_fd = -2;
static char who[160];
static long gemm_calls, gemm_logged, lapack_calls, lapack_logged;
static long gemm_max_k_m24, gemm_max_m_k320;   /* the crash region's two edges seen in this process */
static long big_m, big_n, big_k;               /* the dgemm with the largest M*K */

static void open_log(void) {
    if (log_fd != -2) return;
    const char *path = getenv("AW_BLAS_SHAPE_LOG");
    log_fd = path ? open(path, O_WRONLY | O_CREAT | O_APPEND, 0644) : -1;
    int f = open("/proc/self/cmdline", O_RDONLY);
    ssize_t n = f >= 0 ? read(f, who, sizeof who - 1) : 0;
    if (f >= 0) close(f);
    for (ssize_t i = 0; i < n; i++) if (who[i] == 0 || who[i] == '\n' || who[i] == '\t') who[i] = ' ';
    who[n > 0 ? n : 0] = 0;
}

static void put(const char *line) {
    open_log();
    if (log_fd >= 0) { ssize_t w = write(log_fd, line, strlen(line)); (void)w; }
}

/* NumPy's OpenBLAS is loaded with its extension module, in that module's local scope: RTLD_NEXT does not see it,
 * so it is found among the loaded objects by its name and opened again (RTLD_NOLOAD: never a second copy). */
static char blas_path[512];

static int find_blas(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size; (void)data;
    if (info->dlpi_name && strstr(info->dlpi_name, "libscipy_openblas64_")) {
        snprintf(blas_path, sizeof blas_path, "%s", info->dlpi_name);
        return 1;
    }
    return 0;
}

static void *real(const char *name) {
    static void *lib;
    if (!lib) {
        dl_iterate_phdr(find_blas, NULL);
        lib = blas_path[0] ? dlopen(blas_path, RTLD_LAZY | RTLD_NOLOAD) : NULL;
    }
    void *f = lib ? dlsym(lib, name) : NULL;
    if (!f) { fprintf(stderr, "blasshape: no %s (library %s)\n", name, blas_path[0] ? blas_path : "not loaded"); abort(); }
    return f;
}

typedef void (*dgemm_t)(int, int, int, blasint, blasint, blasint, double, const double *, blasint, const double *,
                        blasint, double, double *, blasint);

void scipy_cblas_dgemm64_(int order, int ta, int tb, blasint m, blasint n, blasint k, double alpha, const double *a,
                          blasint lda, const double *b, blasint ldb, double beta, double *c, blasint ldc) {
    static dgemm_t f;
    if (!f) f = (dgemm_t)real("scipy_cblas_dgemm64_");
    open_log();
    gemm_calls++;
    if (m >= 24 && k > gemm_max_k_m24) gemm_max_k_m24 = k;
    if (k >= 320 && m > gemm_max_m_k320) gemm_max_m_k320 = m;
    if ((double)m * k > (double)big_m * big_k) { big_m = m; big_n = n; big_k = k; }
    if (k >= 128 && m >= 8 && n >= 2) {
        char line[512];
        gemm_logged++;
        snprintf(line, sizeof line, "%d dgemm order=%d ta=%d tb=%d M=%ld N=%ld K=%ld %s| %s\n", (int)getpid(), order, ta,
                 tb, m, n, k, (m >= 24 && k >= 320) ? "CRASH-REGION " : "", who);
        put(line);
    }
    f(order, ta, tb, m, n, k, alpha, a, lda, b, ldb, beta, c, ldc);
}

/* the LAPACK drivers: every argument is a pointer (Fortran), so a pass-through of sixteen words is exact for them */
typedef long (*any_t)(long, long, long, long, long, long, long, long, long, long, long, long, long, long, long, long);

static void lapack_note(const char *name, long d1, long d2, long d3) {
    open_log();
    lapack_calls++;
    long lo = d1 < d2 ? d1 : d2;
    if (lo >= 32 || (d3 >= 32 && d1 >= 32)) {
        char line[512];
        lapack_logged++;
        snprintf(line, sizeof line, "%d %s %ld %ld %ld | %s\n", (int)getpid(), name, d1, d2, d3, who);
        put(line);
    }
}

#define V(p) (*(const blasint *)(p))
#define PASS(name) static any_t f; if (!f) f = (any_t)real(name); \
    return f(a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16)
#define ARGS long a1, long a2, long a3, long a4, long a5, long a6, long a7, long a8, long a9, long a10, long a11, \
    long a12, long a13, long a14, long a15, long a16

long scipy_dgesv_64_(ARGS)  { lapack_note("dgesv n nrhs", V(a1), V(a1), V(a2)); PASS("scipy_dgesv_64_"); }
long scipy_dgetrf_64_(ARGS) { lapack_note("dgetrf m n", V(a1), V(a2), 0); PASS("scipy_dgetrf_64_"); }
long scipy_dpotrf_64_(ARGS) { lapack_note("dpotrf n", V(a2), V(a2), 0); PASS("scipy_dpotrf_64_"); }
long scipy_dgelsd_64_(ARGS) { lapack_note("dgelsd m n nrhs", V(a1), V(a2), V(a3)); PASS("scipy_dgelsd_64_"); }
long scipy_dgesdd_64_(ARGS) { lapack_note("dgesdd m n", V(a2), V(a3), 0); PASS("scipy_dgesdd_64_"); }
long scipy_dsyevd_64_(ARGS) { lapack_note("dsyevd n", V(a3), V(a3), 0); PASS("scipy_dsyevd_64_"); }
long scipy_dgeev_64_(ARGS)  { lapack_note("dgeev n", V(a3), V(a3), 0); PASS("scipy_dgeev_64_"); }
long scipy_dgeqrf_64_(ARGS) { lapack_note("dgeqrf m n", V(a1), V(a2), 0); PASS("scipy_dgeqrf_64_"); }
long scipy_dorgqr_64_(ARGS) { lapack_note("dorgqr m n k", V(a1), V(a2), V(a3)); PASS("scipy_dorgqr_64_"); }

__attribute__((destructor)) static void summary(void) {
    if (!gemm_calls && !lapack_calls) return;
    char line[640];
    snprintf(line, sizeof line,
             "%d SUMMARY dgemm %ld (logged %ld) largest M*K %ldx%ldx%ld; largest K at M>=24: %ld; largest M at K>=320: %ld;"
             " lapack %ld (logged %ld) | %s\n", (int)getpid(), gemm_calls, gemm_logged, big_m, big_n, big_k,
             gemm_max_k_m24, gemm_max_m_k320, lapack_calls, lapack_logged, who);
    put(line);
}
