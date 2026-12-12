# 开源实现对照

两个针对固件 `R350XXU0BOA2` 的公开实现，是除固件与官方 APK 之外最可靠的交叉验证源。

## 1. OpenFit（2015，Java/Android，已停更）

`https://github.com/jareddlc/OpenFit` — README 明写 "developed using firmware: R350XXU0BOA2"。

- `util/OpenFitData.java`：完整端口表与数据类型常量
- `protocol/OpenFitNotificationProtocol.java`：通知载荷布局 `[type:1][msgId:8]` + 逐字段 `[len][bytes]` + `[showOnDevice][0][timeInfo]`
- 明确 **HAS_IMAGE=false，从不发图像**
- 不碰 CUIP

raw：
```
https://raw.githubusercontent.com/jareddlc/OpenFit/master/app/src/main/java/com/solderbyte/openfit/util/OpenFitData.java
https://raw.githubusercontent.com/jareddlc/OpenFit/master/app/src/main/java/com/solderbyte/openfit/protocol/OpenFitNotificationProtocol.java
```

## 2. Gadgetbridge 的 samsung_gearfit 包（活跃）

`https://github.com/pschmitt/Gadgetbridge`（上游 Gadgetbridge 的分支，文件头注明常量取自 OpenFit，AGPL）。

`app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/samsung_gearfit/`

- `GearFitConstants.java` — `BUFFER_SIZE=8192`、`MAX_PAYLOAD_SIZE=4096`、`FRAME_HEADER_SIZE=5`、`UUID_SERVICE=9c86c750-870d-11e3-baa7-0800200c9a66`
- `GearFitProtocol.java` — `setTime`、通知动作、手势、媒体
- `GearFitSupport.java` — `onReady()` 六步序列

raw：
```
https://raw.githubusercontent.com/pschmitt/Gadgetbridge/master/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/samsung_gearfit/GearFitConstants.java
https://raw.githubusercontent.com/pschmitt/Gadgetbridge/master/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/samsung_gearfit/GearFitProtocol.java
https://raw.githubusercontent.com/pschmitt/Gadgetbridge/master/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/samsung_gearfit/GearFitSupport.java
```

注意：GitHub 在本机 `Invoke-WebRequest` 可能直连失败，用 web_fetch 或 curl 走代理。

## 3. 两家一致的结论（可信度高）

- 端口只用 0–11 + 77/78/99/100，**都不碰 CUIP(0x42)**。
- 上电序列 `FOTA("ODIN")` → `CM_FEATURE` → `FOTA_COMMAND` → `INITIALIZE` → `DEVICE_INFO_REQUEST` → `SET_TIME`。
- 字符串用 BOM + UTF-16LE，长度前缀含 BOM。
- 单包上限 4096 安全；8192 为缓冲尺寸。

## 4. 两家都没有的（必须自己逆）

- 图标通路（33/34）——只有官方 APK 有。
- 壁纸写入（port 4 / 0x0F）——只有官方 APK 有。
- 天气表盘槽位（port 1 / type 9）——只有官方 APK 有。
- port 4 的 type 5/6/9/15/17/18/21/24 —— 两边都未入档。
