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

#include "net_check.h"

#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "cJSON.h"
#include "esp_crt_bundle.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "esp_tls.h"
#include "lwip/netdb.h"
#include "lwip/sockets.h"

#include "helper_task.h"
#include "network_proxy_tls.h"
#include "wifi_mgr.h"
#include "wifi_route.h"

#define CHECK_STACK      8192
#define TLS_TIMEOUT_MS   10000

static const char *const HOSTS[] = {"hatch.metaaivm.com", "api.muse.ai"};

static atomic_bool s_running;

static void add_addr(cJSON *to, const char *key, uint32_t addr) {
    char text[16];
    esp_ip4_addr_t a = {.addr = addr};
    cJSON_AddStringToObject(to, key, esp_ip4addr_ntoa(&a, text, sizeof(text)));
}

static void check_host(cJSON *hosts, const char *name) {
    cJSON *host = cJSON_CreateObject();
    if (!host) return;
    cJSON_AddStringToObject(host, "host", name);
    cJSON *addrs = cJSON_AddArrayToObject(host, "addresses");
    struct addrinfo hints = {.ai_family = AF_INET, .ai_socktype = SOCK_STREAM};
    struct addrinfo *found = NULL;
    int err = getaddrinfo(name, "443", &hints, &found);
    for (struct addrinfo *a = err ? NULL : found; a; a = a->ai_next) {
        char text[16];
        inet_ntop(AF_INET, &((struct sockaddr_in *)a->ai_addr)->sin_addr, text, sizeof(text));
        cJSON_AddItemToArray(addrs, cJSON_CreateString(text));
    }
    if (found) freeaddrinfo(found);
    // As the firmware's own connections: verified, through the network's proxy if it has one.
    int64_t began = esp_timer_get_time();
    esp_tls_t *tls = esp_tls_init();
    esp_tls_cfg_t cfg = {.crt_bundle_attach = esp_crt_bundle_attach, .timeout_ms = TLS_TIMEOUT_MS};
    bool ok = tls && network_proxy_tls_connect(name, (int)strlen(name), 443, &cfg, tls) == 1;
    cJSON_AddStringToObject(host, "tls", ok ? "ok" : "failed");
    if (tls && !ok) {
        esp_tls_error_handle_t why = NULL;
        int code = 0, flags = 0;
        if (esp_tls_get_error_handle(tls, &why) == ESP_OK) {
            cJSON_AddStringToObject(host, "error", esp_err_to_name(esp_tls_get_and_clear_last_error(why, &code, &flags)));
        }
    }
    if (tls) esp_tls_conn_destroy(tls);
    cJSON_AddNumberToObject(host, "ms", (double)((esp_timer_get_time() - began) / 1000));
    cJSON_AddItemToArray(hosts, host);
}

static void check_task(void *arg) {
    (void)arg;
    cJSON *out = cJSON_CreateObject();
    esp_netif_t *netif = wifi_mgr_get_netif();
    esp_netif_ip_info_t ip = {0};
    esp_netif_dns_info_t dns = {0};
    char ssid[33] = "";
    bool connected = wifi_mgr_is_connected() && netif && esp_netif_get_ip_info(netif, &ip) == ESP_OK;
    if (netif) esp_netif_get_dns_info(netif, ESP_NETIF_DNS_MAIN, &dns);
    (void)wifi_mgr_connected_ssid(ssid, sizeof(ssid));
    wifi_route_state_t route;
    wifi_route_get_state(&route);
    wifi_route_health_t health = wifi_route_probe(&route);
    cJSON_AddBoolToObject(out, "connected", connected);
    cJSON_AddStringToObject(out, "ssid", ssid);
    add_addr(out, "ip", ip.ip.addr);
    add_addr(out, "gateway", ip.gw.addr);
    add_addr(out, "dns", dns.ip.type == ESP_IPADDR_TYPE_V4 ? dns.ip.u_addr.ip4.addr : 0);
    add_addr(out, "dhcp_gateway", route.dhcp.gateway);
    add_addr(out, "dhcp_dns", route.dhcp.dns);
    cJSON_AddNumberToObject(out, "leases", route.leases);
    if (route.off_subnet) cJSON_AddTrueToObject(out, "route_off_subnet");
    if (health == WIFI_ROUTE_SILENT) cJSON_AddTrueToObject(out, "route_gateway_silent");
    cJSON *hosts = cJSON_AddArrayToObject(out, "hosts");
    for (size_t i = 0; connected && hosts && i < sizeof(HOSTS) / sizeof(HOSTS[0]); i++) check_host(hosts, HOSTS[i]);
    char *text = cJSON_PrintUnformatted(out);
    printf("@net.check %s\n", text ? text : "error memory");
    fflush(stdout);
    cJSON_free(text);
    cJSON_Delete(out);
    atomic_store(&s_running, false);
    helper_task_delete(NULL);
}

void net_check_start(void) {
    bool idle = false;
    const char *why = "busy";
    if (atomic_compare_exchange_strong(&s_running, &idle, true)) {
        if (helper_task_create(check_task, "net_check", CHECK_STACK, NULL, 2, NULL) == pdPASS) return;
        atomic_store(&s_running, false);
        why = "memory";
    }
    printf("@net.check error %s\n", why);
    fflush(stdout);
}
