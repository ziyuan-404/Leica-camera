#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>

#define TRIAL_CONTEXT "u:r:platform_app_36:s0:c512,c768"
#define CONTEXT_CAPACITY 4096
#define RESTORE_FATAL (-2)
#define ALLOWED_EXE "/data/local/tmp/18pro17pro-original-apps/frida-server-17.22.2-android-arm64-no-selinux-debug"
#define ALLOWED_PRELOAD "/data/local/tmp/18pro17pro-original-apps/libzymbiote_socket_shim.so"
#define EXPECTED_EXE_SIZE 59171616

static bool exact_process_scope(int uid, const char *executable, long long size,
                                bool regular, const char *enabled, const char *preload)
{
    return uid == 0 && executable != NULL && strcmp(executable, ALLOWED_EXE) == 0 &&
        regular && size == EXPECTED_EXE_SIZE && enabled != NULL && strcmp(enabled, "1") == 0 &&
        preload != NULL && strcmp(preload, ALLOWED_PRELOAD) == 0;
}

struct socket_meta {
    int status_flags;
    int descriptor_flags;
};

struct bind_ops {
    bool (*eligible)(void);
    int (*metadata)(int, struct socket_meta *);
    int (*block_signals)(void);
    int (*restore_signals)(void);
    int (*read_context)(char *, size_t);
    int (*write_context)(const char *);
    int (*create_socket)(const struct socket_meta *);
    int (*verify_socket_context)(int, const char *);
    int (*bind_fd)(int, const struct sockaddr *, socklen_t);
    int (*replace_fd)(int, int, int);
    int (*close_fd)(int);
    void (*event)(const char *, int, int);
};

static bool exact_zymbiote_address(const struct sockaddr *address, socklen_t length)
{
    static const char prefix[] = "/frida-zymbiote-";
    const size_t prefix_length = sizeof(prefix) - 1;
    const size_t required = offsetof(struct sockaddr_un, sun_path) + 1 + prefix_length + 32;
    if (address == NULL || length != required || address->sa_family != AF_UNIX)
        return false;
    const struct sockaddr_un *un = (const struct sockaddr_un *)address;
    if (un->sun_path[0] != '\0' || memcmp(un->sun_path + 1, prefix, prefix_length) != 0)
        return false;
    for (size_t i = 0; i < 32; ++i) {
        const unsigned char c = (unsigned char)un->sun_path[1 + prefix_length + i];
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')))
            return false;
    }
    return true;
}

/* All failures before the final successful dup preserve the original fd.
 * A failed context/mask restoration returns a fatal sentinel: the production
 * wrapper exits its own debug server rather than continuing in a changed state.
 */
