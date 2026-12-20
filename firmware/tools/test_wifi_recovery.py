"""Source-contract regressions; real Wi-Fi behavior is verified on hardware."""
import pathlib
import unittest

SOURCE = (pathlib.Path(__file__).resolve().parents[1] / 'main/main.c').read_text()


def function(name):
    start = SOURCE.index('static esp_err_t ' + name + '(')
    opening = SOURCE.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (SOURCE[end] == '{') - (SOURCE[end] == '}')
        end += 1
    return SOURCE[opening:end]


class WifiRecoveryContract(unittest.TestCase):
    def test_scan_only_after_station_start(self):
        body = function('bringup_sta')
        self.assertLess(body.index('esp_wifi_start()'), body.index('sta_scan_dump(ssid)'))

    def test_clear_events_before_station_start(self):
        body = function('bringup_sta')
        self.assertLess(body.index('xEventGroupClearBits'), body.index('esp_wifi_start()'))

    def test_retries_do_not_exclude_wpa2_ap(self):
        body = function('bringup_sta')
        self.assertNotIn('s_auth_cycle[', body)
        self.assertIn('WIFI_AUTH_WPA2_PSK', body)

    def test_recovery_drains_events_before_local_stop_and_restart(self):
        body = function('c6_hosted_reinit')
        self.assertLess(body.index('esp_wifi_deinit()'), body.index('esp_hosted_deinit()'))
        self.assertLess(body.index('esp_hosted_deinit()'), body.index('wifi_events_drained()'))
        self.assertLess(body.index('wifi_events_drained()'), body.index('esp_netif_action_stop(s_sta_netif'))
        self.assertLess(body.index('esp_netif_action_stop(s_sta_netif'), body.index('esp_hosted_init()'))
        self.assertNotIn('esp_netif_destroy', body)
        self.assertNotIn('esp_netif_is_netif_up', body)

    def test_selects_visible_ap_and_checks_config_readback(self):
        body = function('bringup_sta')
        self.assertIn('sta.sta.bssid_set = true', body)
        self.assertIn('esp_wifi_get_config(WIFI_IF_STA, &effective)', body)
        self.assertLess(body.index('esp_wifi_get_config('), body.index('esp_wifi_connect()'))

    def test_credentials_not_persisted_by_c6_driver(self):
        body = function('bringup_sta')
        self.assertLess(body.index('esp_wifi_set_storage(WIFI_STORAGE_RAM)'), body.index('esp_wifi_set_config('))


if __name__ == '__main__':
    unittest.main()
