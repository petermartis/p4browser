#pragma once
#include <stddef.h>
#include <stdint.h>

#define BOOT_STATUS_ROWS 28
#define BOOT_STATUS_COLS 112
#define BOOT_STATUS_TEXT_SIZE (BOOT_STATUS_ROWS * BOOT_STATUS_COLS + 1)

/* Explicit milestones only: never pass passwords, tokens or credential URLs. */
void boot_status_write(const char *stage, const char *fmt, ...)
    __attribute__((format(printf, 2, 3)));
/* Returns generation; always NUL-terminates when capacity > 0. */
uint32_t boot_status_snapshot(char *out, size_t capacity);
void boot_status_finish(void);
int boot_status_active(void);
