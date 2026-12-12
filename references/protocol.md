# R350 协议全表

## 目录

1. 字符串与字节序约定
2. 状态管理端口（port 4 / STATUS_MANAGER）
3. 主屏端口（port 1 / HOME）
4. 通知端口（port 3 / NOTIFICATION）
5. 其他端口（5 / 6 / 7 / 8 / 9 / 10 / 11 / 0）
6. CUIP（port 66）——命令码、包格式、握手
7. 已知错误与崩溃条件

---

## 1. 字符串与字节序约定

- 全部多字节整数 **小端**（`DataProtocolConstants.BYTE_ORDER = LITTLE_ENDIAN`）。
- 字符串默认编码 `UCS-2`（`DEFAULT_CHARSET`），实际写入等价 UTF-16LE。
- Gadgetbridge 的做法：**先写 2 字节 BOM(FF FE)，再写 UTF-16LE 正文，长度前缀把 BOM 算进去**。官方 App 的 `convertToByteArray` 不带 BOM。两种都会被手表接受，但同一通道内不要混用。
- 长度前缀实测有两种：通知通道用 1 字节；CUIP 的 APPINFO 用 1 字节、APPICON 用 4 字节。**别凭直觉写 2 字节**。

## 2. 状态管理端口（port 4 / STATUS_MANAGER）

请求格式：`[type:u8][args...]`。手表回的也是 `[type:u8][...]`。

| type | 名称 | 方向 | 载荷 |
|---|---|---|---|
| 0 | FIRMWARE_VERSION | 回 | 版本串 |
| 1 | INITIALIZE | 发 | 空 |
| 5 | （日程/日历相关） | 回 | 实测 `05 01` |
| 6 | — | 回 | 实测 `06 00` |
| 9 | — | 回 | 实测 `09 01` |
| 11 | BATTERY_REQUEST | 发/回 | 发空；回 `[11][电量:u8][充电态:u8]`，0x55=85%，态 0=放电 2=满电充电 |
| 15 | 壁纸槽位状态 | 回 | 实测 `0F 00 00`、`0F FF FF`（-1 = 该槽位无图） |
| 17 | — | 回 | 实测 `11 00` |
| 18 | app 序数表 | 回 | `12` + 12 字节 `08 09 0B 05 06 07 01 02 03 0A 04 0C` |
| 21 | — | 回 | 实测 `15 0C` |
| 23 | DEVICE_INFO_REQUEST | 发/回 | 发空；回 `17 0C 52 33 35 30…`，`0C` 是长度，串为 `R350XXU0BOA2/SM-R350/CHN/序列号` |
| 24 | — | 回 | 实测 `18 00` |

壁纸写入（官方做法）：`port 4`，子命令 `0x0F`，后接 432×128 SPI 编码图与 324×96 预览。

## 3. 主屏端口（port 1 / HOME）

| type | 名称 | 说明 |
|---|---|---|
| 1 | SET_TIME | 见下方布局 |
| 5 | CALENDAR_EVENTS | 日程事件列表 |
| 9 | WEATHER_CLOCK | 天气表盘槽位：图标 + 温度 + 地点 |
| 12 | WEATHER_REQUEST | 手表主动要天气 |

`SET_TIME` 载荷 30 字节：

```
[1]                    HOME_TYPE_SET_TIME
[秒:i32]               自 epoch 秒
[时区小时:i32]
[时区分钟:i32]
[1]                    TEXT_DATE_FORMAT_TYPE
[is24h:u8]
[inDst:u8]
[2]                    NUMBER_DATE_FORMAT_TYPE
[useDst:u8]
[上次切换:i32]          可用 ZoneRules.previousTransition，取不到填 0
[下次切换:i32]          可用 ZoneRules.nextTransition，取不到填 0
[夏令时秒数:i32]
```

## 4. 通知端口（port 3 / NOTIFICATION）

载荷：`[datatype:u8][msgId:8 字节]` 后跟若干 `[len][bytes]` 字段，末尾 `[showOnDevice:u8][0][timeInfo]`。

### 4.1 数据类型（EDataType 声明序数）

0 INCOMING_CALL、1 MISSED_CALL、2 NOTI_END、3 EMAIL、4 MESSAGE、5 ALARM、6 SPLANNER、7 WEATHER、8 WATER_INTAKE、9 DOSAGE_ALARM、10 CHATON、11 MYSINGLE、12 GENERAL、13 REJECT_ACTION、14 ALARM_ACTION、15 SPLANNER_ACTION、16 DOSAGE_ACTION、17 SMART_RELAY_REQUEST、18 SMART_RELAY_RESPONSE、19 READ_ACTION、20 CONNECTION_ON、21 CONNECTION_OFF、22 DELETE_ACTION、23 SHOW_ON_DEVICE_ACTION、24 QUICK_REPLY_MESSAGE、25 QUICK_REPLY_ACTION、26 REJECT_MESSAGE、27 LIMITATION_START、28 LIMITATION_END、29 TIME_FORMAT、30 ALERT_STYLE、31 EMAIL_REPLY_MESSAGE、32 EMAIL_REPLY_ACTION、**33 IMAGE**、**34 IMAGE_REQUEST**、35 CALL_ACTION、36 CMAS、37 EAS …（注意 OpenFit 的实现里编号是错位的老版本，以官方枚举为准）

