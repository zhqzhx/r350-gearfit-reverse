# 官方 APK 反编译指南

## 包信息

| 项 | 值 |
|---|---|
| 包名 | `com.samsung.android.wms` |
| 版本 | versionName 1.117.0306 / versionCode 1595 |
| targetSdk | 21 |
| 混淆 | **无**，类名与字段完整可读 |

下载：Gear Fit Manager-Nonsamsung（23,184,834 B）。apkpure / apkmirror / apkcombo / apk.support 直连全部超时，不要试。

## 反编译

```bash
unzip -o app.apk 'classes*.dex' -d dis
~/android-sdk/build-tools/34.0.0/dexdump -d dis/classes.dex > dis.txt   # 约 54 MB
```

`dexdump -d` 输出的字节码可读性足够，不必上 jadx。注意 `/tmp` 会被清空，产物要放到项目目录或可重建。

## 关键类

| 类 | 作用 |
|---|---|
| `WingtipApp` | 端口枚举（ordinal 即端口号） |
| `DataExchangeManager` | 封帧 `[port][len u32][payload]`，`newFixedDataComposer(len+5)` |
| `DataProtocolConstants` | `BYTE_ORDER=LITTLE_ENDIAN`、`DEFAULT_CHARSET=UCS-2`、`DEFAULT_DECODING_CHARSET=US-ASCII` |
| `AbstractNotificationProtocol$EDataType` | 通知数据类型枚举，序数即 wire 值 |
| `NotificationController` | `sendAppIconToWingtip(packageName)` |
| `WingtipNotificationDataHandler` | `requestIconImage(pkg)`，由 `DATA_TYPE_IMAGE_REQUEST(34)` 触发 |
| `ScupSpiCodec` | native：`maete_encode`，图标转 MAET/SPI |

## 关键检索串

```
sendAppIconToWingtip
requestIconImage
DATA_TYPE_IMAGE_REQUEST
convertToByteArray
DataProtocolConstants
AbstractNotificationProtocol$EDataType
WingtipApp
```

## 还原出的图标方法

```java
iconBitmap        = 从包名取图标（电话/健康走内置资源）
resizedIconBitmap = Bitmap.createScaledBitmap(icon, 63, 63, true)
composer          = DataComposer.newVariableDataComposer()
writeByte(33)                       // DATA_TYPE_IMAGE
dataBytes = convertToByteArray(packageName)   // UCS-2
writeByte(dataBytes.length); writeBytes(dataBytes)
iconSPI = ScupSpiCodec.encode(resizedIconBitmap)
writeShort(iconSPI.length); writeBytes(iconSPI)
send(WingtipApp.NOTIFICATION, ...)  // port 3
```

## 重要否证结论

- 官方包内 `Dialog` / `Control` / `Widget` / `View` 类数量均为 **0**。
- 官方对 CUIP 只做：握手拿能力、注册 + APPINFO + ALIVELIST、点图标发 `INVOKE(48)`。
- 官方**一次都没调过远程 UI 渲染**。

## native 库

`lib/armeabi/libSpiCodec.so` 321,276 B；`lib/arm64-v8a/libSpiCodec.so` 379,240 B；`lib/arm64-v8a/libSpiCodec32.so` 321,276 B。
字符串含 `maete_encode`、`maete_encode_header`、`com/samsung/android/sdk/cup/ScupSpiCodec`（RegisterNatives 按类名绑定）。

要在自研 App 里复用，最稳的是把对应 ABI 的 so 拷进 `jniLibs` 并保留同名 Java 桩类，签名必须完全一致，否则 RegisterNatives 失败。
