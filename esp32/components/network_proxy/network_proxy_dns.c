/* Copyright 2026 teaguexiao
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
#include "network_proxy_tls.h"

#include "esp_netif.h"
#include "lwip/dns.h"

static esp_err_t clear_on_lwip(void *unused) {
    (void)unused;
    dns_clear_cache();
    return ESP_OK;
}

// lwIP has no way to drop one name. The others are only asked for again, and
// a lookup another task is waiting on fails at once rather than hang.
void network_proxy_dns_forget(void) {
    (void)esp_netif_tcpip_exec(clear_on_lwip, NULL);
}
