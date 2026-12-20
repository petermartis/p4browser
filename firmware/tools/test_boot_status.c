#include "boot_status.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

long long boot_status_test_time_us(void) { return 1234567; }
int main(void)
{
    char text[BOOT_STATUS_TEXT_SIZE];
    assert(boot_status_snapshot(text, sizeof(text)) == 0 && text[0] == 0);
    boot_status_write("WIFI", "connected %s", "PM_IoT");
    assert(boot_status_snapshot(text, sizeof(text)) == 1);
    assert(strstr(text, "[      1.234] WIFI     connected PM_IoT"));
    boot_status_write("TEST", "line\nbreak\033[31m");
    boot_status_snapshot(text, sizeof(text));
    assert(strstr(text, "line?break?[31m"));
    for (unsigned i = 0; i < BOOT_STATUS_ROWS + 5; i++)
        boot_status_write("ROW", "entry-%03u", i);
    boot_status_snapshot(text, sizeof(text));
    assert(!strstr(text, "entry-004"));
    assert(strstr(text, "entry-005"));
    assert(strstr(text, "entry-032"));
    unsigned rows = 1;
    for (char *p = text; *p; p++) rows += *p == '\n';
    assert(rows == BOOT_STATUS_ROWS);
    char tiny[2] = {'x', 'y'};
    boot_status_snapshot(tiny, 1);
    assert(tiny[0] == 0 && tiny[1] == 'y');
    boot_status_snapshot(NULL, 0);
    char long_text[1000];
    memset(long_text, 'a', sizeof(long_text) - 1);
    long_text[sizeof(long_text) - 1] = 0;
    boot_status_write("LONGSTAGENAME", "%s", long_text);
    boot_status_snapshot(text, sizeof(text));
    char *last = strrchr(text, '\n') + 1;
    assert(strlen(last) == BOOT_STATUS_COLS - 1);
    uint32_t before = boot_status_snapshot(text, sizeof(text));
    boot_status_finish();
    assert(!boot_status_active());
    boot_status_write("LATE", "must not redraw dashboard");
    assert(boot_status_snapshot(text, sizeof(text)) == before);
    assert(!strstr(text, "must not redraw"));
    puts("PASS: timestamps, sanitization, rolling rows, bounds, truncation, video handoff freeze");
}
