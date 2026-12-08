/* Disposable attach target: no App, ART, images, sockets, or policy writes. */
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    char context[256] = "unavailable";
    FILE *file = fopen("/proc/self/attr/current", "r");
    if (file != NULL) {
        if (fgets(context, sizeof(context), file) == NULL)
            strcpy(context, "unavailable");
        fclose(file);
    }
    context[strcspn(context, "\r\n")] = '\0';
    printf("READY pid=%d uid=%u gid=%u context=%s watchdog_seconds=60\n",
           (int)getpid(), (unsigned)getuid(), (unsigned)getgid(), context);
    if (fflush(stdout) != 0)
        return 1;
    alarm(60);
    for (;;)
        pause();
}
