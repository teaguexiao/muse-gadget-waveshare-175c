/*
 * Copyright 2026 teaguexiao
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#include "wifi_route.h"

#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

#include "cJSON.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_netif_net_stack.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "lwip/dhcp.h"
#include "lwip/dns.h"
#include "lwip/inet.h"
#include "lwip/netif.h"

#include "net_prefs.h"
#include "ping_once.h"

static const char *TAG = "link.wifi_route";

// All of these are touched only on lwIP's thread (or with its core lock).
static struct netif *s_netif;
static wifi_route_state_t s_state;
static bool s_applying;
static netif_ext_callback_t s_callback;
static atomic_bool s_ready;   // lwIP runs, and s_netif is there
static SemaphoreHandle_t s_saved_lock;   // NVS and s_state.next say the same while nobody has it

static uint32_t first_dns(void) {
    const ip_addr_t *a = dns_getserver(0);
    return a && IP_IS_V4(a) ? ip4_addr_get_u32(ip_2_ip4(a)) : 0;
}

static const char *text_of(uint32_t addr, char out[16]) {
    ip4_addr_t a = {.addr = addr};
    return ip4addr_ntoa_r(&a, out, 16);
}

// lwIP calls this inside netif_set_addr(), which every DHCP bind ends with:
// the first lease, a renewal and a rejoin alike, right after it put the
// lease's DNS servers in place. So the override is back before any packet or
// lookup can use the router's, even on a renewal that changes nothing else
// (IP_EVENT_STA_GOT_IP comes later, on another task). esp_netif's own
// callback was added first and so runs after this one, and reports the
// gateway in use.
static void on_netif(struct netif *netif, netif_nsc_reason_t reason,
                     const netif_ext_callback_args_t *args) {
    (void)args;
    if (netif != s_netif || s_applying || !(reason & LWIP_NSC_IPV4_ADDR_VALID)
        || !dhcp_supplied_address(netif)) {
        return;
    }
    uint32_t ip = ip4_addr_get_u32(netif_ip4_addr(netif));
    uint32_t mask = ip4_addr_get_u32(netif_ip4_netmask(netif));
    s_state.leases++;
    s_state.leased = true;
    s_state.set = s_state.next;
    s_state.dhcp.gateway = ip4_addr_get_u32(netif_ip4_gw(netif));
    s_state.dhcp.dns = first_dns();
    const wifi_route_t *set = &s_state.set;
    s_state.off_subnet = !wifi_route_fits(set, ip, mask);
    if (!wifi_route_is_set(set)) return;
    char gw[16], dns[16], dhcp_gw[16], dhcp_dns[16];
    text_of(set->gateway, gw);
    text_of(set->dns, dns);
    if (s_state.off_subnet) {
        ESP_LOGW(TAG, "gateway %s isn't on this network; using DHCP's gateway and DNS", gw);
        return;
    }
    if (set->dns) {
        ip_addr_t server = IPADDR4_INIT(set->dns);
        dns_setserver(0, &server);
        // No falling back to the router's others.
        for (u8_t i = 1; i < DNS_MAX_SERVERS; i++) dns_setserver(i, NULL);
    }
    if (set->gateway) {
        ip4_addr_t gateway = {.addr = set->gateway};
        s_applying = true;
        netif_set_gw(netif, &gateway);
        s_applying = false;
    }
    ESP_LOGI(TAG, "lease %u: gateway %s, DNS %s (DHCP's: %s, %s)", s_state.leases,
             set->gateway ? gw : "DHCP's", set->dns ? dns : "DHCP's",
             text_of(s_state.dhcp.gateway, dhcp_gw), text_of(s_state.dhcp.dns, dhcp_dns));
}

static esp_err_t init_on_lwip(void *arg) {
    s_netif = arg;
    if (!s_callback.callback_fn) netif_add_ext_callback(&s_callback, on_netif);
    return ESP_OK;
}

void wifi_route_init(void *netif) {
    static StaticSemaphore_t lock;
    if (!s_saved_lock) s_saved_lock = xSemaphoreCreateMutexStatic(&lock);
    ESP_ERROR_CHECK(esp_netif_tcpip_exec(init_on_lwip, esp_netif_get_netif_impl(netif)));
    atomic_store(&s_ready, true);
}

bool wifi_route_ready(void) {
    return atomic_load(&s_ready);
}

static _Atomic wifi_route_health_t s_health;   // changed on lwIP's thread, with what it's of

typedef struct {
    const char *ssid;   // NULL: whichever is current
    const wifi_route_t *route;
} override_t;

static esp_err_t join_on_lwip(void *arg) {
    const override_t *to = arg;
    if (strcmp(s_state.ssid, to->ssid) || s_state.set.gateway != to->route->gateway) {
        atomic_store(&s_health, WIFI_ROUTE_OK);   // the last one's says nothing of this one
    }
    s_state.next = *to->route;
    s_state.leased = false;
    snprintf(s_state.ssid, sizeof(s_state.ssid), "%s", to->ssid);
    dns_clear_cache();   // answers from the last network's (or the router's) DNS
    return ESP_OK;
}

static esp_err_t saved_on_lwip(void *arg) {
    const override_t *to = arg;
    if (!to->ssid || !strcmp(s_state.ssid, to->ssid)) s_state.next = *to->route;
    return ESP_OK;
}

net_prefs_read_t wifi_route_load(const char *ssid) {
    if (!wifi_route_ready()) return NET_PREFS_UNREAD;
    wifi_route_t route;
    xSemaphoreTake(s_saved_lock, portMAX_DELAY);
    net_prefs_read_t how = net_prefs_get_route(ssid, &route);
    override_t to = {.ssid = ssid, .route = &route};
    if (how == NET_PREFS_OK) esp_netif_tcpip_exec(join_on_lwip, &to);
    xSemaphoreGive(s_saved_lock);
    return how;
}

// Saves ssid's override, or with none clears every network's, and has the
// current network's next lease go by it.
static bool save(const char *ssid, const wifi_route_t *route) {
    static const wifi_route_t none;
    override_t to = {.ssid = ssid, .route = ssid ? route : &none};
    if (!wifi_route_ready()) return false;
    xSemaphoreTake(s_saved_lock, portMAX_DELAY);
    bool saved = ssid ? net_prefs_set_route(ssid, route) : net_prefs_clear_routes();
    if (saved) esp_netif_tcpip_exec(saved_on_lwip, &to);
    xSemaphoreGive(s_saved_lock);
    return saved;
}

static esp_err_t get_on_lwip(void *arg) {
    *(wifi_route_state_t *)arg = s_state;
    return ESP_OK;
}

void wifi_route_get_state(wifi_route_state_t *out) {
    memset(out, 0, sizeof(*out));
    if (wifi_route_ready()) esp_netif_tcpip_exec(get_on_lwip, out);
}

static esp_err_t renew_on_lwip(void *arg) {
    (void)arg;
    if (!s_netif || !dhcp_supplied_address(s_netif)) return ESP_ERR_INVALID_STATE;
    return dhcp_renew(s_netif) == ERR_OK ? ESP_OK : ESP_FAIL;
}

bool wifi_route_renew(void) {
    return wifi_route_ready() && esp_netif_tcpip_exec(renew_on_lwip, NULL) == ESP_OK;
}

wifi_route_health_t wifi_route_health(void) {
    return atomic_load(&s_health);
}

wifi_route_health_t wifi_route_probe(const wifi_route_state_t *st) {
    return !st->leased || !st->set.gateway ? WIFI_ROUTE_OK
           : st->off_subnet ? WIFI_ROUTE_OFF_SUBNET
           : ping_once(st->set.gateway, 1000) || ping_once(st->set.gateway, 1000) ? WIFI_ROUTE_OK
           : WIFI_ROUTE_SILENT;
}

typedef struct {
    const wifi_route_state_t *of;
    wifi_route_health_t health;
    bool news;
} found_t;

// Whether it's still the same lease and what's said of it, in one go: a lease
// binds on this thread too, so none comes in between.
static esp_err_t publish_on_lwip(void *arg) {
    found_t *f = arg;
    if (s_state.leases != f->of->leases || s_state.leased != f->of->leased || strcmp(s_state.ssid, f->of->ssid)
        || s_state.set.gateway != f->of->set.gateway) {
        return ESP_ERR_INVALID_STATE;
    }
    f->news = atomic_exchange(&s_health, f->health) != f->health;
    return ESP_OK;
}

bool wifi_route_check(wifi_route_health_t *health, uint32_t *gateway) {
    wifi_route_state_t st;
    wifi_route_get_state(&st);
    found_t found = {.of = &st, .health = wifi_route_probe(&st)};
    if (wifi_route_ready()) esp_netif_tcpip_exec(publish_on_lwip, &found);
    if (health) *health = found.health;
    if (gateway) *gateway = st.set.gateway;
    if (found.news) {
        char gw[16];
        text_of(st.set.gateway, gw);
        if (found.health == WIFI_ROUTE_SILENT) {
            ESP_LOGW(TAG, "this network's own gateway %s doesn't answer; still going through it, never the router's", gw);
        } else if (found.health == WIFI_ROUTE_OK && st.set.gateway) {
            ESP_LOGI(TAG, "this network's own gateway %s answers", gw);
        }
    }
    return found.news;
}

wifi_route_use_t wifi_route_use(const char *ssid) {
    wifi_route_state_t st;
    wifi_route_get_state(&st);
    if (!st.leased || strcmp(st.ssid, ssid)) return WIFI_ROUTE_USE_UNKNOWN;
    return st.next.gateway != st.set.gateway || st.next.dns != st.set.dns ? WIFI_ROUTE_USE_OLD
           : st.off_subnet ? WIFI_ROUTE_USE_OFF_SUBNET : WIFI_ROUTE_USE_SAVED;
}

static const char *not_ok(net_prefs_read_t how) {
    return how == NET_PREFS_DAMAGED ? "error damaged" : "error storage";
}

bool wifi_route_command(const char *ssid, const wifi_route_t *set, wifi_route_in_use_t in_use) {
    wifi_route_t now = {0};
    bool saved = false;
    net_prefs_read_t how = NET_PREFS_OK;
    if (set) {
        saved = save(ssid, set);
        how = net_prefs_get_route(ssid, &now);
        // One that's written and only not read back now is saved.
        saved = saved && (how == NET_PREFS_UNREAD
                          || (how == NET_PREFS_OK && now.gateway == set->gateway && now.dns == set->dns));
        printf("@wifi_route %s\n", !saved ? not_ok(how) : in_use && in_use(ssid) ? "saved pending" : "saved next_join");
    } else if ((how = net_prefs_get_route(ssid, &now)) != NET_PREFS_OK) {
        printf("@wifi_route %s\n", not_ok(how));
    } else {
        char gw[16], dns[16];
        cJSON *status = cJSON_CreateObject();
        bool built = status && cJSON_AddStringToObject(status, "ssid", ssid)
            && cJSON_AddStringToObject(status, "type", wifi_route_is_set(&now) ? "manual" : "off")
            && cJSON_AddStringToObject(status, "gateway", now.gateway ? text_of(now.gateway, gw) : "")
            && cJSON_AddStringToObject(status, "dns", now.dns ? text_of(now.dns, dns) : "");
        char *text = built ? cJSON_PrintUnformatted(status) : NULL;
        printf("@wifi_route %s\n", text ? text : "error memory");
        cJSON_free(text);
        cJSON_Delete(status);
    }
    fflush(stdout);
    return saved;
}

bool wifi_routes_command(bool clear, wifi_route_in_use_t in_use) {
    bool cleared = false;
    if (clear) {
        cleared = save(NULL, NULL);
        printf("@wifi_routes %s\n", !cleared ? "error storage" : in_use && in_use("") ? "cleared pending" : "cleared");
    } else {
        net_prefs_read_t how;
        char *text = net_prefs_list_routes(&how);
        printf("@wifi_routes %s\n", text ? text : not_ok(how));
        cJSON_free(text);
    }
    fflush(stdout);
    return cleared;
}
