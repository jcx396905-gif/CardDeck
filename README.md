# CardDeck · 把 Codex 放到键盘旁

**M5Stack Cardputer 标准版 / v1.1 · Windows · 一根 USB-C 数据线**  
USB microphone, dictation keys and a miniature Codex dashboard for the non-ADV Cardputer.

| A · 深色，麦克风居中 | B · 浅色，时钟与听写并排 |
| :---: | :---: |
| [![深色完整动画](media/theme-A.gif)](media/theme-A.gif) | [![浅色完整动画](media/theme-B.gif)](media/theme-B.gif) |
| 会话圆点滑动，秒数轻跳 | 会话编号短暂接替标题，时钟变成计时器 |

**[下载桌面包](https://github.com/jcx396905-gif/CardDeck/releases/latest/download/CardDeck-Windows.zip)** · [合并固件 .bin](https://github.com/jcx396905-gif/CardDeck/releases/latest/download/CardDeck.bin) · [双屏动效播放器](https://github.com/jcx396905-gif/CardDeck/releases/latest/download/CardDeck-Showcase.html) · [逐屏对照图](media/all-states.png)

两段动画各约 37 秒，使用固件的 C++ 绘制代码和虚构的会话、用量与音量，不是实机录像。下载 HTML 后用浏览器打开，无需联网或麦克风；空格暂停，← → 逐段查看。每套 32 段，包括离线、待审批和异常状态。

## 屏幕只有 240 × 135，什么值得一直留下？

- **环的位置不变。** 外环是 5 小时额度，中环是 7 天额度，内环是最近请求占上下文窗口的估算。↑ ↓ 像转表冠一样滚动数字，选中的环稍稍变粗，读数不会因按键改变。没有数据时显示短横线。
- **从大环到小环。** 横向翻到 Token、最近任务、摘要或文件时，三环缩进左上角。回到用量页仍保留刚刚选中的指标。
- **听写会暂时接管屏幕。** 声音强弱带动波形，转写时切成跳动的点。处理结束后回到先前页面。Windows 的其他程序打开 USB 麦克风也会触发音频界面。
- **设置不抢输入。** 长按 ↑ 约半秒进入外观，左右预选，蓝框随选择移动，勾号保留在已保存的主题上。↓ 保存，↑ 取消；闲置 15 秒自动撤销预选。
- **一个回车，两种互斥操作。** 平时是发送当前草稿；出现可确认的审批页时只允许本次请求。需要等画面停稳再按，按住不会连发。复杂或显示不全的审批请在电脑上处理。

## 先看机型

| 机型 | 说明 |
| --- | --- |
| [Cardputer v1.1 / K132-V11](https://docs.m5stack.com/en/core/Cardputer_v1.1) | Stamp-S3A，标准键盘，主要设计机型 |
| [Cardputer / K132](https://docs.m5stack.com/en/core/Cardputer) | Stamp-S3，按相同普通版硬件配置设计，未单独完成全流程实机验证 |
| Cardputer-ADV、其他 ESP32-S3 | **不适用，请勿刷入** |

本项目使用 8 MB Flash、56 键键盘、横向 LCD 和板载麦克风。Windows 端通过 USB Audio 接收单声道 16 kHz PCM16，USB CDC 串口同步按键和屏幕。不是蓝牙键盘，不需要电脑自带麦克风。**仅烧固件不会自动出现 Codex 数据，必须运行配套桥接程序。**

## Windows 快速开始

1. 下载并解压桌面 ZIP。安装 64 位 Python（开发环境为 3.14，需能在终端使用 python），双击 **Setup.cmd** 安装依赖。中文字体可用 Microsoft YaHei 或 HarmonyOS Sans SC。
2. 只连接一台目标板。关机、拔线，按住 **G0** 接入 USB 数据线后松开。执行 **1-Flash.cmd**，核对型号和端口，输入 YES 先备份并校验完整 8 MB，再输入 WRITE 写入。刷写会覆盖现有固件和部分数据。不要上传 backups 目录。
3. 校验成功后按 RST 或重连。Windows 声音设置选择 **CardDeck Mic** 作为默认输入；应用有单独的输入设备设置时也选它。
4. 打开 Windows Codex，展开侧栏，启动 **2-CardDeck.cmd** 并保持运行。切回 Codex，等面板加载。按空格开始，再按一下结束，检查草稿后才按 Enter。
5. 需要恢复时先退出桥接程序，重新进入 G0 下载模式，在同一解压目录运行 **Restore.cmd**。单独备份用 **Backup.cmd**。

熟悉桌面烧录器的用户可单独下载 **CardDeck.bin**。这是 ESP32-S3 合并镜像，起始地址 **0x0**，不是单一应用分区镜像。先核对 SHA-256 和设备；不要写到 0x10000，也不要用设备整片备份代替分发包。独立烧录后仍需步骤 3–4。未验证第三方启动器。

| 操作 | 功能 |
| --- | --- |
| ↑ / ↓ | 在三环间切换；其他面板返回用量环 |
| ← / → | 听写、三环、Token、最近任务、对话摘要、产出文件 |
| 长按 ↑ | 外观；← → 选 A / B，↓ 确认，↑ 取消 |
| 1–5 | 切到最近任务的对应会话。6–9、0 可访问第 6–10 项，取决于侧栏是否可用 |
| 空格或其他普通键 | 切换听写；数字键、四个方向键和回车除外 |
| Enter / OK | 发送前台 Codex 草稿，或批准屏幕上这一次明确的审批；不跨窗口发送 |

## 本地识别、权限与边界

- 默认优先调用 Codex 原生听写，其数据处理取决于 Codex。可选离线识别需要另外取得 [sherpa-onnx SenseVoice 模型](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)，按模型条款使用。将兼容的 model.int8.onnx 和 tokens.txt 放进 model 目录。运行 **3-Local.cmd** 强制本地识别，不与默认桥接同时运行。本地单次最长 60 秒，转写只填入草稿。
- 桥接程序使用 Windows UI Automation、只读的本地 Codex 会话索引及日志。摘要是最近回复的摘录，文件是日志里可识别、仍存在的变更或交付链接，不是完整 Git 差异。Token 累计包含缓存；额度来自最近未过期的记录，不是账单。
- 部分内容会显示在设备上。只连接信任的设备，敏感工作时关闭桥接。核对审批原文后再按 OK；不支持永久授权。程序不模拟全局回车。
- 仅适配具备相应界面控件和本地数据结构的 Windows 桌面版。应用更新、同名会话、空草稿、隐藏侧栏或不支持的语言会使部分功能不可用。用 `.venv\Scripts\python.exe -X utf8 bridge.py --check` 检查连接。
- 首版三环已完成设备握手和五页接收；这个带独立回车的公开构建已完成编译、合并镜像校验和模拟测试，**尚未完成新版实机发送或真实审批验证**。

## 构建与复现

在 Windows 项目根目录运行 Setup.cmd，激活虚拟环境，另外安装 PlatformIO Core 6.2.0。执行 `.\build.ps1` 编译并合并引导程序、分区表、启动数据和应用，输出 CardDeck.bin 与 CardDeck.sha256。开发板配置及库版本见 [platformio.ini](platformio.ini)。

- [src/main.cpp](src/main.cpp) 按键和状态；[src/usb_mic.h](src/usb_mic.h) USB 音频；[src/orbit.h](src/orbit.h) 环形绘制；[panel.py](panel.py) 分包、确认和审批校验。
- `python test_deploy.py` 在内存中验证备份、写入和回滚；`python test_send.py` 和 `python test_panels.py` 使用模拟控件，不发送消息。安装 PlatformIO 的 toolchain-gccmingw32 后可运行 `python check_keys.py src/main.cpp`。
- 安装 Zig 0.14.1、Node.js 和上述 Python 依赖，执行 `.\gallery.ps1`。它将同一绘制代码编译到 WebAssembly，使用 [时间线](timeline.js) 导出两段 GIF、对照图和独立播放器。

[MIT](LICENSE) · [第三方组件](NOTICE.md) · 社区项目，与 M5Stack、OpenAI 无官方隶属关系。
