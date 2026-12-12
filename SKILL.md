---
name: r350
display_name: "R350手表逆向"
description: 三星 Gear Fit（SM-R350 / Wingtip / SM-R3500）智能手表的协议、固件与二次开发知识库。用于：给 R350 写 Android 宿主 App 或 PC 端工具、调试 SPP/Bluetooth 通道、解析或构造三星封帧与 CUIP(0x42) 报文、逆向 wingtip_in.bin / wingtip_ex.bin 固件、反编译 Gear Fit Manager(wms) 找协议真相、判断某功能（表盘/通知/图标/壁纸/传感器）能否实现及其上限、排查"一连上就重启/白屏/卡等待确认"类问题。提到 Gear Fit、R350、SM-R350、Wingtip、CUIP、Gear Fit Manager、ScupSpiCodec、MAET 时使用。
---

# R350手表逆向

三星 Gear Fit（SM-R350，内部代号 Wingtip，固件 R350XXU0BOA2）的协议与固件事实库。所有结论来自固件反汇编、官方 APK 字节码、两个同版本开源实现和真机抓包交叉验证，可直接当事实使用。

## 一、先记住的三条红线

1. **不要"一版一版试"**。协议真相全在固件和官方 APK 里，先查再写代码。
2. **不要给手表灌分片图像**。固件按"第一帧 len" malloc 后无条件追加、无容量校验，多片必然堆溢出 → 看门狗重启。单帧上限 9800 字节（70×70 RGB565）。
3. **不要指望 CUIP 远程 UI**。固件是纯 CUIP 客户端（只处理 RES 类消息），从不主动发 `APPICON_REQ(22)`；官方 APK 里没有任何 dialog/control/widget/view 类，两个开源实现也全不碰 0x42 的 UI 部分。要显示内容只能走通知页、天气槽位、壁纸这三条已实证的路。

## 二、设备底座

