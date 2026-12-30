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

"""How a network's own gateway and DNS server outlive everything but their own
command (main/net_prefs.c).

Real net_prefs.c, config_store.c and wifi_known.c over one fake NVS with
namespaces: pairing again, a setup that fails and is rolled back, an unpair,
Reset pairing (a power cut in it too), forgetting the network, keeping another
one only, a new password and kind, and a restart all leave the override;
"off" alone clears it. The sweep of everything else an owner leaves is
test_owner_data.py's.
"""

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))   # its helpers, also when run from esp32/ as tests.<module>
from host_cjson import cjson_dir, cjson_source, require_cjson  # noqa: E402
from host_sanitizers import sanitizer_flags  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JSON = cjson_dir()

HARNESS = r"""
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "config_store.h"
#include "freertos/semphr.h"
#include "net_prefs.h"
#include "cJSON.h"
#include "nvs.h"
#include "wifi_known.h"
#undef assert
#define assert(c) do { if (!(c)) { fprintf(stderr, "line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static struct { char ns[16], key[16]; char *value; } e[80];
static char ns_of[8][16];
static const char *unreadable, *unwritable;
SemaphoreHandle_t xSemaphoreCreateMutex(void) {
    static int mutex;
    return &mutex;
}

BaseType_t xSemaphoreTake(SemaphoreHandle_t semaphore, TickType_t wait_ticks) {
    (void)semaphore;
    (void)wait_ticks;

    return pdTRUE;
}

BaseType_t xSemaphoreGive(SemaphoreHandle_t semaphore) {
    (void)semaphore;

    return pdTRUE;
}

static int find(const char *ns, const char *key) {
    for (int i = 0; i < 80; i++) if (e[i].value && !strcmp(e[i].ns, ns) && !strcmp(e[i].key, key)) return i;
    return -1;
}
esp_err_t nvs_open(const char *ns, nvs_open_mode_t mode, nvs_handle_t *out) {
    (void)mode;
    for (int i = 0; i < 8; i++) {
        if (!ns_of[i][0]) snprintf(ns_of[i], 16, "%s", ns);
        if (!strcmp(ns, ns_of[i])) { *out = i + 1; return ESP_OK; }
    }
    exit(1);
}
void nvs_close(nvs_handle_t h) { (void)h; }
esp_err_t nvs_commit(nvs_handle_t h) { (void)h; return ESP_OK; }
esp_err_t nvs_flash_init(void) { return ESP_OK; }
esp_err_t nvs_flash_init_partition(const char *p) { (void)p; return ESP_OK; }
esp_err_t nvs_get_str(nvs_handle_t h, const char *key, char *out, size_t *len) {
    if (unreadable && !strcmp(unreadable, key)) return ESP_FAIL;
    int i = find(ns_of[h - 1], key);
    if (i < 0) return ESP_ERR_NVS_NOT_FOUND;
    size_t n = strlen(e[i].value) + 1;
    if (out && *len < n) return ESP_ERR_NVS_INVALID_LENGTH;
    if (out) memcpy(out, e[i].value, n);
    *len = n;
    return ESP_OK;
}
esp_err_t nvs_set_str(nvs_handle_t h, const char *key, const char *value) {
    if (unwritable && !strcmp(unwritable, key)) return ESP_ERR_NVS_NOT_ENOUGH_SPACE;
    int i = find(ns_of[h - 1], key);
    for (int k = 0; i < 0 && k < 80; k++) if (!e[k].value) i = k;
    assert(i >= 0);
    char *copy = strdup(value);
    free(e[i].value);
    snprintf(e[i].ns, 16, "%s", ns_of[h - 1]); snprintf(e[i].key, 16, "%s", key);
    e[i].value = copy;
    return ESP_OK;
}
esp_err_t nvs_erase_key(nvs_handle_t h, const char *key) {
    int i = find(ns_of[h - 1], key);
    if (i < 0) return ESP_ERR_NVS_NOT_FOUND;
    free(e[i].value); e[i].value = NULL;
    return ESP_OK;
}
static uint32_t ip(const char *s) { struct in_addr a; assert(inet_pton(AF_INET, s, &a) == 1); return a.s_addr; }
static bool set_as(const char *ssid, const char *gw, const char *dns) {
    wifi_route_t r;
    return net_prefs_get_route(ssid, &r) == NET_PREFS_OK && r.gateway == (gw ? ip(gw) : 0) && r.dns == (dns ? ip(dns) : 0);
}
/* cJSON's memory, as app_run() gives it its own: none from the left'th on, -1 for plenty. */
static int left = -1;
static void *some_malloc(size_t n) { return left == 0 ? NULL : (left -= left > 0, malloc(n)); }
#define KEPT() assert(set_as("Office", "192.0.2.201", "192.0.2.202"))
/* As app_run() starts: whatever a power cut left of a reset. */
static void boot(void) { assert(config_resume_owner_reset()); }
static void paired(void) {
    assert(wifi_known_remember("Office", "office-pass", WIFI_KNOWN_AUTH_PSK, 0));
    assert(wifi_known_remember("Home", "home-pass", WIFI_KNOWN_AUTH_PSK, 0));
    assert(config_set_token_pair("access", "refresh", 0) && config_mark_setup_complete());
}
int main(void) {
    nvs_handle_t h;
    assert(nvs_open("homehub", NVS_READWRITE, &h) == ESP_OK && h == 1);
    config_store_init();
    boot();
    wifi_route_t r = {.gateway = ip("192.0.2.201"), .dns = ip("192.0.2.202")}, off = {0}, other = {.dns = ip("192.0.2.9")};
    assert(set_as("Office", NULL, NULL));
    /* Set before the network is even saved, or the gadget paired. */
    assert(net_prefs_set_route("Office", &r) && net_prefs_set_route("Home", &other));
    KEPT();
    paired(); boot(); KEPT();
    assert(net_prefs_set_talk(NET_TALK_PHONE_FIRST));

    /* Paired again over the last pairing: committed, and failed and rolled back. */
    assert(config_reprovision_begin() && config_set_str("access_token", "access-2") && config_reprovision_commit());
    KEPT();
    assert(config_reprovision_begin() && wifi_known_remember("Office", "typo-pass", WIFI_KNOWN_AUTH_PSK, 0)
           && config_reprovision_rollback());
    KEPT(); boot(); KEPT();

    /* A new password, another kind of network under the name, moved down the list. */
    assert(wifi_known_remember("Office", "new-password", WIFI_KNOWN_AUTH_SAE, 0)); KEPT();
    assert(wifi_known_remember("Office", "", WIFI_KNOWN_AUTH_OPEN, 1)); KEPT();
    assert(wifi_known_remember("Home", "home-pass", WIFI_KNOWN_AUTH_PSK, 0)); KEPT();

    /* Forgotten, added back; another network kept alone; all of them forgotten. */
    assert(wifi_known_forget("Office")); KEPT();
    assert(wifi_known_remember("Office", "office-pass", WIFI_KNOWN_AUTH_PSK, 0)); boot(); KEPT();
    assert(wifi_known_keep_only("Home")); KEPT();
    assert(wifi_known_forget_all()); KEPT();

    /* An unpair, Reset pairing, a failed first setup's clean-up; then paired again. */
    paired(); assert(config_unpair()); KEPT(); boot(); KEPT();
    paired(); assert(config_clear_setup()); KEPT();
    boot(); KEPT(); assert(find("homehub", "ssid") < 0 && find("homehub", "access_token") < 0);
    paired(); assert(config_clear_failed_setup()); KEPT(); boot();
    paired(); boot(); KEPT();
    assert(set_as("Home", NULL, "192.0.2.9") && net_prefs_talk() == NET_TALK_PHONE_FIRST);

    /* Only its own command clears it, and only that network's. */
    assert(net_prefs_set_route("Office", &off) && set_as("Office", NULL, NULL) && set_as("Home", NULL, "192.0.2.9"));
    assert(net_prefs_set_route("Home", &off));

    /* All of them listed, and cleared at once: nothing of any network's stays. */
    assert(net_prefs_set_route("Office", &r) && net_prefs_set_route("Home", &other));
    net_prefs_read_t how;
    char *list = net_prefs_list_routes(&how);
    assert(list && how == NET_PREFS_OK && !strcmp(list, "[{\"ssid\":\"Office\",\"gateway\":\"192.0.2.201\",\"dns\":\"192.0.2.202\"},"
                                 "{\"ssid\":\"Home\",\"dns\":\"192.0.2.9\"}]"));
    free(list);
    assert(net_prefs_clear_routes() && set_as("Office", NULL, NULL) && set_as("Home", NULL, NULL));
    assert(!strcmp(e[find("net_prefs", "routes")].value, "[]") && net_prefs_talk() == NET_TALK_PHONE_FIRST);
    unreadable = "routes"; assert(!net_prefs_list_routes(&how) && how == NET_PREFS_UNREAD); unreadable = NULL;

    /* Unreadable is said, never taken for none (wifi_mgr_connect() doesn't join by the router's then). */
    assert(net_prefs_set_route("Office", &r));
    unreadable = "routes"; assert(net_prefs_get_route("Office", &other) == NET_PREFS_UNREAD && !other.gateway);
    assert(!net_prefs_set_route("Office", &off) && !net_prefs_set_route("Home", &r));   /* nor written over */
    unreadable = NULL; KEPT();

    /* One damaged entry stops its own network alone, is listed as such, and is mended or cleared by itself. */
    static const char *const bad[] = {"\"g\":\"192.0.2\"", "\"g\":7,\"d\":\"192.0.2.9\"", "\"d\":\"\"", "\"x\":1"};
    char *text;
    for (int k = 0; k < 4; k++) {
        assert(asprintf(&text, "[{\"s\":\"Office\",%s},{\"s\":\"Home\",\"d\":\"192.0.2.9\"},{},7]", bad[k]) > 0);
        assert(nvs_open("net_prefs", NVS_READWRITE, &h) == ESP_OK && nvs_set_str(h, "routes", text) == ESP_OK);
        free(text);
        assert(net_prefs_get_route("Office", &other) == NET_PREFS_DAMAGED && !other.gateway && !other.dns);
        assert(set_as("Home", NULL, "192.0.2.9") && set_as("Cafe", NULL, NULL));
        list = net_prefs_list_routes(&how);
        assert(list && strstr(list, "{\"ssid\":\"Office\",\"damaged\":true}") && strstr(list, "192.0.2.9"));
        free(list);
        assert(net_prefs_set_route("Office", k % 2 ? &r : &off) && set_as("Office", k % 2 ? "192.0.2.201" : NULL, k % 2 ? "192.0.2.202" : NULL));
        assert(set_as("Home", NULL, "192.0.2.9"));
    }
    /* The list itself damaged: no network's is known, so none is taken for "none", until it's cleared. */
    static const char *const lists[] = {"[{\"s\":\"Off", "{}", "", "[{\"s\":\"Office\",\"g\":\"192.0.2.201\"}]x",
                                        "[{\"s\":\"Office\",\"g\":\"192.0.2.201\"}] []", "[],", "[nul]", "[{\"s\":\"Office\"},]"};
    for (int k = 0; k < 8; k++) {
        assert(nvs_set_str(h, "routes", lists[k]) == ESP_OK);
        assert(net_prefs_get_route("Office", &other) == NET_PREFS_DAMAGED && net_prefs_get_route("Cafe", &other) == NET_PREFS_DAMAGED);
        assert(!net_prefs_list_routes(&how) && how == NET_PREFS_DAMAGED && !net_prefs_set_route("Office", &off));
        /* Other networks' may still be in it: a new one is refused, not written over it. */
        assert(!net_prefs_set_route("Office", &r) && !strcmp(e[find("net_prefs", "routes")].value, lists[k]));
        assert(net_prefs_clear_routes() && set_as("Cafe", NULL, NULL) && net_prefs_set_route("Office", &r));
        KEPT();
    }

    /* Out of memory anywhere along the way: never taken for damage or for no gateway, and never written over. */
    cJSON_Hooks hooks = {some_malloc, free};
    cJSON_InitHooks(&hooks);
    assert(nvs_set_str(h, "routes", " [ {\"s\":\"Office\", \"g\":\"192.0.2.201\",\"d\":\"192.0.2.202\", \"n\":[-1.5e3,true,null,{}]},"
                                    "{\"s\":\"Caf\\u00e9 \\\"x\\\"\",\"d\":\"192.0.2.9\"}] ") == ESP_OK);
    int fails = 0;
    for (int k = 0, done = 0; !done; k++) {
        char *before = strdup(e[find("net_prefs", "routes")].value);
        wifi_route_t got;
        left = k;
        net_prefs_read_t read = net_prefs_get_route("Office", &got);
        assert(read == NET_PREFS_UNREAD || (read == NET_PREFS_OK && got.gateway == r.gateway && got.dns == r.dns));
        left = k;
        list = net_prefs_list_routes(&how);
        assert(list ? how == NET_PREFS_OK : how == NET_PREFS_UNREAD);
        free(list);
        left = k;
        done = net_prefs_set_route("Home", &other);
        left = -1;
        if (!done) assert(++fails && !strcmp(e[find("net_prefs", "routes")].value, before));
        free(before);
    }
    assert(fails > 20 && set_as("Office", "192.0.2.201", "192.0.2.202") && set_as("Caf\xc3\xa9 \"x\"", NULL, "192.0.2.9"));
    assert(net_prefs_clear_routes() && net_prefs_set_route("Office", &r));
    KEPT();

    /* No more than it holds, and those it has stay. */
    char name[16];
    for (int k = 1; k < NET_PREFS_ROUTES_MAX; k++) { snprintf(name, sizeof(name), "n%d", k); assert(net_prefs_set_route(name, &r)); }
    assert(!net_prefs_set_route("one more", &r)); KEPT();
    for (int k = 0; k < 80; k++) free(e[k].value);
    puts("PASS");
}
"""


