# Copyright 2026 teaguexiao
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The Wi-Fi switch answers a tap at once.

Runs muse_glue.c's real op_wifi_status() and op_wifi_apply(): turned off, the
status says so though the connection stays up until a request to Muse lets go
of it (the settings page sets the switch from the status, so it sprang back
on), and turned on again it's what it was. And the keeper, which does the
work, starts before the boot's connect to Muse, not up to a minute later.
"""

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))   # its helpers, also when run from esp32/ as tests.<module>
from test_link_ota import function_source  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#undef strlcpy
#define strlcpy(d, s, n) ((void)snprintf((d), (n), "%s", (s)))
#define MUSE_SSID_MAX 32
#define portENTER_CRITICAL(l) ((void)(l))
#define portEXIT_CRITICAL(l) ((void)(l))
#define ESP_OK 0
#define IPSTR "%d"
#define IP2STR(a) (a)->addr
#define KEEP_WIFI 1
typedef enum { MUSE_WIFI_OFF, MUSE_WIFI_NO_NETWORK, MUSE_WIFI_CONNECTING, MUSE_WIFI_CONNECTED, MUSE_WIFI_FAILED,
               MUSE_WIFI_NOT_NEARBY } st_t;
typedef struct { st_t state; char ssid[33], ip[16], detail[40]; int rssi; } muse_wifi_status_t;
typedef struct { int addr; } addr_t;
typedef struct { addr_t ip; } esp_netif_ip_info_t;
typedef int esp_netif_t;
typedef struct { int rssi; unsigned char ssid[33]; } wifi_ap_record_t;
static int s_lock, kicks, wants_on = -1;
static bool wifi_on = true, connected = true, joining, s_away, s_joining;
static char s_fail[40];
static void first_ssid_locked(char *out, size_t cap) { snprintf(out, cap, "Office"); }
static bool wifi_mgr_is_connected(void) { return connected; }
static bool wifi_mgr_joining(char *s, size_t n) { if (joining) snprintf(s, n, "Office"); return joining; }
static esp_netif_t *wifi_mgr_get_netif(void) { static int n; return &n; }
static int esp_netif_get_ip_info(esp_netif_t *n, esp_netif_ip_info_t *ip) { (void)n; ip->ip.addr = 7; return ESP_OK; }
static int esp_wifi_sta_get_ap_info(wifi_ap_record_t *ap) { ap->rssi = -60; strcpy((char *)ap->ssid, "Office"); return ESP_OK; }
static bool muse_settings_wifi_on(void) { return wifi_on; }
static void app_wifi_want(bool on) { wants_on = on; }
static void keeper_kick(uint32_t bits) { kicks += bits == KEEP_WIFI; }
@CODE@
static st_t now(void) { muse_wifi_status_t s; op_wifi_status(&s); return s.state; }
int main(void) {
    assert(now() == MUSE_WIFI_CONNECTED);
    wifi_on = false; op_wifi_apply();
    assert(kicks == 1 && wants_on == 0);
    for (int i = 0; i < 20; i++) assert(now() == MUSE_WIFI_OFF);   /* still connected: every refresh keeps it off */
    joining = true; assert(now() == MUSE_WIFI_OFF); joining = false;
    connected = false; assert(now() == MUSE_WIFI_OFF);
    wifi_on = true; op_wifi_apply();
    assert(kicks == 2 && wants_on == 1 && now() == MUSE_WIFI_CONNECTING);
    connected = true; assert(now() == MUSE_WIFI_CONNECTED);
    puts("PASS");
}
"""


class WifiSwitch(unittest.TestCase):
    def test_a_tap_shows_at_once(self):
        glue = (ROOT / "main/muse_glue.c").read_text()
        code = "\n".join(function_source(glue, f) for f in ("static void op_wifi_status(", "static void op_wifi_apply("))
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / "h.c", Path(tmp) / "h"
            source.write_text(HARNESS.replace("@CODE@", code))
            built = subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                                    "-Wno-unused-variable", str(source), "-o", str(exe)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "PASS"), ran.stderr)

    def test_the_keeper_does_not_wait_for_the_boot_connect(self):
        app = (ROOT / "main/app.c").read_text()
        self.assertLess(app.index("muse_glue_link_ready();"), app.index('"boot VM connect"'))


if __name__ == "__main__":
    unittest.main()
