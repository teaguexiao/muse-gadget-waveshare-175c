/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * Adapted from this repository's own for muse-gadget-waveshare-175c by teaguexiao; see .github/CHANGES.md.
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

/*
 * Where Muse is on the Waveshare 1.75C's Wi-Fi face (MUSE_SIM_BOARD=w175,
 * CONFIG_MUSE_CLASSIC_FACE) in each state, with captions in English and Chinese. Built
 * without a CJK font and with the 24 px Chinese one, Muse's picture must be
 * the same box in both: the numbers below are the plain build's. The text
 * mustn't reach Muse, the meter, the page dots or a hint that shows, nor
 * leave the circle. OUT=DIR saves each state.
 */
#undef NDEBUG
#define CONFIG_MUSE_CLASSIC_FACE 1   /* the face a Wi-Fi build has */
#include <assert.h>
#include <stdio.h>
#include <SDL.h>
#include "sim_board.h"
#include "sim_platform.h"
#include "sim_services.h"
#include "mg_link.h"
#include "muse_subs.h"

/* The phone's app over Bluetooth, and Muse over Wi-Fi, as muse_ui.c's classic face asks for them. */
static mg_link_t s_link = MG_LINK_DISCONNECTED;
static bool s_wifi_muse = true;
mg_link_t mg_ble_link(void);
mg_link_t mg_ble_link(void) { return s_link; }
bool muse_voice_via_phone(void);
bool muse_voice_via_phone(void) { return !s_wifi_muse; }
#include "../../components/muse/muse_ui.c"

static int s_failed;

static void run(int ms)
{
    for (int i = 0; i < ms; i += 20) {
        sim_time_advance_us(20000);
        lv_timer_handler();
    }
}

static void save(const char *name)
{
    const char *dir = getenv("OUT");
    if (!dir) return;
    lv_display_t *d = sim_board_display();
    lv_refr_now(d);
    static uint8_t px[466 * 466 * 3];
    assert(!SDL_RenderReadPixels(lv_sdl_window_get_renderer(d), NULL, SDL_PIXELFORMAT_RGB24, px, 466 * 3));
    char path[512];
    snprintf(path, sizeof(path), "%s/%s.ppm", dir, name);
    FILE *f = fopen(path, "wb");
    assert(f);
    fprintf(f, "P6\n466 466\n255\n");
    fwrite(px, 1, sizeof(px), f);
    fclose(f);
}

static bool overlap(const lv_area_t *a, const lv_area_t *b)
{
    return a->x1 <= b->x2 && b->x1 <= a->x2 && a->y1 <= b->y2 && b->y1 <= a->y2;
}

static void check(bool ok, const char *state, const char *what)
{
    if (!ok) {
        printf("FAIL %s: %s\n", state, what);
        s_failed++;
    }
}

/* The label's text as drawn: its lines' box. */
static lv_area_t text_box(lv_obj_t *lbl, int scale)
{
    lv_area_t a;
    lv_obj_get_coords(lbl, &a);
    lv_point_t size;
    lv_text_get_size(&size, lv_label_get_text(lbl), lv_obj_get_style_text_font(lbl, 0), 0,
                     lv_obj_get_style_text_line_space(lbl, 0), lv_area_get_width(&a), LV_TEXT_FLAG_NONE);
    int w = LV_MIN(size.x, lv_area_get_width(&a)) * scale, cx = (a.x1 + a.x2 + 1) / 2;
    if (lbl == s_caption_lbl) size.y = LV_MIN(size.y, lv_area_get_height(&a));
    int y1 = scale > 1 ? (a.y1 + a.y2 + 1) / 2 - size.y * scale / 2 : a.y1;
    return (lv_area_t){ cx - w / 2, y1, cx + (w + 1) / 2 - 1, y1 + size.y * scale - 1 };
}

