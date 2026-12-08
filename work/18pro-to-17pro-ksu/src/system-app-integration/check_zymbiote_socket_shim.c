#define ZYMBIOTE_SHIM_TEST
#include "zymbiote_socket_shim.c"
#include <assert.h>

enum failure_point {
    NONE, METADATA, BLOCK, READ_PREVIOUS, SET_TRIAL, READ_TRIAL,
    CREATE, VERIFY, RESTORE_ONCE, RESTORE_ALWAYS, UNBLOCK, NEW_BIND, DUPLICATE
};

static struct {
    enum failure_point fail;
    bool eligible;
    bool blocked;
    bool new_open;
    bool new_bound;
    bool original_replaced;
    char context[CONTEXT_CAPACITY];
    char previous[CONTEXT_CAPACITY];
    int read_count;
    int restore_count;
    int old_bind_count;
    int event_count;
    int duplicate_count;
    int status_flags;
    int descriptor_flags;
} state;

static int denied(void)
{
    errno = EACCES;
    return -1;
}

static bool test_eligible(void) { return state.eligible; }

static int test_metadata(int fd, struct socket_meta *meta)
{
    assert(fd == 10);
    if (state.fail == METADATA)
        return denied();
    meta->status_flags = state.status_flags;
    meta->descriptor_flags = state.descriptor_flags;
    return 0;
}

static int test_block(void)
{
    if (state.fail == BLOCK)
        return denied();
    assert(!state.blocked);
    state.blocked = true;
    return 0;
}

static int test_unblock(void)
{
    assert(state.blocked);
    if (state.fail == UNBLOCK)
        return denied();
    state.blocked = false;
    return 0;
}

static int test_read(char *out, size_t capacity)
{
    assert(state.blocked);
    ++state.read_count;
    if ((state.fail == READ_PREVIOUS && state.read_count == 1) ||
        (state.fail == READ_TRIAL && state.read_count == 2))
        return denied();
    assert(strlen(state.context) + 1 <= capacity);
    strcpy(out, state.context);
    return 0;
}

static int test_write(const char *context)
{
    assert(state.blocked);
    if (strcmp(context, TRIAL_CONTEXT) == 0) {
        if (state.fail == SET_TRIAL)
            return denied();
    } else {
        assert(strcmp(context, state.previous) == 0);
        ++state.restore_count;
        if (state.fail == RESTORE_ALWAYS ||
            (state.fail == RESTORE_ONCE && state.restore_count == 1))
            return denied();
    }
    strcpy(state.context, context);
    return 0;
}

static int test_create(const struct socket_meta *meta)
{
    assert(state.blocked && strcmp(state.context, TRIAL_CONTEXT) == 0);
    assert(meta->status_flags == state.status_flags);
    assert(meta->descriptor_flags == state.descriptor_flags);
    if (state.fail == CREATE)
        return denied();
    state.new_open = true;
    return 20;
}

static int test_verify(int fd, const char *context)
{
    assert(fd == 20 && state.new_open && strcmp(context, TRIAL_CONTEXT) == 0);
    if (state.fail == VERIFY)
        return denied();
    return 0;
}

static int test_bind(int fd, const struct sockaddr *address, socklen_t length)
{
    (void)address;
    (void)length;
    assert(!state.blocked && strcmp(state.context, state.previous) == 0);
    if (fd == 10) {
        /* Every fallback must leave the original fd and abstract name intact. */
        assert(!state.original_replaced && !state.new_open && !state.new_bound);
        ++state.old_bind_count;
        return 0;
    }
    assert(fd == 20 && state.new_open && !state.original_replaced);
    if (state.fail == NEW_BIND)
        return denied();
    state.new_bound = true;
    return 0;
}

static int test_dup(int replacement, int original, int flags)
{
    assert(replacement == 20 && original == 10 && flags == state.descriptor_flags);
    assert(state.new_bound && state.new_open && !state.blocked);
    assert(strcmp(state.context, state.previous) == 0);
    ++state.duplicate_count;
    if (state.fail == DUPLICATE)
        return denied();
    state.original_replaced = true;
    return original;
}

static int test_close(int fd)
{
    assert(fd == 20 && state.new_open);
    state.new_open = false;
    state.new_bound = false;
    return 0;
}

