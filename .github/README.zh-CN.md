# muse-gadget-waveshare-175c

[English](README.md) | 简体中文

给 **微雪 ESP32-S3-Touch-AMOLED-1.75C** 圆屏用的 Muse 固件，基于官方的
[meta/muse-gadget-sdk](https://github.com/meta/muse-gadget-sdk) 修改。

> **这是个人业余项目，不是 Meta 的产品。** 与 Meta、微雪没有关联，也没有得到它们的认可或支持。

> [!IMPORTANT]
> **第一次刷机之前，必须先备份原来的固件。** 刷机有风险，见[刷机](#刷机)。
>
> 作者自己的 1.75C 现在运行的就是这份公开代码。不过不是每一项都在板子上试过，哪些试过、哪些没有，见[验证情况](#验证情况)。

[修改清单](CHANGES.md)（英文） · [跟上游同步](SYNCING.md)（英文） · [上游 README](../README.md)（英文）

## 先看这三条

1. **只支持 ESP32-S3-Touch-AMOLED-1.75C**（ESP32-S3，32 MB flash，8 MB PSRAM）。其他板子请用官方仓库。
2. **每个人用自己的 SDK token**，在 [gadgets.muse.ai](https://gadgets.muse.ai/settings/sdk-tokens) 申请，
   使用前请读 [Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) 原文。简单说：
   - 仅限个人、非商业使用；
   - 不要公开或分享 token，也不要分享带 token 的固件、编译目录或 flash 备份；
   - 不要出售带 token 的设备，不要公开挂售或做推广；
   - 可以在条款第 2 节的限制内，把少量设备送给认识的人。对方要用自己的 Muse 账号配对，
     配对前要先告诉对方设备会怎样处理他们的数据；
   - 不能让人以为设备由 Meta 制作或认可。

   以上是概括，以条款原文为准。
3. 本项目不发布编译好的固件，也不提供 token，需要自己编译。

## 比官方多了什么

| 功能 | 说明 |
|---|---|
| Wi-Fi 和手机蓝牙自动选择 | 能通过 Wi-Fi 连上 Muse 时走 Wi-Fi；连不上、而配对过的手机连着蓝牙时，按键改走手机上的 Muse App（屏幕显示 “Via phone”） |
| Wi-Fi 下用 Muse 原声念回复 | 留言的回复直接用 Muse 自己的声音念出来，屏幕同时显示字幕；取不到语音，或者念到一半断了，字幕会继续显示 |
| 24 px 简体中文字幕 | Noto Sans SC 字体（与思源黑体同源），收录 GB2312 和《通用规范汉字表》一、二级的全部汉字，以及一部分人名用字 |
| 布局不变 | 换成较大的中文字库后，角色和英文字幕仍在官方 Wi-Fi 版的位置 |
| 按网络指定网关和 DNS | 让圆屏在某个 Wi-Fi 下走局域网里的另一台路由器，单独保存，重新配对也不丢 |
| 手机设置优先 | 圆屏上出现手机设置的确认提示后，后台重试会等它完成；失败时屏幕有提示，能判断原因的会写明 |
| Wi-Fi 开关 | 点中后画面立即变化，实际断开可能稍晚一点 |
| 留言改送手机 | Wi-Fi 送不出去的留言改由手机送出，除非 Muse 可能已经收到。送到一半手机断开的，会留下来由你决定 |
| 喇叭更响 | 针对小喇叭压缩语音，音量开到最大也不再削顶。用 `>spk.dsp` 调整或关闭，见[日常使用](#日常使用) |
| Wi-Fi 回复后不再误报 | 以前手机也连着时，回复已经从 Wi-Fi 收到了，屏幕还会显示 “Something went wrong”。现在不会了；手机真的出错时显示 “Phone app error” |
| 网络诊断 | 串口命令 `>net.check`、`>net.renew` |

逐个文件的说明见 [CHANGES.md](CHANGES.md)（英文）。

**回复怎么出声：**

- 走 Wi-Fi 时，圆屏向你自己的 Muse 取语音（MP3）来播放。官方的 1.75C 固件没有开启这个功能；官方 Linux SDK 用的是
  同一个接口（`LinkSession.stream_tts()`）。取不到语音或关了扬声器时，只显示文字。
- 走手机蓝牙时，语音由官方 App 提供。
- 官方正在讨论给 Linux SDK 换一个新的语音接口
  （[PR #879](https://github.com/meta/muse-gadget-sdk/pull/879)，`POST /api/gadget/voice/speak`）。
  如果以后停用现在的接口，这里也要跟着换。

## 验证情况

作者自己的 1.75C 运行的就是这份公开代码：固件是提交 `00afd496`，之后只改了测试清单和文档。
现在还没有版本标签，因为[打标签前的检查清单](SYNCING.md#checks-after-merging)（英文）还有几项没在板子上做。每次推送都由
[CI](https://github.com/teaguexiao/muse-gadget-waveshare-175c/actions/workflows/waveshare-175c.yml) 编译，并运行本项目选定的相关测试。
如果你刷了，欢迎开 issue 说说结果。

用公开代码在作者的 1.75C 上测过的。除了最后两项，都是在调大喇叭音量之前测的，之后固件只改了这一处：

- 手机也连着时，走 Wi-Fi 对话 13 轮：每轮都有回复，之后没有误报出错；
- 关掉 Wi-Fi，走手机对话 10 轮：全部送到了手机，9 轮有语音回复，另外 1 轮被测试脚本打断，App 报了错；
- 关掉 Wi-Fi 且手机没连时，按说话键不会录音；
- 连续运行 30 分钟以上，没有重启；
- 从本项目的旧版本换过来后，配对、Wi-Fi 和指定的网关都还在；
- 喇叭更响：录音测得最大音量提高约 4 dB，作者听过，觉得够响，声音正常。

用以前的版本用过或试过、当前版本没有重测的：

- 手机锁屏时，通过手机对话；
- 连着 Wi-Fi 但连不上 Muse 时，按键走手机并得到语音回复；
- 屏幕上的中文显示，包括静音时用字幕看回复；
- 空闲、录音、发送、回复时角色的位置；
- Wi-Fi 开关，由程序模拟点击 10 次（手指点按见[日常使用](#日常使用)）；
- 指定的网关不通时，屏幕提示，不会改走主路由；
- 在 Wi-Fi 下连续使用 12 分钟：19 轮留言和朗读，没有断续，没有重启。

目前只有电脑端测试的：

- 重新配对、Reset pairing、忘记网络后，指定的网关仍然保留；
- 手机设置优先，以及设置失败时的提示；
- 已经录好的留言改送手机，以及无法确认有没有送到时留在 **Unsent note**；
- 手机设置过程中或正在连接时更改网关或代理，串口的回复，以及网关设置损坏或读不出来时的处理；
- 屏幕上的 “Phone not connected” 和 “Open Muse app” 两句提示；
- 朗读到一半断掉；
- `>talk_first=phone`（手机优先）。

没有测过：用电池时开大音量、长期稳定性和续航。

## 已知限制

- 没有 Wi-Fi 实时通话。
- 喇叭很小。音量处理能让它更响，但补不出低音，压缩后的声音也会稍微不自然一点。
- 不能在线升级：关闭了 Wi-Fi 和蓝牙升级，免得官方固件自动覆盖自己编译的版本。更新只能用 USB 重新刷，
  上游的安全修复也要自己同步。
- 没有 Opus 编码，蓝牙语音用 SBC 或 LC3。
- 主画面用的是官方 Wi-Fi 版的样式，所以没有官方蓝牙版的通话按钮、状态页、个人头像主画面和**密码锁**。介意的话请用官方固件。
- 字库里没有的字会显示成方框，包括大部分只在繁体中使用的字和韩文。
- 走手机蓝牙时，实测有声音的回复不显示字幕。静音时有没有字幕还没有测过。
- Wi-Fi 下从松手到出声要等一会儿：一次 19 轮的测试里，最快 3.3 秒，一般 4.2 秒（中位数），最慢 19 秒。
- 关掉 Wi-Fi 后画面立即变化，但正在进行的请求会先做完，所以实际断开可能晚一些。

## 编译

需要 **ESP-IDF v6.0.3**，macOS 或 Linux，还要一根能传数据的 USB 线。先按
[上游说明](../esp32/README.md#1-install-esp-idf-v603)装好系统依赖，再运行：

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
python tools/flash_backup.py waveshare-s3-175c --chip esp32s3 -p PORT -b 460800 0 0x2000000
```

完成后会显示文件的位置。**继续之前先核对：这份文件确实是从这块板子读出来的，大小正好是 33,554,432 字节。**
如果工具说备份已经存在，而你不确定它是哪来的，就把 `waveshare-s3-175c` 换成别的名字再读一次。

读到一半出现 `Serial data stream stopped` 之类的错误，就把 `460800` 改成 `115200` 再来。我们在一块板子和一台 Mac 上遇到过：
460800 和 921600 读取都会中断，115200 才稳定，读完整片大约要 47 分钟。
这个工具不会自动降速，也不能接着上次读，失败后要从头来。写入用 460800 没有遇到问题。

备份存在 `~/.local/share/muse-gadgets/backups/`。里面可能有 SDK token、Wi-Fi 密码和配对凭证，不要分享。

**2. 刷入：**

```sh
(cd build-175c && python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash "@flash_args")
```

从本项目的旧版本更新，一般会保留配对和 Wi-Fi 设置。从官方的纯 Wi-Fi 固件换过来，需要重新配对；
从其他固件换过来，不要指望能保留什么。

连不上时，先关掉占用串口的程序。还不行就手动进入下载模式
（[微雪的说明](https://docs.waveshare.net/ESP32-S3-Touch-AMOLED-1.75C/FAQ)）：

1. 让板子完全断电：拔掉 USB，接了电池的话还要关机；
2. 按住 BOOT，同时接上 USB 通电，再松开；
3. 刷完后不会自动退出下载模式，要再断电、上电一次。之后串口名可能会变。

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

圆屏没有厂商验证，App 无法证明连上的是哪台设备。请在可信的地方配对，把圆屏放在手边，只确认自己刚刚发起的请求。

已经配对的圆屏如果换了 SDK token，要在设置里 Reset pairing，再重新配对。

## 日常使用

- **说话：** 按住上面的键，说完松开就发送。熄屏时，第一次按只会点亮屏幕，要再按住一次。
- **下面的键：** 短按熄屏或亮屏，快速连按两次开关手机蓝牙设置，按住 1.5 秒关机。
- **翻页：** 左右滑动，在“最近的回复”、主画面、设置之间切换。
- **音量：** 在角色身上上下拖动，拖到 0 就是静音，静音时用字幕显示回复。
  喇叭很小，所以声音会先经过压缩，让它更响。想调整可以用串口发 `>spk.dsp=500,-32,5,24`，依次是低频切除（Hz）、
  压缩门限（dB）、压缩比、增益（dB），这就是内置的数值；增益调小更自然，但也更轻。`>spk.dsp=off` 关掉，
  `>spk.dsp=on` 重新打开，设置会记住。
- **设置里的 Wi-Fi 开关：** 能点到的范围比较小，手指偶尔要多点几次，对准开关本身点。

更多见[按键与手势说明](../esp32/devices/guides/muse-waveshare-s3-175c.md)（英文，上游提供）。

主画面上方显示下一次说话预计走哪条路：

| 显示 | 意思 |
|---|---|
| Ready | 走 Wi-Fi |
| Via phone | 走手机蓝牙，手机要配对过、连着蓝牙，并登录了 Muse App |

**在设置里关掉 Wi-Fi 后，** 只走手机。手机接不了时，按说话键不会录音，屏幕会显示原因：

- “Phone not connected”：手机没有连上蓝牙。
- “Open Muse app”：手机连着，但 Muse App 还没准备好。打开 App，看看有没有登录。

**出错时，** 看文字就知道走的是哪条路：“Phone app error” 是手机上的 Muse App 报的错，这条消息走的是手机，请到手机上看；
“CAN'T REACH MUSE”“LOST CONNECTION TO MUSE”“NO REPLY FROM MUSE” 是 Wi-Fi 这边的问题。

**“MAY HAVE SENT - SEE SETTINGS”：** 一条留言经手机送出时，圆屏无法确认有没有送到：
手机断开或重新连接了，或者 App 还没回应你就又按了说话键。先到 Muse App 里看看有没有收到。没有的话，
打开 **Settings > Unsent note**，选 **Send again** 重发，或选 **Delete** 删除。圆屏不会自己重发。
它只保留最近的一条，最多 30 分钟；重启，或者新留言需要空间时，也会清掉。

想先走手机，用串口发 `>talk_first=phone`；改回来发 `>talk_first=wifi`；只发 `>talk_first` 是查询。

## 指定网关和 DNS

用写 token 时的那个串口窗口设置。**每次只发一条，看到回复再发下一条。** 下面是示例地址，换成自己的网络名和局域网地址。

设置：

```text
>wifi_route={"ssid":"MyWiFi","route":{"gateway":"192.0.2.2","dns":"192.0.2.2"}}
```

查询：

```text
>wifi_route={"ssid":"MyWiFi"}
```

清除：

```text
>wifi_route={"ssid":"MyWiFi","route":{"type":"off"}}
```

`>wifi_routes` 列出全部，`>wifi_routes=clear` 一次清除全部。

| 回复 | 意思 |
|---|---|
| `@wifi_route saved next_join` | 已保存。圆屏现在没连这个网络，下次连上时生效 |
| `@wifi_route saved pending` | 已保存，稍后生效：圆屏会重新连接；如果手机正在设置，会等设置完 |
| `@wifi_route applied` | 已在这个网络上生效。后面带 `off_subnet` 表示网关不在这个网络里，所以没有使用 |
| `@wifi_routes cleared` | 已全部清除。圆屏现在没有连接任何网络 |
| `@wifi_routes cleared pending` | 已全部清除。正在用的网络如果设过网关，会像上面那样重新连接，之后回复 `@wifi_routes applied` |
| `error storage` | 这次没读到或没存上，原来的设置没有改动，再发一次 |
| `error damaged` | 保存的设置读不懂，见下面 |

- 网关必须和圆屏在同一个网段。不在的话，会改用路由器通过 DHCP 给的网关和 DNS。
- 路由器给圆屏续租地址（DHCP）时，新设置也会直接生效，不一定要等到重新连接。
- 网关在同一网段但没有回应时，圆屏会一直用它，并在屏幕上提示，不会改走主路由。
- 屏幕显示 “Gateway setting damaged”，说明保存的网关设置损坏了。为了不走错路，圆屏不会连接这个网络
  （整个列表都坏了时，所有网络都不连）。重新设置一次网关。如果回复 `error damaged`，说明整个列表都坏了，圆屏不会覆盖它：
  先发 `>wifi_routes=clear` 清掉所有网络的设置，再重新设置。

这只是局域网路由设置，不改变 Muse 的使用条件，也请遵守当地法律和 Muse 的条款。

`>net.check` 显示当前的地址、网关和 DNS，并测试网关和 Muse 服务器有没有回应。`>net.renew` 请路由器给圆屏续租地址。
**在 issue 里贴这些输出或日志之前，先删掉网络名称、IP 地址、设备名和 token。**

## 转手之前

**清空整片 flash，再重新刷机。** Reset pairing 不会删掉 SDK token 和网关设置，普通方式删除的数据也还能从 flash 里读出来：

```sh
python -m esptool --chip esp32s3 -p PORT erase-flash
```

然后从[刷机](#刷机)的第 2 步做起。

## 换回其他固件

- **官方 Muse 固件：** 用[官方网页刷机工具](https://meta.github.io/muse-gadget-sdk/)选择这块板子，
  或者用上游仓库的 `main` 分支自己编译。可能需要重新配对。
- **恢复刷机前的样子：** 写回从这块板子读出的备份：

  ```sh
  python -m esptool --chip esp32s3 -p PORT -b 460800 write-flash 0 "/完整路径/备份文件.bin"
  ```

- **没有备份时，用微雪公开的原厂固件：** 在微雪仓库的
  [firmware 目录](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/tree/main/firmware)下载文件名带
  `FactoryOnly` 的文件，按那里的说明先清空、再从 `0x0` 写入。它是通用的出厂固件，**不含你这块板子自己的数据**
  （原来的设置、配对等），所以不能代替备份。我们没有试过这个办法。

## 跟上游更新

`main` 原样复制官方的 `main`，可能比 `waveshare-175c` 里合并到的官方版本新；修改都在 `waveshare-175c`。
这份固件基于哪个官方提交，写在 [CHANGES.md](CHANGES.md) 开头。同步步骤见 [SYNCING.md](SYNCING.md)（英文）。

## 许可证

代码按 [Apache License 2.0](../LICENSE) 提供，版权归各自作者。改过的上游文件在文件头注明，汇总在
[CHANGES.md](CHANGES.md)。第三方内容各有自己的许可证：来自上游的列在[上游 README](../README.md#license)，
本项目新增的列在 [CHANGES.md](CHANGES.md#third-party-content)。官方的 Jollybot 形象不在 Apache 许可范围内。

本仓库新增的字库 `muse_font_cjk_sc_24.c` 是 Noto Sans SC Medium 2.004 的子集，版权归 Adobe，按
SIL Open Font License 1.1 提供，见
[LICENSE-noto-cjk.txt](../esp32/components/muse/fonts/LICENSE-noto-cjk.txt)。

朗读功能的请求代码改编自 [bowwow-muse-ai-stick](https://github.com/bowwowxx/bowwow-muse-ai-stick)
（Apache-2.0），出处写在 `muse_chat_session.cpp` 里。

Apache 许可证只管代码，不包含使用 Muse 服务和 SDK token 的权利，那些由
[Gadget SDK Terms](https://gadgets.muse.ai/sdk-terms) 规定。Muse、Meta、微雪（Waveshare）是各自所有者的商标。
