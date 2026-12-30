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

"""A saved network's own gateway and DNS server (main/wifi_route.c).

Runs the real file against a small lwIP whose netif_set_addr() calls back as
lwIP's does, and the console's commands against it.
"""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))   # its helpers, also when run from esp32/ as tests.<module>
from host_child import run_child  # noqa: E402
from host_cjson import cjson_dir, cjson_source, require_cjson  # noqa: E402
from host_sanitizers import sanitizer_flags  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JSON = cjson_dir()

# lwIP and esp_netif, as far as wifi_route.c uses them.
FAKE = r"""
#pragma once
#include <arpa/inet.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef uint8_t u8_t;
typedef int err_t;
typedef int esp_err_t;
#define ERR_OK 0
#define ESP_OK 0
#define ESP_FAIL -1
#define ESP_ERR_INVALID_STATE 0x103
#define ESP_ERROR_CHECK(x) ((void)(x))
#define ESP_LOGI(tag, ...) ((void)(tag), (void)snprintf(g_log, sizeof(g_log), __VA_ARGS__))
#define ESP_LOGW ESP_LOGI
extern char g_log[256];
typedef struct { uint32_t addr; } ip4_addr_t;
typedef ip4_addr_t ip_addr_t;
#define IPADDR4_INIT(a) {.addr = (a)}
#define IP_IS_V4(a) ((void)(a), 1)
#define ip_2_ip4(a) (a)
#define ip4_addr_get_u32(a) ((a)->addr)
char *ip4addr_ntoa_r(const ip4_addr_t *a, char *out, int cap);
struct netif { ip4_addr_t ip, mask, gw; bool leased; };
#define netif_ip4_addr(n) (&(n)->ip)
#define netif_ip4_netmask(n) (&(n)->mask)
#define netif_ip4_gw(n) (&(n)->gw)
typedef uint16_t netif_nsc_reason_t;
typedef struct { int unused; } netif_ext_callback_args_t;
#define LWIP_NSC_IPV4_GATEWAY_CHANGED 0x20
#define LWIP_NSC_IPV4_ADDR_VALID 0x400
typedef void (*netif_ext_callback_fn)(struct netif *, netif_nsc_reason_t, const netif_ext_callback_args_t *);
typedef struct { netif_ext_callback_fn callback_fn; } netif_ext_callback_t;
void netif_add_ext_callback(netif_ext_callback_t *cb, netif_ext_callback_fn fn);
void netif_set_gw(struct netif *n, const ip4_addr_t *gw);
#define dhcp_supplied_address(n) ((n)->leased)
err_t dhcp_renew(struct netif *n);
#define DNS_MAX_SERVERS 3
const ip_addr_t *dns_getserver(u8_t i);
void dns_setserver(u8_t i, const ip_addr_t *a);
void dns_clear_cache(void);
typedef struct netif esp_netif_t;
#define esp_netif_get_netif_impl(n) (n)
esp_err_t esp_netif_tcpip_exec(esp_err_t (*fn)(void *), void *arg);
typedef struct { int unused; } StaticSemaphore_t;
typedef StaticSemaphore_t *SemaphoreHandle_t;
#define portMAX_DELAY 0xffffffffu
SemaphoreHandle_t xSemaphoreCreateMutexStatic(StaticSemaphore_t *m);
int xSemaphoreTake(SemaphoreHandle_t m, unsigned ticks);
int xSemaphoreGive(SemaphoreHandle_t m);
"""
HEADERS = ("freertos/FreeRTOS.h", "freertos/semphr.h", "esp_log.h", "esp_netif.h", "esp_netif_net_stack.h", "lwip/dhcp.h", "lwip/dns.h", "lwip/inet.h",
           "lwip/netif.h")