static int scoped_bind(int original_fd, const struct sockaddr *address,
                       socklen_t length, const struct bind_ops *ops)
{
    struct socket_meta meta;
    char previous[CONTEXT_CAPACITY];
    char observed[CONTEXT_CAPACITY];
    int replacement = -1;
    int failure = 0;

    if (!exact_zymbiote_address(address, length) || !ops->eligible())
        return ops->bind_fd(original_fd, address, length);
    ops->event("matched", original_fd, 0);
    if (ops->metadata(original_fd, &meta) != 0)
        goto passthrough;
    if (ops->block_signals() != 0)
        goto passthrough;
    if (ops->read_context(previous, sizeof(previous)) != 0) {
        failure = errno;
        goto restore_mask;
    }

    if (ops->write_context(TRIAL_CONTEXT) != 0) {
        failure = errno;
    } else if (ops->read_context(observed, sizeof(observed)) != 0) {
        failure = errno;
    } else if (strcmp(observed, TRIAL_CONTEXT) != 0) {
        failure = EIO;
    } else {
        replacement = ops->create_socket(&meta);
        if (replacement < 0)
            failure = errno;
        else if (ops->verify_socket_context(replacement, TRIAL_CONTEXT) != 0)
            failure = errno;
    }

    /* Restore even after a failed trial write. Readback protects against a
     * successful return with an unexpected context; one retry is bounded.
     */
    bool restored = false;
    for (int attempt = 0; attempt < 2 && !restored; ++attempt) {
        if (ops->write_context(previous) == 0 &&
            ops->read_context(observed, sizeof(observed)) == 0 &&
            strcmp(previous, observed) == 0)
            restored = true;
    }
    if (!restored) {
        if (replacement >= 0)
            ops->close_fd(replacement);
        ops->event("fatal-context-restore", original_fd, errno);
        return RESTORE_FATAL;
    }

restore_mask:
    if (ops->restore_signals() != 0) {
        if (replacement >= 0)
            ops->close_fd(replacement);
        ops->event("fatal-signal-restore", original_fd, errno);
        return RESTORE_FATAL;
    }
    if (failure != 0 || replacement < 0) {
        if (replacement >= 0)
            ops->close_fd(replacement);
        errno = failure != 0 ? failure : EIO;
        goto passthrough;
    }

    /* Bind the new socket first. An unsuccessful bind/dup cannot consume the
     * original GSocket descriptor. Abstract addresses disappear on close.
     */
    if (ops->bind_fd(replacement, address, length) != 0) {
        failure = errno;
        ops->close_fd(replacement);
        errno = failure;
        goto passthrough;
    }
    if (ops->replace_fd(replacement, original_fd, meta.descriptor_flags) != original_fd) {
        failure = errno;
        ops->close_fd(replacement);
        errno = failure;
        goto passthrough;
    }
    ops->close_fd(replacement);
    ops->event("replaced-bound-fd", original_fd, 0);
    return 0;

passthrough:
    ops->event("passthrough", original_fd, errno);
    return ops->bind_fd(original_fd, address, length);
}

#ifndef ZYMBIOTE_SHIM_TEST
#include <dlfcn.h>
#include <pthread.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>

typedef int (*bind_function)(int, const struct sockaddr *, socklen_t);
static bind_function original_bind;
static bool allowed_process;
static pid_t owner_pid;
static pthread_once_t initialize_once = PTHREAD_ONCE_INIT;
static __thread sigset_t previous_signal_mask;

static void record_event(const char *stage, int fd, int error)
{
    const int saved = errno;
    char line[256];
    int n = snprintf(line, sizeof(line),
                     "zymbiote-socket-shim pid=%ld stage=%s fd=%d errno=%d\n",
                     (long)getpid(), stage, fd, error);
    if (n > 0 && (size_t)n < sizeof(line))
        (void)write(STDERR_FILENO, line, (size_t)n);
    errno = saved;
}

static void initialize(void)
{
    original_bind = (bind_function)dlsym(RTLD_NEXT, "bind");
    char executable[1024];
    ssize_t n = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
    struct stat st;
    const char *enabled = getenv("FRIDA_ZYMBIOTE_SHIM_ENABLE");
    const char *preload = getenv("LD_PRELOAD");
    owner_pid = getpid();
    if (n > 0 && (size_t)n < sizeof(executable)) {
        executable[n] = '\0';
        if (stat("/proc/self/exe", &st) == 0)
            allowed_process = exact_process_scope((int)getuid(), executable, (long long)st.st_size,
                                                   S_ISREG(st.st_mode), enabled, preload);
    }
    if (allowed_process && unsetenv("LD_PRELOAD") != 0) {
        record_event("fatal-clearing-owned-preload-environment", -1, errno);
        _exit(125);
    }
    record_event(allowed_process ? "enabled-path-size-guard" : "disabled-guard", -1, 0);
}

__attribute__((constructor))
static void initialize_preload(void)
{
    pthread_once(&initialize_once, initialize);
}

static bool eligible(void)
{
    return allowed_process && getpid() == owner_pid && getuid() == 0;
}

