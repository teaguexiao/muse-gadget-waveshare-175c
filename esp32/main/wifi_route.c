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
    ESP_ERROR_CHECK(esp_netif_tcpip_exec(init_on_lwip, esp_netif_get_netif_impl(netif)));
    atomic_store(&s_ready, true);
}

bool wifi_route_ready(void) {
    return atomic_load(&s_ready);
}

static esp_err_t set_on_lwip(void *arg) {
    s_state.set = *(const wifi_route_t *)arg;
    dns_clear_cache();   // answers from the last network's (or the router's) DNS
    return ESP_OK;
}

void wifi_route_set_current(const wifi_route_t *route) {
    if (!wifi_route_ready()) return;
    wifi_route_t copy = *route;
    esp_netif_tcpip_exec(set_on_lwip, &copy);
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

static _Atomic wifi_route_health_t s_health;

wifi_route_health_t wifi_route_health(void) {
    return atomic_load(&s_health);
}

wifi_route_health_t wifi_route_probe(const wifi_route_state_t *st) {
    return !st->leases || !st->set.gateway ? WIFI_ROUTE_OK
           : st->off_subnet ? WIFI_ROUTE_OFF_SUBNET
           : ping_once(st->set.gateway, 1000) || ping_once(st->set.gateway, 1000) ? WIFI_ROUTE_OK
           : WIFI_ROUTE_SILENT;
}

wifi_route_health_t wifi_route_check(void) {
    wifi_route_state_t st, after;
    wifi_route_get_state(&st);
    wifi_route_health_t now = wifi_route_probe(&st);
    wifi_route_get_state(&after);
    if (after.leases != st.leases || after.set.gateway != st.set.gateway) return atomic_load(&s_health);   // not this one's
    if (atomic_exchange(&s_health, now) != now) {
        char gw[16];
        text_of(st.set.gateway, gw);
        if (now == WIFI_ROUTE_SILENT) {
            ESP_LOGW(TAG, "this network's own gateway %s doesn't answer; still going through it, never the router's", gw);
        } else if (now == WIFI_ROUTE_OK && st.set.gateway) {
            ESP_LOGI(TAG, "this network's own gateway %s answers", gw);
        }
    }
    return now;
}

bool wifi_route_applied(const char *ssid) {
    wifi_route_t saved;
    wifi_route_state_t st;
    wifi_route_get_state(&st);
    return net_prefs_get_route(ssid, &saved) == NET_PREFS_OK && saved.gateway == st.set.gateway && saved.dns == st.set.dns;
}

static const char *not_ok(net_prefs_read_t how) {
    return how == NET_PREFS_DAMAGED ? "error damaged" : "error storage";
}

bool wifi_route_command(const char *ssid, const wifi_route_t *set, bool in_use) {
    wifi_route_t now = {0};
    bool saved = false;
    net_prefs_read_t how = NET_PREFS_OK;
    if (set) {
        saved = net_prefs_set_route(ssid, set) && net_prefs_get_route(ssid, &now) == NET_PREFS_OK
                && now.gateway == set->gateway && now.dns == set->dns;
        printf("@wifi_route %s\n", !saved ? "error storage" : in_use ? "saved pending" : "saved next_join");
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

bool wifi_routes_command(bool clear, bool in_use) {
    bool cleared = false;
    if (clear) {
        cleared = net_prefs_clear_routes();
        printf("@wifi_routes %s\n", !cleared ? "error storage" : in_use ? "cleared pending" : "cleared");
    } else {
        net_prefs_read_t how;
        char *text = net_prefs_list_routes(&how);
        printf("@wifi_routes %s\n", text ? text : not_ok(how));
        cJSON_free(text);
    }
    fflush(stdout);
    return cleared;
}