HARNESS = r"""
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cJSON.h"
#include "esp_netif.h"
#include "net_prefs.h"
#include "ping_once.h"
#include "wifi_known.h"
char g_log[256];
static struct netif sta, tunnel;
static ip_addr_t servers[3];
static netif_ext_callback_t *callback;
static int cache_clears, gw_calls;
/* What the router's DHCP server hands out. */
static const char *lease_ip = "198.51.100.91", *lease_gw = "198.51.100.1", *lease_dns[2] = {"198.51.100.1", "198.51.100.3"};
static uint32_t ip(const char *s) { struct in_addr a; assert(inet_pton(AF_INET, s, &a) == 1); return a.s_addr; }
char *ip4addr_ntoa_r(const ip4_addr_t *a, char *out, int cap) { return (char *)inet_ntop(AF_INET, a, out, cap); }
void netif_add_ext_callback(netif_ext_callback_t *cb, netif_ext_callback_fn fn) { assert(!callback); cb->callback_fn = fn; callback = cb; }
static void tell(struct netif *n, int why) { netif_ext_callback_args_t a = {0}; if (callback) callback->callback_fn(n, why, &a); }
void netif_set_gw(struct netif *n, const ip4_addr_t *gw) { gw_calls++; n->gw = *gw; tell(n, LWIP_NSC_IPV4_GATEWAY_CHANGED | LWIP_NSC_IPV4_ADDR_VALID); }
const ip_addr_t *dns_getserver(u8_t i) { return &servers[i]; }
void dns_setserver(u8_t i, const ip_addr_t *a) { servers[i].addr = a ? a->addr : 0; }
void dns_clear_cache(void) { cache_clears++; }
static bool lwip_up;
/* What happens on lwIP's thread right after the nth call from now: another task's join, say. */
static int after_calls;
static void (*then)(void);
esp_err_t esp_netif_tcpip_exec(esp_err_t (*fn)(void *), void *arg) {
    assert(lwip_up);
    esp_err_t err = fn(arg);
    if (after_calls && !--after_calls) { void (*f)(void) = then; then = NULL; f(); }
    return err;
}
/* dhcp_handle_ack() then dhcp_bind(): the same for a first lease, a renewal and a rejoin. */
static void ack(void) {
    for (int i = 0; i < 2; i++) if (lease_dns[i]) servers[i].addr = ip(lease_dns[i]);
    sta.leased = true;
    sta.ip.addr = ip(lease_ip); sta.mask.addr = ip("255.255.255.0"); sta.gw.addr = ip(lease_gw);
    tell(&sta, LWIP_NSC_IPV4_ADDR_VALID);
}
err_t dhcp_renew(struct netif *n) { assert(n == &sta); ack(); return ERR_OK; }
/* One saved network, "Office". */
static bool gateway_up = true;
static int pings;
static void (*on_ping)(void);
bool ping_once(uint32_t a, int ms) { (void)ms; pings++; if (on_ping) on_ping(); assert(a == ip("198.51.100.201")); return gateway_up; }
static wifi_route_t saved, cafe;
static bool write_fails;
static bool locked;   /* reading for a join and saving take turns: one between the other's two halves would be missed */
bool net_prefs_set_route(const char *s, const wifi_route_t *r) {
    assert(locked);
    if (!strcmp(s, "Cafe")) { cafe = *r; return true; }
    if (strcmp(s, "Office") || write_fails) return false;
    saved = *r;
    return true;
}
SemaphoreHandle_t xSemaphoreCreateMutexStatic(StaticSemaphore_t *m) { return m; }
int xSemaphoreTake(SemaphoreHandle_t m, unsigned ticks) { (void)ticks; assert(m && !locked); locked = true; return 1; }
int xSemaphoreGive(SemaphoreHandle_t m) { assert(m && locked); locked = false; return 1; }
net_prefs_read_t net_prefs_get_route(const char *s, wifi_route_t *out) {
    memset(out, 0, sizeof(*out));
    if (!strcmp(s, "bad")) return NET_PREFS_DAMAGED;
    if (!strcmp(s, "Cafe")) *out = cafe;
    if (!strcmp(s, "Home") || !strcmp(s, "Cafe")) return NET_PREFS_OK;
    if (strcmp(s, "Office")) return NET_PREFS_UNREAD;
    *out = saved;
    return NET_PREFS_OK;
}
static bool lwip_up;   /* esp_netif_init() ran: tcpip_exec aborts without it */
static int listed, cleared;
char *net_prefs_list_routes(net_prefs_read_t *how) {
    *how = NET_PREFS_OK;
    listed++;
    cJSON *none = cJSON_CreateArray();
    char *text = cJSON_PrintUnformatted(none);
    cJSON_Delete(none);
    return text;
}
bool net_prefs_clear_routes(void) { assert(locked); cleared++; saved = (wifi_route_t){0}; return true; }
static int checks;
static void net_check_start(void) { checks++; printf("@net.check started\n"); }
@COMMANDS@
/* As wifi_mgr_connect() does, with this saved for Office: loaded, then the lease (ack()). */
static void join(const wifi_route_t *r) { saved = *r; assert(wifi_route_load("Office") == NET_PREFS_OK); }
static void join_home(void) { assert(wifi_route_load("Home") == NET_PREFS_OK); ack(); }
static wifi_route_health_t check(void) { wifi_route_health_t h; (void)wifi_route_check(&h, NULL); return h; }
static bool uses(const char *gw, const char *dns, const char *dns2) {
    return sta.gw.addr == ip(gw) && servers[0].addr == ip(dns) && servers[1].addr == (dns2 ? ip(dns2) : 0);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    lwip_up = strcmp(argv[1], "safe") != 0;
    if (!strcmp(argv[1], "console") || !lwip_up) {
        if (lwip_up) wifi_route_init(&sta);
        char line[1024];
        while (fgets(line, sizeof(line), stdin)) { line[strcspn(line, "\n")] = 0; if (!network_command(line)) puts("not ours"); }
        return 0;
    }
    wifi_route_t ours = {.gateway = ip("198.51.100.201"), .dns = ip("198.51.100.201")}, none = {0};
    wifi_route_state_t st;
    assert(!wifi_route_ready() && !wifi_route_renew());
    wifi_route_init(&sta);
    assert(wifi_route_ready());
    /* No override: DHCP's, untouched. */
    join(&none);
    ack();
    assert(uses("198.51.100.1", "198.51.100.1", "198.51.100.3") && gw_calls == 0);
    /* A join with one: in place as the lease binds, the router's second server gone too. */
    join(&ours);
    assert(cache_clears == 2);
    ack();
    assert(uses("198.51.100.201", "198.51.100.201", NULL) && gw_calls == 1);
    assert(wifi_route_use("Office") == WIFI_ROUTE_USE_SAVED);
    /* Another network that happens to have the same, or whose own can't be read, isn't Office's lease. */
    assert(wifi_route_use("Home") == WIFI_ROUTE_USE_UNKNOWN && wifi_route_use("bad") == WIFI_ROUTE_USE_UNKNOWN);
    /* Saved while the lease lasts: that one stays as it is, a renewal or a reconnect gets it. */
    assert(wifi_route_command("Office", &none, NULL) && wifi_route_use("Office") == WIFI_ROUTE_USE_OLD);
    assert(uses("198.51.100.201", "198.51.100.201", NULL));
    assert(wifi_route_command("Office", &ours, NULL) && wifi_route_use("Office") == WIFI_ROUTE_USE_SAVED);
    /* Saved as the network is being joined: the lease that comes has it, never DHCP's first. */
    join(&none); assert(wifi_route_command("Office", &ours, NULL)); ack();
    assert(uses("198.51.100.201", "198.51.100.201", NULL) && wifi_route_use("Office") == WIFI_ROUTE_USE_SAVED);
    /* Another network's is nothing to this one; a clear of every network's is. */
    wifi_route_t another = {.gateway = ip("198.51.100.7")};
    assert(wifi_route_command("Cafe", &another, NULL) && wifi_route_renew() && uses("198.51.100.201", "198.51.100.201", NULL));
    assert(wifi_routes_command(true, NULL) && wifi_route_use("Office") == WIFI_ROUTE_USE_OLD);
    assert(wifi_route_renew() && uses("198.51.100.1", "198.51.100.1", "198.51.100.3"));
    /* One that can't be read, or isn't saved, changes nothing: the caller doesn't join. */
    join(&ours); ack();
    assert(wifi_route_load("bad") == NET_PREFS_DAMAGED && wifi_route_load("unread") == NET_PREFS_UNREAD);
    write_fails = true; assert(!wifi_route_command("Office", &none, NULL)); write_fails = false;
    assert(wifi_route_renew() && uses("198.51.100.201", "198.51.100.201", NULL) && wifi_route_use("Office") == WIFI_ROUTE_USE_SAVED);
    /* Made current, and no lease of it yet: the last one's is the old one's. */
    join(&none); assert(wifi_route_use("Office") == WIFI_ROUTE_USE_UNKNOWN);
    ack(); assert(wifi_route_use("Office") == WIFI_ROUTE_USE_SAVED);
    join(&ours); ack(); gw_calls = 1;
    /* Renewals put DHCP's back each time; every one is overridden again. */
    for (int i = 0; i < 3; i++) assert(wifi_route_renew() && uses("198.51.100.201", "198.51.100.201", NULL));
    wifi_route_get_state(&st);
    assert(st.leases == 12 && !strcmp(st.ssid, "Office") && st.leased && st.dhcp.gateway == ip("198.51.100.1") && st.dhcp.dns == ip("198.51.100.1") && !st.off_subnet);
    /* DHCP already naming our gateway but another DNS: the DNS still goes back. */
    lease_gw = "198.51.100.201";
    assert(wifi_route_renew() && uses("198.51.100.201", "198.51.100.201", NULL));
    lease_gw = "198.51.100.1";
    /* Another interface's events are its own. */
    tunnel.leased = true;
    tell(&tunnel, LWIP_NSC_IPV4_ADDR_VALID);
    assert(tunnel.gw.addr == 0);
    /* One of the two alone leaves the other to DHCP. */
    wifi_route_t gw_only = {.gateway = ours.gateway}, dns_only = {.dns = ours.dns};
    join(&gw_only); ack();
    assert(uses("198.51.100.201", "198.51.100.1", "198.51.100.3"));
    join(&dns_only); ack();
    assert(uses("198.51.100.1", "198.51.100.201", NULL));
    /* On another subnet under the same name, a gateway that isn't there: DHCP's values, DNS included. */
    join(&ours);
    lease_ip = "203.0.113.9"; lease_gw = "203.0.113.1"; lease_dns[0] = "203.0.113.1"; lease_dns[1] = NULL;
    ack();
    wifi_route_get_state(&st);
    assert(sta.gw.addr == ip("203.0.113.1") && servers[0].addr == ip("203.0.113.1") && st.off_subnet);
    assert(wifi_route_use("Office") == WIFI_ROUTE_USE_OFF_SUBNET);
    assert(!wifi_route_fits(&ours, ours.gateway, ip("255.255.255.0")));   /* itself */
    /* The next network without one gets DHCP's. */
    /* Its gateway down: said, and still the one in use, through every renewal, never the router's. */
    lease_ip = "198.51.100.91"; join(&ours); ack();
    assert(check() == WIFI_ROUTE_OK);
    gateway_up = false; g_log[0] = 0;
    /* A probe (>net.check) finds it down and leaves the news to the heartbeat's check. */
    wifi_route_get_state(&st);
    assert(wifi_route_probe(&st) == WIFI_ROUTE_SILENT && wifi_route_health() == WIFI_ROUTE_OK && !g_log[0]);
    /* Another network joined while it was asked: what it found is the last one's. */
    on_ping = ack;
    wifi_route_health_t health;
    uint32_t gateway;
    assert(!wifi_route_check(&health, &gateway) && wifi_route_health() == WIFI_ROUTE_OK);
    on_ping = NULL;
    /* Or at any other moment of the check: never said of Home. */
    for (int n = 1; n <= 3; n++) {
        join(&ours); ack();
        after_calls = n; then = join_home;
        (void)wifi_route_check(&health, &gateway);
        after_calls = 0;
        if (then) join_home();
        then = NULL;
        assert(wifi_route_health() == WIFI_ROUTE_OK);
    }
    join(&ours); ack(); g_log[0] = 0;
    assert(wifi_route_check(&health, &gateway) && health == WIFI_ROUTE_SILENT && gateway == ours.gateway);
    assert(wifi_route_health() == WIFI_ROUTE_SILENT && !wifi_route_check(&health, NULL));   /* news once */
    assert(strstr(g_log, "198.51.100.201 doesn't answer"));
    for (int i = 0; i < 3; i++) assert(wifi_route_renew() && uses("198.51.100.201", "198.51.100.201", NULL));
    gateway_up = true;
    assert(check() == WIFI_ROUTE_OK && strstr(g_log, "answers"));
    join(&none); ack();
    pings = 0;
    assert(check() == WIFI_ROUTE_OK && !pings);   /* none set: nothing to ask */
    wifi_route_get_state(&st);
    assert(sta.gw.addr == ip("203.0.113.1") && !st.off_subnet);
    puts("PASS");
    return 0;
}
"""


class WifiRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_cjson(JSON)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        folder = Path(cls.tmp.name)
        (folder / "lwip").mkdir()
        (folder / "freertos").mkdir()
        (folder / "fake.h").write_text("#include <stdio.h>\n" + FAKE)
        for name in HEADERS:
            (folder / name).write_text('#include "fake.h"\n')
        source = (ROOT / "main/sdk_token_console.c").read_text()
        commands = source[source.index("static bool route_addr("):source.index("static bool proxy_command(")]
        (folder / "harness.c").write_text(HARNESS.replace("@COMMANDS@", commands))
        cls.exe = str(folder / "harness")
        built = subprocess.run([
            *shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-Wall", "-Wextra", "-Werror", *sanitizer_flags(),
            "-DCJSON_NESTING_LIMIT=16", "-I", str(folder), "-I", str(JSON), "-I", str(ROOT / "main"),
            "-I", str(ROOT / "components/network_proxy/include"),
            str(folder / "harness.c"), str(ROOT / "main/wifi_route.c"), *cjson_source(JSON), "-lm", "-o", cls.exe,
        ], capture_output=True, text=True)
        if built.returncode:
            raise AssertionError(built.stdout + built.stderr)

    def console(self, *lines, mode="console"):
        ran = run_child([self.exe, mode], input="".join(line + "\n" for line in lines),
                        capture_output=True, text=True, timeout=10)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        return ran.stdout.splitlines()

    def test_every_lease_gets_the_override(self):
        ran = subprocess.run([self.exe, "leases"], capture_output=True, text=True)
        self.assertEqual((ran.returncode, ran.stdout.splitlines()[-1:]), (0, ["PASS"]), ran.stderr)

    def test_the_console_sets_reports_and_clears_it(self):
        def cmd(**body):
            return "wifi_route=" + json.dumps(body)
        out = self.console(cmd(ssid="Office"), cmd(ssid="Office", route={"gateway": "192.0.2.2", "dns": "192.0.2.3"}),
                           cmd(ssid="Office"), cmd(ssid="Office", route={"type": "off"}), cmd(ssid="Office"))
        report = [json.loads(line.removeprefix("@wifi_route ")) for line in (out[0], out[2], out[4])]
        off = {"ssid": "Office", "type": "off", "gateway": "", "dns": ""}
        self.assertEqual(report, [off, {"ssid": "Office", "type": "manual", "gateway": "192.0.2.2", "dns": "192.0.2.3"}, off])
        self.assertEqual((out[1], out[3]), ("@wifi_route saved next_join", "@wifi_route saved next_join"))

    def test_every_override_listed_and_cleared_at_once(self):
        out = self.console("wifi_route=" + json.dumps({"ssid": "Office", "route": {"dns": "192.0.2.3"}}), "wifi_routes",
                           "wifi_routes=clear", 'wifi_route={"ssid":"Office"}', "wifi_routes=x")
        self.assertEqual(out[:3], ["@wifi_route saved next_join", "@wifi_routes []", "@wifi_routes cleared"])
        self.assertEqual(json.loads(out[3].removeprefix("@wifi_route "))["type"], "off")
        self.assertEqual(out[4], "not ours")

    def test_without_wifi_every_command_says_so_and_touches_nothing(self):
        # SAFE mode: lwIP was never started (the fake aborts on a call to it), and no keeper takes the work.
        lines = ("net.check", "net.renew", 'wifi_route={"ssid":"Office"}', "wifi_routes", "wifi_routes=clear",
                 "wifi_route=" + json.dumps({"ssid": "Office", "route": {"dns": "192.0.2.3"}}), "wifi_route={")
        out = self.console(*lines, *lines, mode="safe")
        self.assertEqual(out, ["@%s error wifi_off" % line.split("=")[0] for line in lines] * 2)

    def test_the_console_refuses_what_is_not_an_address(self):
        bad = [{}, {"gateway": ""}, {"gateway": "router.example"}, {"gateway": 1}, {"dns": "0.0.0.0"}, {"dns": "127.0.0.1"},
               {"gateway": "224.0.0.1"}, {"gateway": "192.0.2.2", "dns": "x"}, {"type": "manual"}, []]
        out = self.console(*["wifi_route=" + json.dumps({"ssid": "Office", "route": r}) for r in bad], "wifi_route={",
                           "wifi_route=" + json.dumps({"route": {"dns": "192.0.2.2"}}))
        self.assertEqual(out, ["@wifi_route error invalid"] * (len(bad) + 2))
        out = self.console("wifi_route=" + json.dumps({"ssid": "x", "route": {"dns": "192.0.2.2"}}), 'wifi_route={"ssid":"x"}')
        self.assertEqual(out, ["@wifi_route error storage", "@wifi_route error storage"])
        self.assertEqual(self.console('wifi_route={"ssid":"bad"}'), ["@wifi_route error damaged"])

    def test_the_diagnostics(self):
        self.assertEqual(self.console("net.check", "net.renew", "net.other"),
                         ["@net.check started", "@net.renew error no_lease", "not ours"])


if __name__ == "__main__":
    unittest.main()
