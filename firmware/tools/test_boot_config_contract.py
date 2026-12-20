#!/usr/bin/env python3
"""Source-contract checks only: not an LVGL/device or scheduler simulation.

Run: python3 tools/test_boot_config_contract.py
Hardware acceptance still requires taps during decode failures and recovery.
"""
from pathlib import Path
import unittest

MAIN = Path(__file__).resolve().parents[1] / "main"
BROWSER = (MAIN / "browser.c").read_text()
REMOTE = (MAIN / "remote.c").read_text()


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[opening + 1:end - 1]


class BootConfigContract(unittest.TestCase):
    def test_available_only_on_visible_boot_screen(self):
        body = function(BROWSER, "static bool boot_config_available(void)")
        for guard in ("boot_status_active()", "!s_remote_ui_active",
                      "!settings_active()", "!lv_obj_has_flag(s_boot_console, LV_OBJ_FLAG_HIDDEN)",
                      "lv_screen_active() == lv_obj_get_screen(s_boot_console)"):
            self.assertIn(guard, body)

    def test_callback_bounded_single_worker_and_retry_on_failure(self):
        body = function(BROWSER, "static void on_boot_config(")
        self.assertIn("!boot_config_available()", body)
        self.assertIn("__atomic_exchange_n(&s_boot_config_pending, true", body)
        self.assertIn('xTaskCreate(boot_config_worker, "bootcfg", 12288, NULL, 5, NULL) != pdPASS', body)
        self.assertIn("__atomic_store_n(&s_boot_config_pending, false", body)
        self.assertNotIn("settings_open(", body)
        self.assertNotIn("browser_lvgl_trylock", body)

    def test_worker_checks_and_opens_under_same_bounded_lock(self):
        body = function(BROWSER, "static void boot_config_worker(")
        self.assertLess(body.index("browser_lvgl_trylock(1500)"), body.index("if (boot_config_available())"))
        self.assertLess(body.index("if (boot_config_available())"), body.index("remote_boot_config_manual();"))
        self.assertLess(body.index("remote_boot_config_manual();"), body.index("settings_open();"))
        self.assertLess(body.index("settings_open();"), body.index("browser_lvgl_unlock();"))
        self.assertLess(body.index("browser_lvgl_unlock();"), body.index("__atomic_store_n(&s_boot_config_pending, false"))
        self.assertIn("vTaskDelete(NULL);", body)
        self.assertNotIn("settings_open_boot", body)
        self.assertNotIn("settings_close", body)

    def test_watchdog_cannot_claim_or_close_manual_screen(self):
        manual = function(REMOTE, "void remote_boot_config_manual(void)")
        self.assertIn("s_boot_hint_open = false;", manual)
        body = function(REMOTE, "static void boot_watchdog(void *arg)")
        closing = body[:body.index("int64_t since")]
        self.assertLess(closing.index("browser_lvgl_trylock(1500)"), closing.index("if (s_boot_hint_open)"))
        self.assertLess(closing.index("settings_close();"), closing.index("browser_lvgl_unlock();"))
        opening = body[body.index("/* Serialize the final check") :]
        self.assertLess(opening.index("browser_lvgl_trylock(1500)"), opening.index("if (settings_active())"))
        self.assertLess(opening.index("if (settings_active())"), opening.index("settings_open_boot();"))
        self.assertLess(opening.index("settings_open_boot();"), opening.index("s_boot_hint_open = settings_active();"))

    def test_handoff_loser_returns_before_freeze_or_hide(self):
        self.assertIn("extern bool   remote_ui_ready(size_t jpeg_bytes);", REMOTE)
        body = function(BROWSER, "bool remote_ui_ready(size_t jpeg_bytes)")
        refusal = body.index("if (settings_active())")
        self.assertLess(body.index("xSemaphoreTake(s_lvgl_lock"), refusal)
        self.assertLess(refusal, body.index("return false;"))
        self.assertLess(body.index("return false;"), body.index("s_remote_ui_active = true;"))
        self.assertLess(body.index('boot_status_write("VIDEO"'), body.index("boot_status_finish();"))
        self.assertLess(body.index("boot_status_finish();"), body.index("LV_OBJ_FLAG_HIDDEN"))
        self.assertIn("return true;", body)

    def test_first_decode_must_win_handoff_before_blit(self):
        body = function(REMOTE, "static void present_frame(")
        self.assertLess(body.index("if (r != ESP_OK)"), body.index("if (boot_status_active())"))
        self.assertIn("if (!remote_ui_ready(jlen)) return;", body)
        self.assertLess(body.index("if (!remote_ui_ready(jlen)) return;"), body.index("s_frames_decoded++;"))
        self.assertLess(body.index("if (!remote_ui_ready(jlen)) return;"), body.index("convert_rgb888_to_565("))

    def test_footer_keeps_rows_font_and_overlap_checks(self):
        body = function(BROWSER, "static void build_ui(void)")
        self.assertIn("lv_obj_set_size(footer, LV_PCT(100), 48);", body)
        self.assertIn("lv_obj_t *config_btn = lv_button_create(footer);", body)
        self.assertIn('lv_label_set_text(config_label, "Configuration");', body)
        self.assertIn("on_boot_config, LV_EVENT_CLICKED", body)
        self.assertIn("&lv_font_unscii_16", body)
        self.assertIn("BOOT_STATUS_ROWS * (lv_font_unscii_16.line_height + 6) - 6", body)
        self.assertIn("lv_obj_get_y(heading) + lv_obj_get_height(heading) <= lv_obj_get_y(s_boot_log_label)", body)
        self.assertIn("lv_obj_get_y(s_boot_log_label) + lv_obj_get_height(s_boot_log_label) <= lv_obj_get_y(footer)", body)
        self.assertIn("lv_obj_get_x(hint) + lv_obj_get_width(hint) <= lv_obj_get_x(config_btn)", body)
        self.assertIn("#define BOOT_STATUS_ROWS 28", (MAIN / "boot_status.h").read_text())

    def test_boot_touch_stays_exclusive(self):
        body = function(REMOTE, "static void touch_poll(void)")
        self.assertLess(body.index("if (boot_status_active()) return;"), body.index("esp_lcd_touch_read_data(tp);"))


if __name__ == "__main__":
    unittest.main()
