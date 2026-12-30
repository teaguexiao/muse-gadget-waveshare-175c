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

// How this device gets to Muse, as its owner set it over serial: a network's
// own gateway and DNS server (wifi_route.h), and whether a talk press tries
// Wi-Fi or the phone first. In an NVS namespace of its own ("net_prefs"),
// tied to neither the pairing nor the saved networks: pairing again, Reset
// pairing, forgetting the network, a new password, a setup that fails and an
// update all leave it (muse_owner_keys.h). Only its own command changes it.
// All of it reads or writes NVS: from a task with an internal-RAM stack.

#include <stdbool.h>

#include "wifi_route.h"

#define NET_PREFS_ROUTES_MAX 8

typedef enum {
    NET_PREFS_OK,
    NET_PREFS_UNREAD,    // not read this time (NVS, memory): another try may
    NET_PREFS_DAMAGED,   // read, and it makes no sense, however much memory there is
} net_prefs_read_t;
// ssid's override, zeros for none, whether or not the network is saved now.
// Not OK: there's no telling, and *out is zeros. One damaged entry is damage
// to its own network only; the whole list damaged is every network's, since
// any of them may have had one.
net_prefs_read_t net_prefs_get_route(const char *ssid, wifi_route_t *out);
// Saves it; one with neither address clears it. False: not saved, and what's
// there is as it was. That's always so of a list that can't be read or is
// damaged whole, since every other network's may still be in it: only
// net_prefs_clear_routes() replaces that.
bool net_prefs_set_route(const char *ssid, const wifi_route_t *route);
// Every override, as JSON to free with cJSON_free():
// [{"ssid":...,"gateway":...,"dns":...}], an address left to DHCP left out;
// a damaged one has "damaged":true instead. NULL: not OK, see *how.
char *net_prefs_list_routes(net_prefs_read_t *how);
// Removes them all, unreadable ones too. False: not done.
bool net_prefs_clear_routes(void);

typedef enum { NET_TALK_DEFAULT, NET_TALK_WIFI_FIRST, NET_TALK_PHONE_FIRST } net_talk_t;
net_talk_t net_prefs_talk(void);   // NET_TALK_DEFAULT: the build's
bool net_prefs_set_talk(net_talk_t talk);
