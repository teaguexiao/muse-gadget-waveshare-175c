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

#pragma once

// A gateway and DNS server of the owner's choice for one saved Wi-Fi network,
// in place of the ones its DHCP server hands out (another router on the same
// LAN, say). The address, netmask and lease still come from DHCP. Saved by
// net_prefs.h; wifi_mgr_connect() makes the joined network's current. While
// its gateway is down the device stays with it and keeps trying.

#include <stdbool.h>
#include <stdint.h>

// IPv4 addresses in network byte order; 0 leaves DHCP's.
typedef struct {
    uint32_t gateway;
    uint32_t dns;
} wifi_route_t;

typedef struct {
    wifi_route_t dhcp;        // what the last lease (or its renewal) handed out
    wifi_route_t set;         // the override the last lease was given
    wifi_route_t next;        // the one saved for ssid, which its next lease or renewal gets
    unsigned leases;          // times DHCP bound or renewed since boot
    bool off_subnet;          // the override's gateway isn't on this subnet, so DHCP's values stay
    char ssid[33];            // the network last joined
    bool leased;              // DHCP has bound since: set is that network's
} wifi_route_state_t;

static inline bool wifi_route_is_set(const wifi_route_t *r) {
    return r->gateway != 0 || r->dns != 0;
}

// Whether the override fits a lease: a gateway has to be another host on its
// subnet. One that isn't (another network under the same name) would cut the
// device off, so nothing of the override is used then, its DNS included.
static inline bool wifi_route_fits(const wifi_route_t *r, uint32_t ip, uint32_t mask) {
    return !r->gateway || (ip && r->gateway != ip && ((r->gateway ^ ip) & mask) == 0);
}

// How a saved override read (net_prefs.h).
typedef enum {
    NET_PREFS_OK,
    NET_PREFS_UNREAD,    // not read this time (NVS, memory): another try may
    NET_PREFS_DAMAGED,   // read, and it makes no sense, however much memory there is
} net_prefs_read_t;

// Watches the station interface (an esp_netif_t) for leases. Once, after it's
// created.
void wifi_route_init(void *netif);
// That has been done. Not in SAFE mode or a BLE-only build, where there's no
// Wi-Fi and lwIP never starts: the calls below do nothing then.
bool wifi_route_ready(void);

// Reads ssid's saved override for its leases from now on: the caller joins it
// next, and only if this is NET_PREFS_OK, or it would go by another's or by
// DHCP's gateway. One saved from then on is what its next lease gets, since
// reading here and saving below are done one at a time.
net_prefs_read_t wifi_route_load(const char *ssid);

void wifi_route_get_state(wifi_route_state_t *out);

// Asks the DHCP server to renew the lease now, as at half its time. False
// with no lease.
bool wifi_route_renew(void);

// How the current network's own gateway is doing. A check pings it (up to 2 s:
// not from the UI or a watched task), logs a change and is what health says
// from then on. True if that's news: of the network in use still, by the same
// lease and override (else it's of nothing any more, and forgotten), and not
// what it was. *health and *gateway (either NULL) are what was found, and of
// which gateway. Only the heartbeat checks; a probe asks the same and leaves
// all that alone.
typedef enum {
    WIFI_ROUTE_OK,           // it answers, or there's none set (or no lease yet)
    WIFI_ROUTE_SILENT,       // in use, and it doesn't answer
    WIFI_ROUTE_OFF_SUBNET,   // not on this network: DHCP's are in use
} wifi_route_health_t;
wifi_route_health_t wifi_route_probe(const wifi_route_state_t *st);
bool wifi_route_check(wifi_route_health_t *health, uint32_t *gateway);
wifi_route_health_t wifi_route_health(void);   // the last check's

// The serial command's work (sdk_token_console.c): saves set for ssid, or
// with NULL reports the saved one, and prints the "@wifi_route" answer. True
// if it saved. in_use, asked once it's saved, says whether ssid is the network
// joined or being joined, so the answer is "saved pending", with "applied" to
// come (wifi_route_use()); else, or with none, "saved next_join". Reads and writes NVS: only from a task with an
// internal-RAM stack.
typedef bool (*wifi_route_in_use_t)(const char *ssid);   // "": any network
bool wifi_route_command(const char *ssid, const wifi_route_t *set, wifi_route_in_use_t in_use);
// The same for every network's at once: prints them as "@wifi_routes [...]",
// or with clear removes them all. True if it cleared.
bool wifi_routes_command(bool clear, wifi_route_in_use_t in_use);
// Whether ssid, joined now, goes by the override saved for it.
typedef enum {
    WIFI_ROUTE_USE_UNKNOWN,      // no lease of ssid's yet
    WIFI_ROUTE_USE_OLD,          // its lease has another: it takes a new one
    WIFI_ROUTE_USE_SAVED,        // its lease has it
    WIFI_ROUTE_USE_OFF_SUBNET,   // the same, but its gateway isn't there: DHCP's are in use
} wifi_route_use_t;
wifi_route_use_t wifi_route_use(const char *ssid);
