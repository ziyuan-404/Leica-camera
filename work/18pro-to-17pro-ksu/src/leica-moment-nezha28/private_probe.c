#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <unistd.h>

// Keep original absolute camera paths visible only to this short-lived probe.
int main(int argc, char **argv) {
    if (argc < 2) return 2;
    if (unshare(CLONE_NEWNS) || mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)) {
        perror("private namespace"); return 3;
    }
    FILE *maps = fopen("/proc/self/mountinfo", "r");
    if (!maps) return 3;
    char line[16384];
    while (fgets(line, sizeof(line), maps)) {
        if (!strchr(line, '\n') || strstr(line, " shared:") || strstr(line, " master:")) {
            fclose(maps); fputs("Mount propagation remains enabled\n", stderr); return 3;
        }
    }
    if (ferror(maps)) { fclose(maps); return 3; }
    fclose(maps);
    if (mount("/data/local/tmp/leica-moment-nezha28/etc", "/odm/etc/camera", NULL, MS_BIND, NULL) ||
        mount("/data/local/tmp/leica-moment-nezha28/cache", "/data/vendor/camera", NULL, MS_BIND, NULL)) {
        perror("private bind"); return 4;
    }
    puts("privateMountPropagationDisabled=1");
    fflush(stdout);
    execv(argv[1], argv + 1);
    perror("probe exec");
    return errno ? 5 : 0;
}