static int metadata(int fd, struct socket_meta *meta)
{
    int type = 0;
    socklen_t type_length = sizeof(type);
    struct sockaddr_un local;
    socklen_t local_length = sizeof(local);
    if (getsockopt(fd, SOL_SOCKET, SO_TYPE, &type, &type_length) != 0 ||
        type_length != sizeof(type) || type != SOCK_STREAM ||
        getsockname(fd, (struct sockaddr *)&local, &local_length) != 0 ||
        local.sun_family != AF_UNIX || local_length != offsetof(struct sockaddr_un, sun_path)) {
        errno = EINVAL;
        return -1;
    }
    meta->status_flags = fcntl(fd, F_GETFL);
    meta->descriptor_flags = fcntl(fd, F_GETFD);
    if (meta->status_flags == -1 || meta->descriptor_flags == -1)
        return -1;
    return 0;
}

static int block_signals(void)
{
    sigset_t all;
    sigfillset(&all);
    int result = pthread_sigmask(SIG_BLOCK, &all, &previous_signal_mask);
    if (result != 0)
        errno = result;
    return result == 0 ? 0 : -1;
}

static int restore_signals(void)
{
    int result = pthread_sigmask(SIG_SETMASK, &previous_signal_mask, NULL);
    if (result != 0)
        errno = result;
    return result == 0 ? 0 : -1;
}

static int read_context(char *out, size_t capacity)
{
    int fd = open("/proc/thread-self/attr/sockcreate", O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return -1;
    ssize_t n;
    do { n = read(fd, out, capacity - 1); } while (n < 0 && errno == EINTR);
    const int saved = errno;
    close(fd);
    errno = saved;
    if (n < 0)
        return -1;
    if ((size_t)n == capacity - 1) {
        errno = EOVERFLOW;
        return -1;
    }
    out[n] = '\0';
    while (n > 0 && (out[n - 1] == '\0' || out[n - 1] == '\n'))
        out[--n] = '\0';
    return 0;
}

static int write_context(const char *context)
{
    int fd = open("/proc/thread-self/attr/sockcreate", O_WRONLY | O_CLOEXEC);
    if (fd < 0)
        return -1;
    const size_t length = context[0] != '\0' ? strlen(context) + 1 : 0;
    ssize_t n;
    do { n = write(fd, length != 0 ? context : NULL, length); } while (n < 0 && errno == EINTR);
    int saved = n < 0 ? errno : EIO;
    close(fd);
    if (n != (ssize_t)length) {
        errno = saved;
        return -1;
    }
    return 0;
}

static int create_socket(const struct socket_meta *meta)
{
    int flags = SOCK_STREAM;
    if ((meta->status_flags & O_NONBLOCK) != 0)
        flags |= SOCK_NONBLOCK;
    if ((meta->descriptor_flags & FD_CLOEXEC) != 0)
        flags |= SOCK_CLOEXEC;
    int fd = socket(AF_UNIX, flags, 0);
    if (fd < 0)
        return -1;
    if (fcntl(fd, F_SETFL, meta->status_flags) != 0) {
        const int saved = errno;
        close(fd);
        errno = saved;
        return -1;
    }
    return fd;
}

static int verify_socket_context(int fd, const char *context)
{
    char actual[CONTEXT_CAPACITY];
    ssize_t n = fgetxattr(fd, "security.selinux", actual, sizeof(actual) - 1);
    if (n < 0)
        return -1;
    actual[n] = '\0';
    if (strcmp(actual, context) != 0) {
        errno = EIO;
        return -1;
    }
    return 0;
}

static int replace_fd(int replacement, int original_fd, int descriptor_flags)
{
    return dup3(replacement, original_fd, (descriptor_flags & FD_CLOEXEC) != 0 ? O_CLOEXEC : 0);
}

static const struct bind_ops production_ops = {
    eligible, metadata, block_signals, restore_signals, read_context, write_context,
    create_socket, verify_socket_context, NULL, replace_fd, close, record_event
};

__attribute__((visibility("default")))
int bind(int fd, const struct sockaddr *address, socklen_t length)
{
    pthread_once(&initialize_once, initialize);
    if (original_bind == NULL) {
        errno = ENOSYS;
        return -1;
    }
    struct bind_ops ops = production_ops;
    ops.bind_fd = original_bind;
    int result = scoped_bind(fd, address, length, &ops);
    if (result == RESTORE_FATAL) {
        record_event("exiting-owned-debug-server", fd, 125);
        _exit(125);
    }
    return result;
}
#endif
