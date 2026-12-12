# 已验证死路（不要重试）

## 资源获取

- apkpure / apkmirror / apkcombo / apk.support：curl 直连全部超时。
- 百度网盘：errno 9019，脚本化下载不可用。
- 贴吧：web_fetch 被合规拦截。
- ifixit 拆解页：被拦截。
- Windows 本机 `Invoke-WebRequest` 直连 `api.github.com` / `codeload.github.com` 失败，改用 web_fetch 或 curl。

## 固件侧

- 搜 `jerryscript` / `duktape` / `quickjs` / `lua`：全 0 命中，没有 JS 引擎。
- 搜 `zip` / `inflate` / `unzip` / `zlib`：全 0，没有压缩解压。
- 搜 WLAN / Wi-Fi 协议栈符号：全 0，硬件有但无栈。
- `[CUIP]` 日志串做 `.word` 扫描：0 命中，release 裁掉了。
- `cmp rX,#imm` 连续序列扫描：命中数据区假阳性。
- 线性反汇编加 `skipdata=True`：吞掉 tbb 跳表，跳转目标全错。

## 协议侧

- 主动向手表推 APPICON（不等 34）：手表静默丢弃，且分片会重启。
- 试探 CUIP 的 dialog/控件：固件从不发 `DIALOGLIST_REQ`，`CupService` 门控字节无人置 1。
- 用字符串定位 CUIP 代码：不可行，见上。
- 期待手表主动请求图标：只有官方 App 在特定通知场景下才被请求。

## 工具侧

- 系统 `openjdk-17-jdk-headless`：apt 源无此包。
- `aapt2 dump` 读 `resources.arsc`：Invalid file。
- PIL `PixelAccess.setpixel`：不存在，用 `putpixel`。
- PIL `ImageDraw.text` 传 int 颜色：TypeError，要传 tuple。
- `⏻` `⌂` `⌫` `❚❚` `✔` 及 emoji 在 NotoSansCJK 下显示为方框，预览用 `■ ▣ ▼ ● ◆ ◀ ←`。
- `/tmp` 会被清空，中间产物放项目目录或写可重建脚本。
- python heredoc 里含 `%` 会被 shell 破坏，改用文件写入或转义。

## 用户明确否决的方向

- CUIP 模拟表盘。
- 全部自生成表盘（"不要这些表盘，太简单了""你不要搞表盘了"）。
- 一版一版试（要求先查清再写）。