static void state(const char *name, muse_mode_t mode, bool speaker, const char *caption, int x1, int y1, int px)
{
    sim_services_set_speaker(speaker);
    muse_state_set_mode(mode);
    muse_state_set_caption("%s", caption);
    run(800);   /* past Muse's move */
    lv_area_t m;
    lv_obj_get_coords(s_canvas, &m);
    printf("%-18s Muse %d,%d - %d,%d (%dx%d)", name, (int)m.x1, (int)m.y1, (int)m.x2, (int)m.y2,
           (int)lv_area_get_width(&m), (int)lv_area_get_height(&m));
    check(m.x1 == x1 && m.y1 == y1 && lv_area_get_width(&m) == px && lv_area_get_height(&m) == px, name, "Muse moved");
    lv_obj_t *lbl = s_answer >= 0 ? s_reply_lbl : s_caption_lbl;
    if (caption[0]) {
        lv_area_t t = text_box(lbl, s_answer >= 0 ? s_answers[s_answer].scale : 1);
        printf("  text %d,%d - %d,%d", (int)t.x1, (int)t.y1, (int)t.x2, (int)t.y2);
        /* Muse's art: its picture less the blank columns and rows. */
        int cell = lv_area_get_width(&m) / MUSE_PX_W;
        check(t.y1 > m.y2 - ART_BLANK_ROWS * cell, name, "text over Muse");
        check(t.y2 < 466 / 2 + 466 / 2 - 38, name, "text over the page dots");
        for (int i = 0; i < 4; i++) {
            float x = (i & 1 ? t.x2 + 1 : t.x1) - 233.0f, y = (i & 2 ? t.y2 + 1 : t.y1) - 233.0f;
            check(x * x + y * y <= 223.0f * 223.0f, name, "text past the ring");
        }
        lv_obj_t *hints[] = { s_mic_icon, s_aux_icon };
        for (int i = 0; i < 2; i++) {
            if (hints[i] && !lv_obj_has_flag(hints[i], LV_OBJ_FLAG_HIDDEN)) {
                lv_area_t h;
                lv_obj_get_coords(hints[i], &h);
                check(!overlap(&t, &h), name, "text over a hint");
            }
        }
        if (mode == MUSE_MODE_LISTENING) {
            lv_area_t b;
            lv_obj_get_coords(s_meter[0], &b);
            check(t.y1 > b.y2, name, "text over the meter");
        }
    }
    printf("\n");
    save(name);
}

int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    sim_time_reset();
    sim_services_reset();
    lv_init();
    muse_state_init();
    muse_board = sim_board_get();
    assert(muse_board->width == 466 && muse_board->round && !s_home);
    assert(muse_ui_start() == ESP_OK);
#define FULL 73, 53, 320
#define HEARD 105, 85, 256
#define READ 169, 38, 128
    state("idle", MUSE_MODE_IDLE, true, "", FULL);
    state("idle-hint", MUSE_MODE_IDLE, true, "Hold to mute", FULL);
    state("idle-hint-gone", MUSE_MODE_IDLE, true, "", FULL);
    state("idle-long", MUSE_MODE_IDLE, true, "Microphone error, try again", FULL);
    state("listening", MUSE_MODE_LISTENING, true, "0.8s", FULL);
    state("sending", MUSE_MODE_THINKING, true, "Sending voice note", HEARD);
    state("thinking", MUSE_MODE_THINKING, true, "", HEARD);
    state("heard-en", MUSE_MODE_SPEAKING, true, "Sure! The museum opens", HEARD);
    state("read-sending", MUSE_MODE_THINKING, false, "Sending voice note", READ);
    state("read-en", MUSE_MODE_SPEAKING, false, "Sure!", READ);
    state("idle-muted", MUSE_MODE_IDLE, false, "", FULL);
    state("error", MUSE_MODE_ERROR, true, "No Wi-Fi", FULL);
#if CONFIG_MUSE_CJK_FONT
    state("idle-zh", MUSE_MODE_IDLE, true, "正在查天气", FULL);
    state("idle-zh-long", MUSE_MODE_IDLE, true, "正在帮你查明天去北京的火车票\n和酒店", FULL);
    state("heard-zh", MUSE_MODE_SPEAKING, true, "你好，朋友！今天是十二月\n三十日，最高气温21度，", HEARD);
    state("heard-mixed", MUSE_MODE_SPEAKING, true, "iPhone 17 Pro 官网 8999\n元起，《三体》明天上映。", HEARD);
    state("read-zh", MUSE_MODE_SPEAKING, false, "你好，朋友！今天是十二月\n三十日，最高气温21度。", READ);
    state("idle-after", MUSE_MODE_IDLE, true, "", FULL);
#endif
    /* The phone's app connected: Muse stays, and the label says where a press goes. */
    s_link = MG_LINK_READY;
    state("ble-at-home", MUSE_MODE_IDLE, true, "", FULL);
    check(strcmp(lv_label_get_text(s_state_lbl), "Via phone") != 0, "ble-at-home", "Wi-Fi should take it");
    s_wifi_muse = false;
    state("ble-away", MUSE_MODE_IDLE, true, "", FULL);
    check(!strcmp(lv_label_get_text(s_state_lbl), "Via phone"), "ble-away", "the label");
    check(lv_label_get_text(s_ble_icon)[0] != 0, "ble-away", "the Bluetooth icon");
    state("ble-listen", MUSE_MODE_LISTENING, true, "0.8s", FULL);
    state("ble-speak", MUSE_MODE_SPEAKING, true, "", HEARD);
#if CONFIG_MUSE_CJK_FONT
    /* A muted reply's subtitles, as the phone sends them. */
    muse_subs_bench("你好， 朋友！ 今天 北京 最高 气温 21 度， 适合 去 West Lake 散步， 傍晚 可能 下雨， 记得 带伞。", 0);
    state("ble-subs-zh", MUSE_MODE_SPEAKING, false, "", READ);
    check(muse_subs_band_drawn(), "ble-subs-zh", "no subtitles");
#endif
    lv_deinit();
    assert(!s_failed);
    return 0;
}
