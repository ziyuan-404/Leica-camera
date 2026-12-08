/* Only the module host's Unix stream socketpairs cross into the camera HAL. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>

static int socket_context(const char *value, size_t length) {
  int fd = open("/proc/thread-self/attr/sockcreate", O_WRONLY | O_CLOEXEC);
  if (fd < 0) return -1;
  ssize_t result = write(fd, value, length);
  int error = errno;
  close(fd);
  errno = error;
  return result == (ssize_t)length ? 0 : -1;
}

int socketpair(int domain, int type, int protocol, int pair[2]) {
  if (domain != AF_UNIX || (type & 0xf) != SOCK_STREAM)
    return (int)syscall(__NR_socketpair, domain, type, protocol, pair);
  const char *context = "u:r:hal_camera_default:s0";
  char previous[128];
  int fd = open("/proc/thread-self/attr/sockcreate", O_RDONLY | O_CLOEXEC);
  if (fd < 0) return -1;
  ssize_t length = read(fd, previous, sizeof(previous));
  int error = errno;
  close(fd);
  if (length < 0 || length == sizeof(previous)) { errno = length < 0 ? error : EOVERFLOW; return -1; }
  if (socket_context(context, strlen(context))) return -1;
  int result = (int)syscall(__NR_socketpair, domain, type, protocol, pair);
  error = errno;
  if (socket_context(previous, (size_t)length)) {
    /* No caller may continue with a changed per-thread creation context. */
    fputs("CAMERA_SOCKET_CONTEXT_RESTORE_FAILED\n", stderr);
    _exit(125);
  }
  errno = error;
  return result;
}

__attribute__((constructor)) static void camera_socket_context_check(void) {
  int pair[2] = {-1, -1};
  char actual[128] = {0};
  socklen_t length = sizeof(actual) - 1;
  if (geteuid() != 0 || socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair) ||
      getsockopt(pair[0], SOL_SOCKET, SO_PEERSEC, actual, &length) ||
      strcmp(actual, "u:r:hal_camera_default:s0")) {
    fputs("CAMERA_SOCKET_CONTEXT_FAILED\n", stderr);
    _exit(125);
  }
  close(pair[0]); close(pair[1]);
  fprintf(stderr, "CAMERA_SOCKET_CONTEXT_READY peer=%s policyUnchanged=1\n", actual);
}
