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

#include "net_prefs.h"

#include <arpa/inet.h>
#include <sys/socket.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_log.h"
#include "nvs.h"

static const char *TAG = "link.net_prefs";

#define NS           "net_prefs"
#define ROUTES_KEY   "routes"      // [{"s":ssid,"g":gateway,"d":dns}]
#define TALK_KEY     "talk_first"

// The text of a key, to free. NULL with *err: ESP_ERR_NVS_NOT_FOUND for none.
static char *read_text(const char *key, esp_err_t *err) {
    nvs_handle_t h;
    *err = nvs_open(NS, NVS_READONLY, &h);
    if (*err != ESP_OK) return NULL;
    size_t len = 0;
    char *text = NULL;
    *err = nvs_get_str(h, key, NULL, &len);
    if (*err == ESP_OK) {
        text = malloc(len);
        *err = text ? nvs_get_str(h, key, text, &len) : ESP_FAIL;
        if (*err != ESP_OK) {
            free(text);
            text = NULL;
        }
    }
    nvs_close(h);
    return text;
}

static bool write_text(const char *key, const char *text) {
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) != ESP_OK) return false;
    bool ok = nvs_set_str(h, key, text) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

#define PLAIN_DEPTH 8   // the list is 2 deep; deeper is damage, and stack

// Past one JSON value and the space around it, NULL if it isn't one.
static const char *skip_space(const char *p) {
    return p + strspn(p, " \t\r\n");
}

static const char *past_string(const char *p) {
    if (*p++ != '"') return NULL;
    for (; *p != '"'; p++) {
        if (!*p || (*p == '\\' && !*++p)) return NULL;
    }
    return p + 1;
}

static const char *past_scalar(const char *p) {
    static const char *const words[] = {"true", "false", "null"};
    for (int i = 0; i < 3; i++) {
        if (!strncmp(p, words[i], strlen(words[i]))) return p + strlen(words[i]);
    }
    char *end;
    (void)strtod(p, &end);
    return (*p == '-' || (*p >= '0' && *p <= '9')) && end != p ? end : NULL;
}

static const char *past_value(const char *p, int depth) {
    p = skip_space(p);
    if (*p != '[' && *p != '{') {
        p = *p == '"' ? past_string(p) : past_scalar(p);
        return p ? skip_space(p) : NULL;
    }
    char close = *p == '[' ? ']' : '}';
    if (depth >= PLAIN_DEPTH) return NULL;
    p = skip_space(p + 1);
    if (*p == close) return skip_space(p + 1);
    for (;;) {
        if (close == '}') {
            p = past_string(skip_space(p));
            if (!p || *(p = skip_space(p)) != ':') return NULL;
            p++;
        }
        p = past_value(p, depth + 1);
        if (!p || (*p != ',' && *p != close)) return NULL;
        if (*p++ == close) return skip_space(p);
    }
}

// Whether text is one JSON array and nothing else. cJSON can't say: it takes
// an array with anything after it, and fails alike for damage and for no memory.
static bool is_array_text(const char *text) {
    const char *end = *skip_space(text) == '[' ? past_value(text, 0) : NULL;
    return end && !*end;
}

// The saved overrides, an empty array for none. NULL: *how says why.
static cJSON *routes(net_prefs_read_t *how) {
    esp_err_t err;
    char *text = read_text(ROUTES_KEY, &err);
    cJSON *root = NULL;
    *how = NET_PREFS_UNREAD;
    if (!text) {
        root = err == ESP_ERR_NVS_NOT_FOUND ? cJSON_CreateArray() : NULL;
    } else if (is_array_text(text)) {
        root = cJSON_Parse(text);   // NULL: no memory
    } else {
        *how = NET_PREFS_DAMAGED;
    }
    free(text);
    if (root) *how = NET_PREFS_OK;
    return root;
}

static const char *item_ssid(const cJSON *item) {
    cJSON *s = cJSON_GetObjectItemCaseSensitive(item, "s");
    return cJSON_IsString(s) ? s->valuestring : "";
}

static uint32_t item_addr(const cJSON *item, const char *key) {
    cJSON *text = cJSON_GetObjectItemCaseSensitive(item, key);
    struct in_addr a;
    return cJSON_IsString(text) && inet_pton(AF_INET, text->valuestring, &a) == 1 ? a.s_addr : 0;
}

