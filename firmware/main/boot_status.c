#include "boot_status.h"
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#ifdef BOOT_STATUS_HOST_TEST
/* Tests supply a deterministic timestamp; firmware always uses esp_timer. */
extern long long boot_status_test_time_us(void);
#define NOW_US() boot_status_test_time_us()
#define LOCK() ((void)0)
#define UNLOCK() ((void)0)
#else
#include "freertos/FreeRTOS.h"
#include "esp_timer.h"
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
#define NOW_US() esp_timer_get_time()
#define LOCK() portENTER_CRITICAL(&s_lock)
#define UNLOCK() portEXIT_CRITICAL(&s_lock)
#endif

static char s_lines[BOOT_STATUS_ROWS][BOOT_STATUS_COLS];
static unsigned s_head, s_count;
static uint32_t s_generation;
static int s_active = 1;

void boot_status_write(const char *stage, const char *fmt, ...)
{
    char message[BOOT_STATUS_COLS], line[BOOT_STATUS_COLS];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(message, sizeof(message), fmt, ap);
    va_end(ap);
    long long ms = NOW_US() / 1000;
    int n = snprintf(line, sizeof(line), "[%7lld.%03lld] %-8.8s ",
                     ms / 1000, ms % 1000, stage ? stage : "BOOT");
    if (n < 0) return;
    size_t off = (size_t)n < sizeof(line) ? (size_t)n : sizeof(line) - 1;
    size_t copy = strnlen(message, sizeof(line) - off - 1);
    memcpy(line + off, message, copy);
    line[off + copy] = 0;
    /* One event occupies one physical line. Reject control/ANSI sequences and
     * non-ASCII bytes so arbitrary status text cannot change console layout. */
    for (size_t i = 0; line[i]; i++)
        if ((unsigned char)line[i] < 32 || (unsigned char)line[i] > 126) line[i] = '?';
    LOCK();
    if (s_active) {
        memcpy(s_lines[s_head], line, sizeof(line));
        s_head = (s_head + 1) % BOOT_STATUS_ROWS;
        if (s_count < BOOT_STATUS_ROWS) s_count++;
        s_generation++;
    }
    UNLOCK();
}

uint32_t boot_status_snapshot(char *out, size_t capacity)
{
    size_t used = 0;
    LOCK();
    if (capacity) out[0] = 0;
    for (unsigned i = 0; i < s_count && used + 1 < capacity; i++) {
        unsigned row = (s_head + BOOT_STATUS_ROWS - s_count + i) % BOOT_STATUS_ROWS;
        size_t len = strlen(s_lines[row]);
        if (len > capacity - used - 1) len = capacity - used - 1;
        memcpy(out + used, s_lines[row], len);
        used += len;
        if (i + 1 < s_count && used + 1 < capacity) out[used++] = '\n';
        out[used] = 0;
    }
    uint32_t generation = s_generation;
    UNLOCK();
    return generation;
}

void boot_status_finish(void)
{
    LOCK();
    s_active = 0;
    UNLOCK();
}

int boot_status_active(void)
{
    LOCK();
    int active = s_active;
    UNLOCK();
    return active;
}
