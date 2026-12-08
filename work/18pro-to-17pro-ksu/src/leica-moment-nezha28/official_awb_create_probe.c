#define _GNU_SOURCE
#include <dlfcn.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <unistd.h>

// Constructor compatibility only: no camera/HAL requests or synthetic AWB frames.
// Cache writes by original constructors/destructors stay in this process's mount.
int main(int argc, char **argv) {
    if (argc != 3 || strcmp(argv[1], "pandora_sunny_stx9500u_wide_ii") ||
        strcmp(argv[2], "/data/local/tmp/leica-original-awb-cache-20261008")) return 2;
    setvbuf(stdout, NULL, _IONBF, 0);
    if (unshare(CLONE_NEWNS) || mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)) {
        perror("private mounts"); return 3;
    }
    FILE *maps = fopen("/proc/self/mountinfo", "r");
    if (!maps) return 3;
    char line[16384];
    while (fgets(line, sizeof(line), maps)) {
        if (!strchr(line, '\n') || strstr(line, " shared:") || strstr(line, " master:")) {
            fclose(maps); return 3;
        }
    }
    if (ferror(maps)) { fclose(maps); return 3; }
    fclose(maps);
    if (mount(argv[2], "/data/vendor/camera", NULL, MS_BIND, NULL)) {
        perror("private cache"); return 3;
    }
    puts("privateCache=1 cameraRequests=0 targetSensorTuningUnchanged=1");
    // A separate process has no target protobuf pool to collide with the source.
    void *h = dlopen("/data/local/tmp/leica-original-awb-load-20261008/libawbcore.so", RTLD_NOW | RTLD_LOCAL);
    if (!h) { fprintf(stderr, "%s\n", dlerror()); return 4; }
    int (*create)(void *) = dlsym(h, "_Z9AWBCreateP16MiAWBCreateParam");
    int (*destroy)(void *) = dlsym(h, "_Z10AWBDestroyP17MiAWBDestroyParam");
    void **instances = dlsym(h, "awbcore");
    if (!create || !destroy || !instances || instances[0]) return 4;
    struct { uint32_t camera; uint32_t padding; const char *sensor; } param = {0, 0, argv[1]};
    int status = create(&param);
    printf("originalCreate=%d sourceInstance=%d\n", status, instances[0] != NULL);
    if (status || !instances[0]) return 5;
    uint32_t camera = 0;
    status = destroy(&camera);
    printf("originalDestroy=%d sourceInstanceCleared=%d\n", status, instances[0] == NULL);
    return status || instances[0] ? 6 : 0;
}
