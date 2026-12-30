# muse-gadget-waveshare-175c

[English](README.md) | 简体中文

给 **微雪 ESP32-S3-Touch-AMOLED-1.75C** 圆屏用的 Muse 固件，基于官方的
[meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk) 修改。

> **这是个人业余项目，不是 Meta 的产品。** 与 Meta、微雪没有关联，也没有得到它们的认可或支持。

> [!IMPORTANT]
> **第一次刷机之前，必须先备份原来的固件。** 刷机有风险，见[刷机](#刷机)。
>
> 下面这些功能，作者自己的 1.75C 已经在用。公开的这份代码后来又合并了较新的上游更新，并做了整理。
> 合并后的版本已在电脑上编译成功、通过测试，但还没有重新刷到板子上。

[修改清单](CHANGES.md)（英文） · [跟上游同步](SYNCING.md)（英文） · [上游 README](../README.md)（英文）

## 先看这三条

1. **只支持 ESP32-S3-Touch-AMOLED-1.75C**（ESP32-S3，32 MB flash，8 MB PSRAM）。其他板子请用官方仓库。
2. **每个人用自己的 SDK token**，在 [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens) 申请，
   使用前请读 [Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) 原文。简单说：
   - 仅限个人、非商业使用，只能连自己的 Muse 账号；
   - 不要公开或分享 token，也不要分享带 token 的固件、编译目录或 NVS 备份；
   - 不要出售带 token 的设备，不要公开挂售或做推广；
   - 不能让人以为设备由 Meta 制作或认可。

   以上是概括，以条款原文为准。
3. 这个仓库只提供源码，不提供编译好的固件，也不含任何 token。

## 比官方多了什么

| 功能 | 说明 |
|---|---|
| Wi-Fi 和手机蓝牙自动选择 | 在家走 Wi-Fi；Wi-Fi 够不到，或连着 Wi-Fi 但连不上 Muse 时，按键改走手机上的 Muse App（屏幕显示 “Via phone”） |
| Wi-Fi 下用 Muse 原声念回复 | 留言的回复直接用 Muse 自己的声音念出来，字幕同步显示；取不到语音时只显示文字 |
| 24 px 简体中文字幕 | Noto Sans SC 字体（与思源黑体同源），覆盖 GB2312、《通用规范汉字表》一二级字和一部分人名用字 |
| 角色位置 | 用中文大字时，角色和英文字幕仍在官方 Wi-Fi 版的位置 |
| 按网络指定网关和 DNS | 让圆屏在某个 Wi-Fi 下走局域网里的另一台路由器，单独保存，重新配对也不丢；转手前要清除 |
| 手机设置优先 | 手机发起设置时，后台重试会让路；失败会在屏幕上说明原因 |
| Wi-Fi 开关 | 点中后画面立即变化，不会再自己弹回去 |
| 留言改送手机 | Wi-Fi 没送出去、且确定 Muse 没收到的留言，会改由手机送出 |
| 网络诊断 | 串口命令 `>net.check`、`>net.renew` |

逐个文件的说明见 [CHANGES.md](CHANGES.md)（英文）。

**回复怎么出声：**

- 走 Wi-Fi 时，圆屏向你自己的 Muse 取语音（MP3）来播放。官方 ESP32 固件目前没有内置这个功能；官方 Linux SDK 有，
  用的是同一个接口（`LinkSession.stream_tts()`）。取不到语音或关了扬声器时，只显示文字。
- 走手机蓝牙时，语音由官方 App 提供。
- 官方正在讨论把 Linux SDK 换到新的语音接口
  （[PR #879](https://github.com/meta/muse-gadget-sdk/pull/879)，`POST /api/gadget/voice/speak`）。
  它合并之后，这里也要跟着换，在那之前仍用现在的接口。

## 验证情况

这里的功能，作者自己的 1.75C 已经在用，用的是合并之前的版本。公开的这份代码功能相同，
后来又合并了较新的上游更新，去掉了只在本地使用的改动，并修正了审查中发现的几处问题。
合并后的版本能编译、放得进分区，相关的电脑端测试也通过了，但**还没有重新刷到板子上**，所以暂时没有打版本标签。
如果你刷了，欢迎开 issue 说说结果。

下面这些在作者的 1.75C 上用过或试过，用的是合并之前的版本：

- 通过手机蓝牙和 Muse 对话，包括手机锁屏时；
- 关掉 Wi-Fi 后、再打开 Wi-Fi 后，都能和 Muse 对话；
- 屏幕上的中文显示和角色的位置；
- 设置页的 Wi-Fi 开关：由程序模拟点击 10 次，每次都立即生效（不是手指实测，手指点按见“日常使用”）；
- 连着 Wi-Fi 但连不上 Muse 时，按键走手机并得到语音回复；
- 指定的网关不通时，屏幕提示，不会改走主路由；
- 空闲、录音、发送、回复时角色的位置；
- 在 Wi-Fi 下连续 12 分钟、19 轮留言和朗读，没有断续，没有重启；
- 静音时用中文字幕显示回复。

只有电脑端测试、没有在实板上验证的：

- 重新配对、Reset pairing、忘记网络后，指定的网关仍然保留；
- 手机设置优先，以及设置失败时的提示；
- 已经录好的留言从 Wi-Fi 改送手机；
- `>talk_first=phone`（手机优先）；
- 长期使用、续航。

## 已知限制

- 没有 Wi-Fi 实时通话。
- 不能在线升级：关闭了 Wi-Fi 和蓝牙升级，免得官方固件自动覆盖自己编译的版本。更新只能用 USB 重新刷，
  上游的安全修复也要自己同步。
- 没有 Opus 编码，蓝牙语音用 SBC 或 LC3。
- 主画面用的是官方 Wi-Fi 版的样式，所以没有官方蓝牙版的通话按钮、状态页、个人头像主画面和**密码锁**。介意的话请用官方固件。
- 只有在中文字库里的字能显示：繁体独有的字和韩文会显示成方框。
- 走手机蓝牙时，声音和字幕只能二选一：实测有声音的回复不显示字幕。静音时能不能看到字幕没有测过。
- Wi-Fi 下从松手到出声要等一会儿：实测 19 轮，最快 3.3 秒，中位数 4.2 秒，最慢一次 19 秒，其余 18 轮都在约 6 秒以内。
- 关掉 Wi-Fi 后画面立即变化，但如果正好有请求在进行，真正断开最多可能要等十几秒。

## 编译

需要 **ESP-IDF v6.0.3**，macOS 或 Linux。装法见
[上游说明](../esp32/README.md#1-install-esp-idf-v603)，概括如下：

```sh
git clone -b v6.0.3 --recursive https://github.com/espressif/esp-idf.git ~/esp/esp-idf-v6.0.3
~/esp/esp-idf-v6.0.3/install.sh esp32s3
```

编译（每开一个新终端都要先运行第一行）：

```sh
. ~/esp/esp-idf-v6.0.3/export.sh
git clone https://github.com/teaguexiao/muse-gadget-waveshare-175c.git
cd muse-gadget-waveshare-175c
.github/175c/build.sh
```

默认分支是 `waveshare-175c`。固件在 `esp32/build-175c/`，用到的配置写在
[build.sh](175c/build.sh) 里。电脑吃力时用 `JOBS=4 .github/175c/build.sh` 限制并行数。

## 刷机

先做三件准备：

- 新开的终端要先运行 `. ~/esp/esp-idf-v6.0.3/export.sh`，不然找不到 `python` 里的 esptool。
- 找到端口：macOS 是 `/dev/cu.usbmodem*`，Linux 是 `/dev/ttyACM*`。下面都用 `PORT` 代替。
- Linux 提示没有权限时，把自己加进 `dialout` 组（有的发行版是 `uucp`），然后重新登录。

以下命令都在 `esp32` 目录里运行：

```sh
cd esp32
```

**1. 备份原来的固件。** 第一次刷之前一定要做，整块 flash 是 32 MB：

```sh
python tools/flash_backup.py waveshare-s3-175c --chip esp32s3 -p PORT -b 460800
```

读到一半出现 `Serial data stream stopped` 之类的错误，就把 `460800` 改成 `115200` 再来。我们在一块板子和一台 Mac 上遇到过：
460800 和 921600 读取都会中断，115200 才稳定，读完整片大约要 47 分钟。
这个工具不会自动降速，也不能接着上次读，失败后要从头来；失败时不会留下残缺的备份。写入用 460800 没有遇到问题。

备份存在 `~/.local/share/muse-gadgets/backups/`。里面有这块板子自己的数据，配对过的还有凭证，不要分享。

**2. 刷入：**

```sh
(cd build-175c && python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash "@flash_args")
```

刷机不会清除已有的配对和 Wi-Fi。连不上时，先关掉占用串口的程序。还不行就手动进入下载模式
（[微雪的说明](https://docs.waveshare.net/ESP32-S3-Touch-AMOLED-1.75C/FAQ)）：

1. 让板子完全断电：拔掉 USB，接了电池的话还要关机；
2. 按住 BOOT，同时接上 USB 通电，再松开；
3. 刷完后不会自动退出下载模式，要再断电、上电一次。

这块板子侧面只有两个按键：上面是 PWR，下面是 BOOT，没有 RESET 键。

原来刷的是别的固件、刷完启动不正常时，可以在**确认备份成功后**用
`python -m esptool --chip esp32s3 -p PORT erase-flash` 清空再刷；这会删掉板子上的全部数据。

**3. 写入自己的 SDK token。** 打开串口：

```sh
idf.py -B build-175c -p PORT monitor
```

日志会不停滚动，输入的字也不会显示出来，这是正常的。直接输入或粘贴下面这一行并回车，把 `你的token` 换成自己的：

```text
>sdk_token=你的token
```

看到 `@sdk_token ok` 后板子会重启。token 存在板子里，不在固件文件里。按 `Ctrl-]` 退出。

## 配对

1. 打开 Muse App，在 **Settings > Devices > Developer mode** 里打开 **Allow community devices**。
2. 在 **Settings > Devices** 点右上角的 **+**，选择 `MuseGadget-W175-` 开头的设备。
3. 圆屏出现提示时，按屏幕上的说明确认。
4. 在 App 里选 Wi-Fi、输入密码。完成后圆屏会重启。

从官方的纯 Wi-Fi 固件换过来时，旧的配对会被清除，需要重新配对一次。

配对没有厂商验证，挡不住正在进行的中间人攻击，请在可信的网络里操作。

## 日常使用

- **说话：** 按住上面的键，说完松开就发送。
- **下面的键：** 短按熄屏或亮屏，按住 1.5 秒关机。
- **翻页：** 左右滑动，在“最近的回复”、主画面、设置之间切换。
- **音量：** 在角色身上上下拖动，拖到 0 就是静音，静音时用字幕显示回复。
- **设置里的 Wi-Fi 开关：** 能点到的范围比较小，手指偶尔要多点几次，对准开关本身点。

更多见[按键与手势说明](../esp32/devices/guides/muse-waveshare-s3-175c.md)（英文，上游提供）。

主画面上方显示这次说话会走哪条路：

| 显示 | 意思 |
|---|---|
| Ready | 走 Wi-Fi |
| Via phone | 走手机蓝牙，手机上要装好并登录 Muse App |

想先走手机，用串口发 `>talk_first=phone`；改回来发 `>talk_first=wifi`；只发 `>talk_first` 是查询。

## 指定网关和 DNS

在串口里发（下面是示例地址，换成自己的网络名和局域网地址）：

```text
>wifi_route={"ssid":"MyWiFi","route":{"gateway":"192.0.2.2","dns":"192.0.2.2"}}
>wifi_route={"ssid":"MyWiFi"}
>wifi_route={"ssid":"MyWiFi","route":{"type":"off"}}
```

依次是设置、查询、清除。`>wifi_routes` 列出全部，`>wifi_routes=clear` 一次清除全部。网关必须和圆屏在同一个网段，否则会被忽略。
网关不通时圆屏会一直等它，并在屏幕上提示，不会改走主路由。
这只是局域网路由设置，不改变 Muse 的使用条件，也请遵守当地法律和 Muse 的条款。

**转手或借给别人之前要先清除。** 这些设置里有你的 Wi-Fi 名称和局域网地址，Reset pairing、解除配对、忘记网络都不会删掉它们。
先发 `>wifi_routes=clear`，再在设置里 Reset pairing。要清得彻底，用上面的 `erase-flash` 清空整片后重新刷机，因为普通的清除
只是标记删除，旧内容可能还留在 flash 里。SDK token 也只有这样才会清掉。

`>net.check` 检查当前网关、DNS 和 Muse 服务器是否连得上。

## 退回官方固件

- **官方 Muse 固件：** 用[官方网页刷机工具](https://meta.github.io/muse-gadget-sdk/)选择这块板子，
  或者用上游仓库的 `main` 分支自己编译。
- **恢复刷机前的样子：** 写回自己的备份（在 `esp32` 目录）：

  ```sh
  python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash 0 备份文件.bin
  ```

- **没有备份时，用微雪公开的原厂固件：** 在微雪仓库的
  [firmware 目录](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/tree/main/firmware)下载文件名带
  `FactoryOnly` 的文件，按那里的说明先清空、再从 `0x0` 写入。它是通用的出厂固件，**不含你这块板子自己的数据**
  （原来的设置、配对等），所以不能代替备份。我们没有试过这个办法。

## 跟上游更新

`main` 只跟上游保持一致，修改都在 `waveshare-175c`。同步步骤见 [SYNCING.md](SYNCING.md)（英文）。

## 许可证

代码按 [Apache License 2.0](../LICENSE) 提供，版权归各自作者。改过的上游文件在文件头注明，汇总在
[CHANGES.md](CHANGES.md)。第三方内容各有自己的许可证，完整列表在[上游 README](../README.md#license)，
其中官方的 Jollybot 形象不在 Apache 许可范围内。

本仓库新增的字库 `muse_font_cjk_sc_24.c` 是 Noto Sans SC Medium 2.004 的子集，版权归 Adobe，按
SIL Open Font License 1.1 提供，见
[LICENSE-noto-cjk.txt](../esp32/components/muse/fonts/LICENSE-noto-cjk.txt)。

朗读功能的请求代码改编自 [bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick)
（Apache-2.0），出处写在 `muse_chat_session.cpp` 里。

Apache 许可证只管代码，不包含使用 Muse 服务和 SDK token 的权利，那些由
[Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) 规定。Muse、Meta、微雪（Waveshare）是各自所有者的商标。
