#include <signal.h>
#include <string.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif

static volatile sig_atomic_t g_running = 1;

static void handle_signal(int sig) {
    (void)sig;
    g_running = 0;
}

int main(int argc, char *argv[]) {
    const char *title = "GeForce NOW Game";
    for (int i = 1; i + 1 < argc; i++) {
        if (strcmp(argv[i], "--title") == 0) {
            title = argv[i + 1];
            break;
        }
    }

#ifdef __linux__
    if (title && title[0] != '\0') {
        prctl(PR_SET_NAME, title, 0, 0, 0);
    }
#endif

    signal(SIGTERM, handle_signal);
    signal(SIGINT, handle_signal);

    while (g_running) {
        pause();
    }
    return 0;
}
