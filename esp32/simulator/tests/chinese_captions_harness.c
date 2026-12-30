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
 * Chinese captions on the Waveshare 1.75C's 466 px circle
 * (MUSE_SIM_BOARD=w175), at 16 px (CONFIG_MUSE_CJK_FONT_NOTO) and 24 px
 * (CONFIG_MUSE_CJK_FONT_SC_24): each character draws, every page the pager
 * makes fits its box and the circle, and the pages together hold the whole
 * reply, no character split or lost. OUT=DIR saves the first pages as PPM.
 */
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <SDL.h>
#include "sim_board.h"
#include "sim_platform.h"
#include "sim_services.h"
#include "muse_options.h"
#include "../../components/muse/muse_ui.c"
#include "../../components/muse/muse_chat_priv.h"   /* muse_chat_caption_at: the voice task's pager */

static float s_now;

static void show(const char *text)
{
    muse_state_set_mode(MUSE_MODE_SPEAKING);
    muse_state_set_caption("%s", text);
    update_status(MUSE_MODE_SPEAKING, s_now += 1.0f);
    lv_obj_update_layout(lv_screen_active());
}

static void save(const char *name, int page)
{
    const char *dir = getenv("OUT");
    if (!dir) return;
    lv_display_t *d = sim_board_display();
    for (int i = 0; i < 25; i++) {   /* Muse's move out of the way ends */
        sim_time_advance_us(20000);
        lv_timer_handler();
    }
    lv_refr_now(d);
    static uint8_t px[466 * 466 * 3];
    assert(!SDL_RenderReadPixels(lv_sdl_window_get_renderer(d), NULL, SDL_PIXELFORMAT_RGB24, px, 466 * 3));
    char path[512];
    snprintf(path, sizeof(path), "%s/%s-%d.ppm", dir, name, page);
    FILE *f = fopen(path, "wb");
    assert(f);
    fprintf(f, "P6\n466 466\n255\n");
    fwrite(px, 1, sizeof(px), f);
    fclose(f);
}

/* The UTF-8 character at *s, which moves past it. */
static uint32_t next_cp(const char **s)
{
    const unsigned char *p = (const unsigned char *)*s;
    int n = p[0] < 0x80 ? 1 : p[0] < 0xE0 ? 2 : p[0] < 0xF0 ? 3 : 4;
    uint32_t c = n > 1 ? p[0] & (0xFF >> (n + 1)) : p[0];
    for (int i = 1; i < n; i++) {
        assert((p[i] & 0xC0) == 0x80);   /* never half a character */
        c = c << 6 | (p[i] & 0x3F);
    }
    *s += n;
    return c;
}

/* Each character of `text` has a glyph in the caption font. */
static void check_draws(const char *text)
{
    for (const char *s = text; *s;) {
        uint32_t c = next_cp(&s);
        lv_font_glyph_dsc_t g;
        if (c != '\n' && (!lv_font_get_glyph_dsc(caption_font(), &g, c, 0) || g.is_placeholder)) {
            fprintf(stderr, "U+%04X: a box\n", (unsigned)c);
            assert(0);
        }
    }
}

/* The page's lines inside the circle, and no wider or more than its box. */
static void check_fits(const char *page, const answer_layout_t *l)
{
    const lv_font_t *font = lv_obj_get_style_text_font(s_reply_lbl, 0);
    int line_h = lv_font_get_line_height(font), n = 0;
    lv_point_t all;
    lv_text_get_size(&all, page, font, 0, CAPTION_LINE_SPACE, l->w / l->scale, LV_TEXT_FLAG_NONE);
    int lines = 1;
    for (const char *p = page; (p = strchr(p, '\n')); p++) lines++;
    assert(lines <= l->lines && all.y == lines * line_h + (lines - 1) * CAPTION_LINE_SPACE && all.y * l->scale <= l->h);
    for (const char *p = page; *p; n++) {
        size_t len = strcspn(p, "\n");
        char line[MUSE_CAPTION_MAX];
        snprintf(line, sizeof(line), "%.*s", (int)len, p);
        lv_point_t one;
        lv_text_get_size(&one, line, font, 0, 0, LV_COORD_MAX, LV_TEXT_FLAG_NONE);
        float half = one.x * l->scale / 2.0f;
        /* From the box's top: a shorter read page is centred, further in. */
        float top = l->top + n * (line_h + CAPTION_LINE_SPACE) * l->scale, bottom = top + line_h * l->scale;
        float y = fabsf(top) > fabsf(bottom) ? fabsf(top) : fabsf(bottom);
        assert(half * half + y * y <= 233.0f * 233.0f);
        p += len + (p[len] == '\n');
    }
}

