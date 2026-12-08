/* On-device check: run with LD_PRELOAD=leica-socket-label.so, as root. */
#include <assert.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static void *check_thread(void *unused) {
  (void)unused;
  int pair[2];
  assert(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair) == 0);
  for (int i = 0; i < 2; i++) {
    char context[128] = {0};
    socklen_t length = sizeof(context) - 1;
    assert(getsockopt(pair[i], SOL_SOCKET, SO_PEERSEC, context, &length) == 0);
    assert(strcmp(context, "u:r:hal_camera_default:s0") == 0);
    char sent = 'L', got = 0;
    assert(write(pair[i], &sent, 1) == 1);
    assert(read(pair[1-i], &got, 1) == 1 && got == sent);
  }
  close(pair[0]); close(pair[1]);
  int tcp = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  struct sockaddr_in local = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  assert(tcp >= 0 && bind(tcp, (struct sockaddr *)&local, sizeof(local)) == 0);
  close(tcp);
  return NULL;
}

int main(int argc, char **argv) {
  check_thread(NULL);
  pthread_t thread;
  assert(pthread_create(&thread, NULL, check_thread, NULL) == 0);
  assert(pthread_join(thread, NULL) == 0);
  if (argc == 1) {
    execl(argv[0], argv[0], "after-exec", (char *)NULL);
    return 1;
  }
  puts("PASS: Unix peer labels, both directions, TCP binding, new thread and re-exec");
  return 0;
}
