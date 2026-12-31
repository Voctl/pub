#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/utsname.h>
#include <unistd.h>

#define VERSION "0.1.0"

static int
read_meminfo(const char *wanted, unsigned long long *value)
{
    FILE *fp;
    char line[256];
    char key[64];
    char unit[16];
    unsigned long long amount;
    int found = 0;

    fp = fopen("/proc/meminfo", "r");
    if (fp == NULL)
        return -1;

    while (fgets(line, sizeof(line), fp) != NULL) {
        if (sscanf(line, "%63[^:]: %llu %15s", key, &amount, unit) == 3 &&
            strcmp(key, wanted) == 0) {
            *value = amount;
            found = 1;
            break;
        }
    }

    fclose(fp);
    return found ? 0 : -1;
}

static int
read_alpine_release(char *release, size_t size)
{
    FILE *fp;
    size_t length;

    fp = fopen("/etc/alpine-release", "r");
    if (fp == NULL)
        return -1;

    if (fgets(release, (int)size, fp) == NULL) {
        fclose(fp);
        return -1;
    }

    fclose(fp);
    length = strlen(release);
    while (length > 0 && (release[length - 1] == '\n' || release[length - 1] == '\r'))
        release[--length] = '\0';

    return 0;
}

static int
read_uptime(double *seconds)
{
    FILE *fp;
    int result;

    fp = fopen("/proc/uptime", "r");
    if (fp == NULL)
        return -1;

    result = fscanf(fp, "%lf", seconds);
    fclose(fp);
    return result == 1 ? 0 : -1;
}

static void
print_uptime(void)
{
    double seconds;
    unsigned long long total;
    unsigned long long days;
    unsigned long long hours;
    unsigned long long minutes;

    if (read_uptime(&seconds) != 0 || seconds < 0.0) {
        puts("uptime:   unavailable");
        return;
    }

    total = (unsigned long long)seconds;
    days = total / 86400ULL;
    hours = (total % 86400ULL) / 3600ULL;
    minutes = (total % 3600ULL) / 60ULL;

    printf("uptime:   %llud %02llu:%02llu\n", days, hours, minutes);
}

static void
print_memory(void)
{
    unsigned long long total;
    unsigned long long available;
    unsigned long long used;

    if (read_meminfo("MemTotal", &total) != 0 ||
        read_meminfo("MemAvailable", &available) != 0 || available > total) {
        puts("memory:   unavailable");
        return;
    }

    used = total - available;
    printf("memory:   %.2f / %.2f GiB\n",
           (double)used / 1048576.0,
           (double)total / 1048576.0);
}

static void
usage(FILE *stream)
{
    fprintf(stream,
            "usage: voctl-stat [--help] [--version]\n"
            "print a compact summary of the current Linux environment\n");
}

int
main(int argc, char **argv)
{
    struct utsname system;
    char hostname[256] = "unknown";
    char release[64] = "unknown";

    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        usage(stdout);
        return EXIT_SUCCESS;
    }

    if (argc == 2 && strcmp(argv[1], "--version") == 0) {
        printf("voctl-stat %s\n", VERSION);
        return EXIT_SUCCESS;
    }

    if (argc != 1) {
        usage(stderr);
        return EXIT_FAILURE;
    }

    if (gethostname(hostname, sizeof(hostname) - 1) != 0)
        (void)strcpy(hostname, "unknown");
    hostname[sizeof(hostname) - 1] = '\0';

    puts("voctl-stat");
    puts("----------");
    printf("host:     %s\n", hostname);

    if (uname(&system) == 0) {
        printf("system:   %s %s\n", system.sysname, system.machine);
        printf("kernel:   %s\n", system.release);
    } else {
        puts("system:   unavailable");
        puts("kernel:   unavailable");
    }

    if (read_alpine_release(release, sizeof(release)) == 0)
        printf("alpine:   %s\n", release);
    else
        puts("alpine:   unavailable");

    print_uptime();
    print_memory();
    return EXIT_SUCCESS;
}
