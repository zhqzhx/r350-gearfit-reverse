# R350 固件逆向索引

## 目录

1. 镜像与加载地址
2. 已定位的关键地址
3. CUIP 编解码 API
4. CUIP 主分发器与跳表
5. APPICON 处理链与崩溃机理
6. 固件内建 app 名表
7. 扫描方法学与假阳性

---

## 1. 镜像与加载地址

| 文件 | 基址 | 大小 |
|---|---|---|
| `wingtip_in.bin` | 0x08000000 | 2,080,768 B (0x1FC000) |
| `wingtip_ex.bin` | 0x60000000 | 3,864,440 B (0x3AF778) |

in 是内部 Flash 完整镜像（含向量表，0x08000000 处为初始 SP 与 Reset_Handler），ex 是外部 NOR。代码主要在 in，资源与部分内建 app 数据在 ex。

工具：`python3` + `capstone 5.0.7`，或 `/usr/bin/objdump`（`objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x08000000`）。

## 2. 已定位的关键地址

| 地址 | 内容 |
|---|---|
| 0x081E4580 | CUIP 握手构造函数（写 appId 0 / cmd 16 / 全部能力字段 / send） |
| 0x081E461C | 设备能力字面量池：126.72、37.512、245.567、dialogSizeLimit=512500 |
| 0x081E0A50 | CUIP 主分发器入口 |
| 0x081E0B84 | cmd 23（APPICON_RES）分支 |
| 0x081E114C | APPICON_RES 处理主体 |
| 0x081E1558 | APPICON 初始化（malloc + 70×70/stride140） |
| 0x081E15C4 | APPICON 数据追加（崩溃点） |
| 0x081E1152 | APPICON 入口门控（查 CupService 激活） |
| 0x081E12A0 | 按 appId 遍历注册表 |
| 0x081E0044 | 解析 DIALOGLIST_RES |
| 0x081E016E | cmd 26 DIALOGLIST_REQ 发送点 |
| 0x081DC704 | 对象名指针 `CUIP_SHIM_APP`（指向 0x603E543C） |
| 0x081DC718 | 对象名指针 `CupService` |
| 0x2E0470（ex 域内偏移） | 固件内建 app 名表 |
| 0x081E4634 | 19 项 × 8 字节 `{函数,函数}` 表（**非 CUIP 用途**，已排除） |

## 3. CUIP 编解码 API

| 地址 | 功能 |
|---|---|
| 0x81DCA20 | init |
| 0x81DCA86 | writeInt（u32 LE） |
| 0x81DCAE8 | writeShort（u16 LE） |
| 0x81DCB4A | writeByte |
| 0x81DCB9A | writeFloat |
| 0x81DCC40 | 写 appId（固定 offset 3） |
| 0x81DCC68 | 写 cmd（固定 offset 2） |
| 0x81DCC70 | finish（回填 dataLength） |
| 0x81DCC9E | send |
| 0x81DCE88 | readU16 |
| 0x81DCED8 | readU8 |
| 0x81DCE38 | readU32 |
| 0x81DCF18 | readBytes(dest, len) |

composer 对象在 `this + 0x24`。

## 4. 主分发器 0x081E0A50

```
cmp r0, #0x34
bhi default
tbb [pc, r0]        ; PC = 0x81E0AD8，53 项字节表
```
目标 = `0x81E0AD8 + 2*byte`。

表项：0→B12、2→B24、4→B30、6→B6C、17→B50、19→B3C、**21→B44**、**23→B84**、25→B58、**27→B60**、49→B0E、51→B78、52→B90，其余到 default。

**含义：固件只处理 RES 类消息（0/2/4/6/52 例外），是纯客户端。**

## 5. APPICON 崩溃机理（0x081E15C4）

```
r2 = [r4+0x14]   ; 本帧声明的 len
r1 = [r4+0x18]   ; 已收偏移
r3 = [r4+0x20]   ; malloc 缓冲（只在首帧按 len 分配）
dest = r3 + r1
bl   0x81DCF18   ; readBytes(dest, len)
[r4+0x18] += len
if ([r4+0x18] == len) → 认为收齐
```

三个缺陷：① malloc 只按首帧 len；② 后续帧无条件 `buf + offset` 写入，不比较 `offset + len` 与容量；③ 完成判据 `已收 == 本帧 len` 对多片永远为假，且首片按整图长度解码会越界读。任何"分片推图标"都会在 1–3 秒内触发 HardFault → 看门狗复位，现象就是"一连上就重启"。

正确做法：单帧 70×70 RGB565 = 9800 字节，dataLength = 9800 + 3。

## 6. 固件内建 app 名表（ex 0x2E0470–0x2E0538）

每名 16 字节对齐：

```
health_app / notification_app / call_app / mediacontroller_app /
findmydevice_app / settings_app / setupwizard_app / cuiphome_app /
cuip_service_app / imageviewer_app / sensordata_service_app / gesture…
```

手表 app 抽屉是固件固定清单，CUIP 注册只能往里加条目，不能改清单结构。

## 7. 扫描方法学与假阳性

- release 构建裁光了日志串，`[CUIP]` 等字符串在固件里**没有任何可定位引用**，别用字符串搜代码。
- 代码大量 `add.w r0, r4, #0x24` 式结构体偏移，没有绝对地址，所以 `.word` / `movw+movt` / ADR 扫描全部 0 命中。
- 有效路径：从已知函数边界起头线性反汇编，再用 `bl 0xXXXX` 反向找调用者；查 `ldr rX,[pc,#imm]` 后面的字面量池找常量。
- `skipdata=True` 会吞掉 tbb 跳表，遇到 `tbb [pc, rN]` 必须手工按字节表解目标。
- `cmp rX, #imm` 连续序列扫描会命中数据区（如 0xb044 处），属假阳性。