### 4.2 图标请求-应答（唯一正确的图标通路）

手表发（34）：

```
[34][len:u8][packageName 字节][...]
```

手机回（33）：

```
[33][len:u8][packageName 字节][iconLen:u16 LE][SPI 编码的图标]
```

官方 `sendAppIconToWingtip`：图标先 `createScaledBitmap(63, 63)`，再 `ScupSpiCodec.encode()` 得 MAET/SPI 字节，包名走 `convertToByteArray`（UCS-2），整包发到 port 3。**唯一触发点是收到 34**——手机不能主动送，送了也不理。

若手表请求里的包名编码不确定，最省事的做法是把请求里的包名字节**原样回写**。

## 5. 其他端口

- **port 5 / FIND_MY_WINGTIP**：`01 00`、`01 01`（触发/停止震动寻找）。
- **port 6 / MEDIA_CONTROLLER**：回 `03`、`04`、`00 01`，即上一首/下一首/播放暂停的按键事件；MAX_MEDIA_VOLUME=15。
- **port 7 / GESTURE_SERVICE**：type 0 = REQUEST（开启手势），type 4 = MEDIA_APP。
- **port 0 / FEATURE_EXCHANGE**：`FEATURE_READY=3`，手表回 4 字节含 `03` 时表示能力协商完成，可触发后续握手。
- **port 100 / CM_FEATURE**：回 `05 02 01 02 03` 与 `05 02 05 02 03`（能力位）。
- **port 78 / FOTA_COMMAND**：回设备串 `R350XXU0BOA2/SM-R350/CHN/序列号`。

## 6. CUIP（port 66）

### 6.1 包头

```
[dataLength:u16][cmd:u8][appId:u16]
```
全小端。**dataLength 不是 payload 全长**：APPINFO 写 `2n+2`，APPICON 写 `spiLen+3`。固件主循环用 `r7 -= dataLength + 5` 推进，写错就当场错位。

### 6.2 命令码

| 码 | 名 | 方向 |
|---|---|---|
| 0 | DATA | — |
| 2/3 | REGISTER_REQ/RES | 手机→表 / 表→手机 |
| 4/5 | UNREGISTER | 同 |
| 6/7 | APP_DESTROYED | 同 |
| 8/9 | DEVICE_FEATURE | 同 |
| 10/11 | ISREGISTERED | 同 |
| 16/17 | HANDSHAKE_REQ/RES | 同 |
| 18/19 | IDLIST | 同 |
| 20/21 | APPINFO | 同 |
| 22/23 | APPICON | 同 |
| 24/25 | ALIVELIST | 同 |
| 26/27 | DIALOGLIST | 同 |
| 48/49 | INVOKE | 同 |
| 50/51 | CHANGE_ENABLE | 同 |
| 52/53 | CHECK_QUEUE | 同 |

固件实际会发：16、18、26、20、24、48、3、5、7、53。**从不发 22**。

### 6.3 握手

REQ 共 39 字节（payload 34）：

```
appId=0, cmd=16, writeInt(4), short(1), short(2), short(0),
float(126.72)  // 宽 mm
float(37.512)  // 高 mm
int(432), int(128),
float(245.567) // dpi
int(512500)    // dialogSizeLimit = 0x7D1F4
```

RES 16 字节：`[len=11][17][appId][ver:u32=1][0][0][1][0]`。

### 6.4 APPINFO

RES：`[dataLength=2n+2][21][appId:u16][nameLen:u8=n][name UTF-16LE][enabled:u8]`

`"GearFit"` 的正确字节：`10 00 15 01 00 07 47 00 65 00 61 00 72 00 46 00 69 00 74 00 01`

REQ 里的 `46 00 46 00` 是 70,70——手表在问"你的图标是 70×70 吗"。

### 6.5 APPICON

首片：`[dataLength=len+3][23][appId:u16][seq=1][00][len:u32][data]`
续片：去掉 `00`，头为 6 字节。
单包官方上限 32000（Java 侧分配），但**固件侧只接受单帧 9800 字节**，见第 7 节。

### 6.6 注册

`REGISTER_REQ`：`[00 00][02][appId]` 共 5 字节；RES 6 字节 `01 00|03|appId|00`。
`INVOKE_RES`：`00 01 31 appId 00`。

## 7. 已知错误与崩溃条件

- **分片 APPICON → 堆溢出 → 重启**。固件 `0x081E15C4` 按第一帧 `len` malloc，之后无条件 `readBytes(dest = buf + offset, len)` 且不校验容量；第二片起越界写。首片若声明为整图长度又会越界读。结论：**只能单帧 9800 字节**。
- `dataLength` 算错 → 后续所有包错位，表现为"问完三个 APPINFO 就永久静默"。
- 握手 `dialogSizeLimit` 若是 0 或极小值，固件会拒绝创建 dialog。
- 注册表未建立（`CupService` 未激活）时，所有 `APPICON_RES` 被 `ldrb [this]` 直接丢弃。