static void test_event(const char *stage, int fd, int error)
{
    (void)stage;
    (void)error;
    assert(fd == 10);
    ++state.event_count;
}

static const struct bind_ops ops = {
    test_eligible, test_metadata, test_block, test_unblock, test_read, test_write,
    test_create, test_verify, test_bind, test_dup, test_close, test_event
};

static socklen_t valid_address(struct sockaddr_un *address)
{
    memset(address, 0, sizeof(*address));
    address->sun_family = AF_UNIX;
    static const char name[] = "/frida-zymbiote-0123456789abcdef0123456789abcdef";
    memcpy(address->sun_path + 1, name, sizeof(name) - 1);
    return (socklen_t)(offsetof(struct sockaddr_un, sun_path) + 1 + sizeof(name) - 1);
}

static void reset(enum failure_point failure, const char *previous)
{
    memset(&state, 0, sizeof(state));
    state.fail = failure;
    state.eligible = true;
    state.status_flags = O_RDWR | O_NONBLOCK;
    state.descriptor_flags = FD_CLOEXEC;
    strcpy(state.previous, previous);
    strcpy(state.context, previous);
}

int main(void)
{
    assert(exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, "1", ALLOWED_PRELOAD));
    assert(!exact_process_scope(2000, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, "1", ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, "/system/bin/app_process64", EXPECTED_EXE_SIZE, true, "1", ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE - 1, true, "1", ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, false, "1", ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, NULL, ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, "0", ALLOWED_PRELOAD));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, "1", NULL));
    assert(!exact_process_scope(0, ALLOWED_EXE, EXPECTED_EXE_SIZE, true, "1", "/other.so"));
    struct sockaddr_un address;
    socklen_t length = valid_address(&address);
    assert(exact_zymbiote_address((struct sockaddr *)&address, length));
    assert(!exact_zymbiote_address(NULL, length));
    assert(!exact_zymbiote_address((struct sockaddr *)&address, length - 1));
    assert(!exact_zymbiote_address((struct sockaddr *)&address, length + 1));
    address.sun_path[0] = '/';
    assert(!exact_zymbiote_address((struct sockaddr *)&address, length));
    length = valid_address(&address);
    address.sun_path[sizeof("/frida-zymbiote-")] = 'G';
    assert(!exact_zymbiote_address((struct sockaddr *)&address, length));
    length = valid_address(&address);
    address.sun_path[8] = '-';
    assert(!exact_zymbiote_address((struct sockaddr *)&address, length));
    length = valid_address(&address);

    int cases = 0;
    for (int failure = NONE; failure <= DUPLICATE; ++failure) {
        reset((enum failure_point)failure, "");
        int result = scoped_bind(10, (struct sockaddr *)&address, length, &ops);
        if (failure == RESTORE_ALWAYS || failure == UNBLOCK) {
            assert(result == RESTORE_FATAL);
            assert(state.blocked && !state.original_replaced && !state.new_open);
            assert(state.old_bind_count == 0 && state.duplicate_count == 0);
        } else {
            assert(result == 0 && !state.blocked && !state.new_open);
            assert(strcmp(state.context, state.previous) == 0);
            bool success = failure == NONE || failure == RESTORE_ONCE;
            assert(state.original_replaced == success);
            assert(state.old_bind_count == (success ? 0 : 1));
        }
        ++cases;
    }
    reset(NONE, "u:r:ksu:s0");
    state.status_flags = O_RDWR;
    state.descriptor_flags = 0;
    assert(scoped_bind(10, (struct sockaddr *)&address, length, &ops) == 0);
    assert(state.original_replaced && strcmp(state.context, "u:r:ksu:s0") == 0);
    ++cases;

    reset(NONE, "");
    state.eligible = false;
    assert(scoped_bind(10, (struct sockaddr *)&address, length, &ops) == 0);
    assert(state.event_count == 0 && state.read_count == 0 && !state.original_replaced);
    ++cases;
    reset(NONE, "");
    assert(scoped_bind(10, (struct sockaddr *)&address, length + 1, &ops) == 0);
    assert(state.event_count == 0 && state.read_count == 0 && !state.original_replaced);
    ++cases;
    printf("PASS %d scoped bind/rollback cases, 7 exact-address guards and 9 process/preload guards\n", cases);
    return 0;
}