/* Reads `text` through as it's spoken. Returns how many pages. */
static int check_pages(const char *name, const char *text, int layout)
{
    show("-");
    assert(s_answer == layout && s_page_for == layout);
    char page[MUSE_CAPTION_MAX], last[MUSE_CAPTION_MAX] = "";
    int pages = 0;
    const char *left = text;   /* what no page has shown yet */
    for (size_t at = 0; at < strlen(text); at++) {
        assert(muse_chat_caption_at(text, at, page, sizeof(page)));
        if (!strcmp(page, last)) continue;
        strcpy(last, page);
        assert(strlen(page) < MUSE_CAPTION_MAX - 1);
        show(page);
        assert(!strcmp(lv_label_get_text(s_reply_lbl), page));
        check_draws(page);
        check_fits(page, &s_answers[layout]);
        /* Pages repeat a line, and drop only the spaces they wrap at. */
        const char *best = left;
        for (const char *from = text; from <= left; from++) {
            const char *a = from, *b = page;
            while (*b) {
                while (*a == ' ' || *a == '\n') a++;
                while (*b == ' ' || *b == '\n') b++;
                if (!*b || *a != *b) break;
                a++;
                b++;
            }
            if (!*b && a > best) best = a;
        }
        assert(best > left);
        left = best;
        save(name, pages++);
    }
    assert(!*left);
    return pages;
}

int main(void)
{
    sim_time_reset();
    sim_services_reset();
    lv_init();
    muse_state_init();
    muse_board = sim_board_get();
    assert(muse_board->width == 466 && muse_board->round);   /* MUSE_SIM_BOARD=w175 */
    assert(muse_ui_start() == ESP_OK);

    static const char *const TEXTS[] = {
        "你好，我是小助手。今天是12月29日，最高气温21度，要不要一起看《三体》？没问题！先说两件事：一是订票；二是吃饭。",
        "我帮你查了 iPhone 17 Pro 的价格：官网 8999 元起，教育优惠再减 800 元。需要我把链接发到你的邮箱 test@example.com 吗？",
        "从前，山里住着一只小狐狸，它每天都会爬到最高的石头上，等着看第一缕阳光照进山谷，然后跑回家告诉妈妈：新的一天开始啦！",
    };
    for (size_t i = 0; i < sizeof(TEXTS) / sizeof(TEXTS[0]); i++) {
        char name[32];
        sim_services_set_speaker(true);
        snprintf(name, sizeof(name), "heard%d", (int)i);
        int heard = check_pages(name, TEXTS[i], ANSWER_HEARD);
        sim_services_set_speaker(false);
        snprintf(name, sizeof(name), "read%d", (int)i);
        int read = check_pages(name, TEXTS[i], ANSWER_READ);
        fprintf(stderr, "text %d: %d heard, %d read page(s)\n", (int)i, heard, read);
    }
    /* The option buttons, in the same font. */
    muse_state_set_mode(MUSE_MODE_IDLE);
    muse_state_set_caption("%s", "");
    muse_options_t q = { .selected = -1, .count = 3 };
    strcpy(q.widget_id, "zh");
    strcpy(q.message_id, "zh-1");
    strcpy(q.question, "晚饭想吃什么？");
    strcpy(q.labels[0], "红烧牛肉面（加蛋）");
    strcpy(q.labels[1], "清蒸鲈鱼配米饭");
    strcpy(q.labels[2], "随便，你来定 OK");
    assert(muse_options_publish(&q));
    muse_options_ui_tick(true);
    lv_obj_update_layout(lv_layer_top());
    save("options", 0);
#if CONFIG_MUSE_CJK_FONT_SC_24
    check_draws("喆堃镕昇玥翀");   /* names, past GB2312 */
#endif
    lv_deinit();
    return 0;
}
