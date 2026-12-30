/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * Modified for muse-gadget-waveshare-175c by teaguexiao; see .github/CHANGES.md.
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

#include <stdbool.h>

#include "led_status.h"
#include "wifi_route.h"

// Runs the UI (components/muse) on top of Home Link: Link owns Wi-Fi, BLE,
// setup credentials and the Muse account; the UI is the avatar, voice and
// settings. Only built with CONFIG_MUSE_ENABLED.

// Before app_run(): registers Muse's BLE service and Link operations.
void muse_glue_start(void);
// The board's only key is its talk key (no touch screen, menu keys or second key): it takes a re-setup only in setup
// mode (app_resetup_open).
bool muse_glue_talk_key_only(void);
// From app_run(): NVS and identity are up, so Muse can start its UI.
void muse_glue_storage_ready(void);
// From app_run(): boot Wi-Fi/VM connect is done; Muse may drive the radios.
void muse_glue_link_ready(void);
// A setup from the phone failed: says why on the display for a while (status and reason are those the phone gets,
// protocols/README.md), waking it.
void muse_glue_setup_failed(const char *status, const char *reason);
// The LED backend for Muse builds: Link's status, shown on the display.
void muse_glue_led_state(led_state_t state);
// Muse isn't reached and the network's own gateway is why (wifi_route_check()): says so on the display.
void muse_glue_gateway_down(wifi_route_health_t health, uint32_t gateway);

// Saves a gateway and DNS override for a network, or with NULL reports
// it, on the keeper task, which prints the answer (wifi_route_command()) and
// rejoins the network if it's the one in use. False while one is pending.
bool muse_glue_wifi_route(const char *ssid, const wifi_route_t *set);
// Reports every network's override, or clears them all, the same way (wifi_routes_command()).
bool muse_glue_wifi_routes(bool clear);
