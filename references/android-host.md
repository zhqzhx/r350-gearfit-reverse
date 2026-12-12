# Android 宿主端实现要点

自研宿主是一个普通 Android App，通过 RFCOMM/SPP 连手表，按 `[port][len u32 LE][payload]` 封帧。工程参考实现：Kotlin + 纯 Canvas 绘制手机侧界面。

## 目录结构

```
app/src/main/java/<pkg>/
  Spp.kt          蓝牙连接、帧编解码、握手六步
  CupHost.kt      CUIP 主机状态：app 注册、下发 RES
  Cuip2.kt        CUIP 包构造（packet/le16/le32/resAppInfo/resAppIcon/invokeReq/...）
  AppIcon.kt      通知通道图标（33/34）
  IcoGen.kt       位图转 565 / BGRA / RGBA
  Ui.kt           手机侧 UI 绘制
  OpenFit.kt      通知构造（各 datatype 的 payload）
  WallpaperSender.kt  port 4 / 0x0F 壁纸
app/src/main/java/com/samsung/android/sdk/cup/ScupSpiCodec.java   # 与官方同名桩类
app/src/main/jniLibs/armeabi-v7a/libSpiCodec.so
```

## 连接与握手

```kotlin
val uuid = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB") // SPP
```

握手顺序（裸写、无帧头的四包必须先发）：

1. `00 04 00 00 00 03 00 00 00`
2. `4D 04 00 00 00 4F 44 49 4E`
3. `64 08 00 00 00 04 02 01 01 04 02 05 01`
4. `4E 02 00 00 00 01 01`
5. `send(4, byteArrayOf(1))`
6. `send(4, byteArrayOf(23))`
7. `send(1, setTimePayload())`

帧写入建议按 990 字节分块，块间 6ms 间隔；蓝牙栈 MTU 小，整帧一次写容易截断。

## 关键实现约束

- 只发单帧图标（9800 B）。`resAppIconChunks` 这类分片函数必须废掉或强制 unit=9800 且一次发完。
- `APPICON_REQ`（22）在固件里根本不存在，不要主动推图；只在收到 34 时回 33。
- 连接后收到的 port 0 四字节 `03` 表示能力协商完成，可触发握手（但不要重复触发，会打断已有 app 注册）。
- 断开后必须清空 CupHost 的注册表，否则重连时 appId 复用会让固件侧状态错乱。

## Kotlin 踩坑清单（都是实际编译失败过的）

1. 颜色参数用 `intArrayOf(r,g,b)`，不是 `listOf`/`intArrayOf(0xFF...)`。
2. 没有三元运算符，用 `if (x) a else b`。
3. 线程 lambda 里不能 `return`，用 `return@run` 或改结构。
4. `key` / `name` 是父类成员，不能当局部变量名。
5. `tick` 必须 `override fun tick(dt: Double): Boolean`。
6. `= try {...}` 表达式体里不能 `?: return null`。
7. `android.media.ImageCapture` 类不存在。
8. `out@ run {}` label 与变量同名会编译错。
9. 局部变量同名遮蔽父类成员。
10. 批量正则替换容易吃掉括号，改完必须编译。
11. `ScrollView` 只能有一个子 View。
12. `ViewGroup.LayoutParams` 必须全限定。
13. `setMargins` 只能加在 `LayoutParams` 上。
14. `Paint.fontMetrics` 是属性不是方法。
15. `onActivityResult` 同一 Activity 只能有一个。
16. 函数类型是 `(ByteArray)->Unit` 时，日志里不要 `ok=$ok`，会打出 `kotlin.Unit`。

## 构建

```bash
export JAVA_HOME=~/jdk17
export ANDROID_SDK_ROOT=$HOME/android-sdk
~/gradle/gradle-8.2/bin/gradle assembleDebug --no-daemon -q 2>&1 | grep -E "^e:|error:|FAILURE" | head -20
# 无输出即成功
ls -l app/build/outputs/apk/debug/app-debug.apk
```

系统 `openjdk-17-jdk-headless` 的 apt 源不可用，需自带 JDK 与 gradle。aapt2 直接读某些 `resources.arsc` 会报 Invalid file，取图标改用 `PackageManager`。

## 手机侧界面约定

- 手表画布坐标 `x∈[0,128]`、`y∈[0,432]`，手表旋转 90° 后显示为 432×128。
- 主题色：BG `#07080B`、CARD `(21,23,28)`、INK `(11,12,15)`、WHITE `(237,237,240)`、GREY `(110,114,128)`、LIME `(160,255,62)`、AMBER `(240,146,46)`、SKY `(0,210,220)`、ROSE `(240,96,116)`、VIOLET `(152,124,255)`、描边 `(52,58,76)`。
- 1080+ 像素宽的手机屏上做预览，比例按 432×128 等比放大。