// An address that's there and isn't one, or neither: not as it was saved.
static bool item_damaged(const cJSON *item) {
    cJSON *g = cJSON_GetObjectItemCaseSensitive(item, "g"), *d = cJSON_GetObjectItemCaseSensitive(item, "d");
    return (g && !item_addr(item, "g")) || (d && !item_addr(item, "d")) || (!g && !d);
}

static bool add_addr(cJSON *item, const char *key, uint32_t addr) {
    char text[INET_ADDRSTRLEN];
    struct in_addr a = {.s_addr = addr};
    return !addr || (inet_ntop(AF_INET, &a, text, sizeof(text)) && cJSON_AddStringToObject(item, key, text));
}

net_prefs_read_t net_prefs_get_route(const char *ssid, wifi_route_t *out) {
    memset(out, 0, sizeof(*out));
    net_prefs_read_t how;
    cJSON *root = routes(&how);
    if (!root) return how;
    cJSON *item;
    cJSON_ArrayForEach(item, root) {
        if (!ssid || strcmp(item_ssid(item), ssid)) continue;
        if (item_damaged(item)) {
            how = NET_PREFS_DAMAGED;
            break;
        }
        out->gateway = item_addr(item, "g");
        out->dns = item_addr(item, "d");
        break;
    }
    cJSON_Delete(root);
    return how;
}

bool net_prefs_set_route(const char *ssid, const wifi_route_t *route) {
    if (!ssid || !ssid[0] || !route) return false;
    net_prefs_read_t how;
    cJSON *root = routes(&how);
    if (!root) return false;   // whatever is wrong, other networks' may be in there
    for (int i = cJSON_GetArraySize(root) - 1; i >= 0; i--) {
        if (!strcmp(item_ssid(cJSON_GetArrayItem(root, i)), ssid)) cJSON_DeleteItemFromArray(root, i);
    }
    bool ok = true;
    if (wifi_route_is_set(route)) {
        cJSON *item = cJSON_CreateObject();
        ok = cJSON_GetArraySize(root) < NET_PREFS_ROUTES_MAX && item && cJSON_AddStringToObject(item, "s", ssid)
             && add_addr(item, "g", route->gateway) && add_addr(item, "d", route->dns)
             && cJSON_AddItemToArray(root, item);
        if (!ok) cJSON_Delete(item);
    }
    char *text = ok ? cJSON_PrintUnformatted(root) : NULL;
    ok = text && write_text(ROUTES_KEY, text);
    cJSON_free(text);
    cJSON_Delete(root);
    return ok;
}

char *net_prefs_list_routes(net_prefs_read_t *how) {
    cJSON *root = routes(how), *out = root ? cJSON_CreateArray() : NULL, *item;
    bool ok = out != NULL;
    cJSON_ArrayForEach(item, root) {
        cJSON *one = ok ? cJSON_CreateObject() : NULL;
        ok = one && cJSON_AddStringToObject(one, "ssid", item_ssid(item))
             && (item_damaged(item) ? cJSON_AddTrueToObject(one, "damaged") != NULL
                                    : add_addr(one, "gateway", item_addr(item, "g")) && add_addr(one, "dns", item_addr(item, "d")))
             && cJSON_AddItemToArray(out, one);
        if (!ok) {
            cJSON_Delete(one);
            break;
        }
    }
    char *text = ok ? cJSON_PrintUnformatted(out) : NULL;
    if (root && !text) *how = NET_PREFS_UNREAD;
    cJSON_Delete(out);
    cJSON_Delete(root);
    return text;
}

bool net_prefs_clear_routes(void) {
    return write_text(ROUTES_KEY, "[]");
}

net_talk_t net_prefs_talk(void) {
    esp_err_t err;
    char *text = read_text(TALK_KEY, &err);
    net_talk_t talk = !text ? NET_TALK_DEFAULT : !strcmp(text, "phone") ? NET_TALK_PHONE_FIRST
                      : !strcmp(text, "wifi") ? NET_TALK_WIFI_FIRST : NET_TALK_DEFAULT;
    free(text);
    return talk;
}

bool net_prefs_set_talk(net_talk_t talk) {
    return write_text(TALK_KEY, talk == NET_TALK_PHONE_FIRST ? "phone" : talk == NET_TALK_WIFI_FIRST ? "wifi" : "");
}