class NetPrefsTest(unittest.TestCase):
    def test_only_its_own_command_clears_a_networks_gateway(self):
        require_cjson(JSON)
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / "harness.c", Path(tmp) / "harness"
            source.write_text(HARNESS)
            built = subprocess.run([
                *shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-Wall", "-Wextra",
                "-Werror=implicit-function-declaration", *sanitizer_flags(), "-DCJSON_NESTING_LIMIT=16",
                "-I", str(JSON), "-I", str(ROOT / "tests/link_fakes"), "-I", str(ROOT / "main"), str(source),
                *(str(ROOT / "main" / f) for f in ("net_prefs.c", "wifi_known.c", "config_store.c", "device_key.c")),
                str(ROOT / "components/network_proxy/network_proxy.c"), *cjson_source(JSON), "-lm", "-o", str(exe),
            ], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "PASS"), ran.stderr)

    def test_the_join_asks_for_it_before_anything_else(self):
        source = (ROOT / "main/wifi_mgr.c").read_text()
        join = source[source.index("bool wifi_mgr_connect("):]
        read = join.index("net_prefs_get_route(ssid, &route)")
        self.assertLess(read, join.index("xSemaphoreTake(s_scan_mutex"))   # refused, it holds nothing
        self.assertLess(read, join.index("esp_wifi_disconnect();"))
        self.assertLess(read, join.index("wifi_route_set_current(ssid, &route);"))


if __name__ == "__main__":
    unittest.main()