| 项 | 值 |
|---|---|
| MCU | STM32F439ZI，M4F 180MHz，2MB 内部 Flash，256KB SRAM |
| 存储 | MX69V28F64，16MB NOR + 8MB pSRAM；FatFs 挂 `nor:1:\`、`nor:2:\` |
| 屏 | 1.84" 432×128 曲面 AMOLED，无 GPU |
| 传感器 | MPU-6500、ADI 心率、Melfas 8FM006A 触摸 |
| 无线 | BCM4334WKUBG（BT4.0 + Wi-Fi 硬件，**但无 Wi-Fi 协议栈**） |
| 电源 | MAX77836，210mAh |
| 软件栈 | embOS + dlmalloc + Bluedroid + SC 系列 C++ UI + MAET/SPI 私有图像编码 + CUIP 远程 UI |

固件镜像：`wingtip_in.bin`（内部 Flash 完整镜像，基址 **0x08000000**，2,080,768 B）、`wingtip_ex.bin`（外部 NOR，基址 **0x60000000**，3,864,440 B）。

## 三、蓝牙层封帧（所有端口通用）

```
[port:u8][len:u32 LE][payload:len]
```
总长 = len + 5。端口号就是 `WingtipApp.ordinal()`：

| 端口 | 枚举 | 固件 app |
|---|---|---|
| 0 | FEATURE_EXCHANGE | — |
| 1 | HOME | cuiphome_app |
| 2 | HEALTH | health_app |
| 3 | NOTIFICATION | notification_app |
| 4 | STATUS_MANAGER | settings_app |
| 5 | FIND_MY_WINGTIP | findmydevice_app |
| 6 | MEDIA_CONTROLLER | mediacontroller_app |
| 7 | GESTURE_SERVICE | gesture |
| 8 | SENSORDATA_SVC | sensordata_service_app |
| 9 | CALL_APP | call_app |
| 10 | ALARM_APP | — |
| 11 | SPLANNER_APP | — |
| 66 (0x42) | PORT_CUP | cuip_service_app |
| 77 | PORT_FOTA | — |
| 78 | PORT_FOTA_COMMAND | — |
| 99 | PORT_CM | — |
| 100 | PORT_CM_FEATURE | — |
| 44 / 127 | RSSI | — |

握手还有四包裸写、**不带帧头**（顺序固定）：`00 04 00 00 00 03 00 00 00`(SAP_HELLO) → `4D 04 00 00 00 4F 44 49 4E`(MODEL，"ODIN") → `64 08 00 00 00 04 02 01 01 04 02 05 01`(CFG) → `4E 02 00 00 00 01 01`(CONFIRM)。

## 四、连上之后必须走完官方六步

少一步手表就停在"正在等待来自 Gear Fit Manager 的确认…"或时钟不动：

1. `77` ← `"ODIN"`（FOTA 握手）
2. `100` ← `[4,2,1,1,4,2,5,1]`（CM_FEATURE）
3. `78` ← `[1,1]`（FOTA_COMMAND）
4. `4` ← `{1}`（STATUS_INITIALIZE）
5. `4` ← `{23}`（STATUS_DEVICE_INFO_REQUEST，回设备串 R350XXU0BOA2 / SM-R350 / CHN / 序列号）
6. `1` ← `setTime()`（**HOME_TYPE_SET_TIME，30 字节，最容易被漏掉**，漏了手表时钟就停在最后一次配对时间）

之后每分钟可发 `4 {11}` 查电量，回 `0B <电量> <充电态>`。

## 五、能显示内容的面，只有这几个

| 面 | 通道 | 能放什么 | 状态 |
|---|---|---|---|
| 通知页 | port 3，type 0–37 | 标题/正文/时间/动作，可带 63×63 图标 | 已实证可用 |
| 图标 | port 3，type 33 ⇄ 34 | 手表发 IMAGE_REQUEST(34) 要图，手机回 IMAGE(33) | 被动应答 |
| 天气表盘槽位 | port 1，type 9 | 图标 + 温度 + 地点，画在表盘上 | 官方支持 |
| 壁纸 | port 4，子命令 0x0F | 整屏 432×128 的 SPI 图（+324×96 预览） | 唯一能铺满屏 |
| 闹钟 / 日程 / 媒体曲名 | port 10 / port 1 type 5 / port 6 | 结构化文本 | 官方支持 |
| CUIP 远程 UI | port 66 | 理论上是控件树 | **无人成功过，别投时间** |

图标必须是 **RGB565、70×70、stride=140、9800 字节单帧**（固件 `0x81E1558` 写死）。官方 App 用 63×63 再经 MAET 压缩，且只在收到 34 之后才发。

## 六、工作流：怎么查协议真相

**要新功能的载荷格式** → 先看 `references/protocol.md`，没有再反编译官方 APK（`references/apk-reverse.md` 给了重下与 dexdump 命令、关键检索串）。

**要判断固件某条路径** → 反汇编 `wingtip_in.bin`（基址 0x08000000），地址索引在 `references/firmware.md`。capstone 5.0.7 与 objdump 可用。

**扫描方法学（很关键）**：这份 release 固件裁掉了全部日志串，字符串引用扫描一律 0 命中；代码大量用"结构体基址 + 固定偏移"，不走绝对地址，所以 `.word` / `movw*movt` / ADR 三类扫描天然无效。有效做法是从已知函数边界起头线性反汇编（`skipdata=True` 会吞掉 tbb 跳表），再逆着找调用点 `bl 0xXXX`。

**要对照第三方做法** → `references/opensource.md`。

**写 Android 宿主端** → `references/android-host.md`（工程结构、构建命令、Kotlin 踩坑清单）。

**踩坑前先查** → `references/dead-ends.md`，已确认的死路，重试纯浪费时间。

## 七、脚本

`scripts/cuip.py`：构造/解析 CUIP 报文与蓝牙封帧，含 APPINFO、APPICON（含分片校验）、INVOKE、握手、SET_TIME 载荷。写新功能时先用它离线算出字节再写进 App，避免上机才发现长度错。

```bash
python3 scripts/cuip.py appinfo 1 GearFit
python3 scripts/cuip.py handshake --w 432 --h 128
python3 scripts/cuip.py settime
```

## 八、参考文件

- `references/protocol.md` — 端口全表、CUIP 命令码与包格式、各端口消息类型、SET_TIME 布局、通知数据类型枚举、字符串编码约定
- `references/firmware.md` — 内存映射、关键地址与函数、CUIP 分发器、APPICON 崩溃机理
- `references/apk-reverse.md` — 官方包重下、dexdump、关键类与方法、检索串
- `references/opensource.md` — OpenFit 与 Gadgetbridge 的常量表与可行做法
- `references/android-host.md` — 自研宿主 App 结构与构建命令、Kotlin 坑
- `references/dead-ends.md` — 已验证死路与假阳性
