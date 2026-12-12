#!/usr/bin/env python3
"""R350 报文构造与解析。

用法：
    python3 cuip.py frame 66 160015010007470065006100720046006900740001
    python3 cuip.py appinfo 1 GearFit
    python3 cuip.py appicon 1 icon.rgb565
    python3 cuip.py invoke 1 0
    python3 cuip.py handshake --w 432 --h 128
    python3 cuip.py settime
    python3 cuip.py parse 4200a0000000000c52333530

全部输出十六进制空格分隔，可直接对照抓包。
"""
import argparse
import struct
import sys
import time

PORT_CUP = 66
CMD_REGISTER_REQ = 2
CMD_HANDSHAKE_REQ = 16
CMD_APPINFO_RES = 21
CMD_APPICON_RES = 23
CMD_INVOKE_REQ = 48

ICON_SIDE = 70
ICON_BYTES = ICON_SIDE * ICON_SIDE * 2  # RGB565 = 9800


def le16(v):
    return struct.pack('<H', v & 0xFFFF)


def le32(v):
    return struct.pack('<I', v & 0xFFFFFFFF)


def frame(port, payload):
    return bytes([port & 0xFF]) + le32(len(payload)) + payload


def cuip(cmd, app_id, body):
    """CUIP 包头 [dataLength:u16][cmd:u8][appId:u16]，dataLength 不含自身 2 字节。"""
    data_len = len(body) + 3  # cmd + appId
    return le16(data_len) + bytes([cmd]) + le16(app_id) + body


def appinfo(app_id, name, enabled=1):
    raw = name.encode('utf-16-le')
    n = len(raw) // 2
    body = le16(app_id) + bytes([n]) + raw + bytes([1 if enabled else 0])
    # 固件按 2n+2 校验收包长度（n = 字符数），不是 body 全长
    return le16(2 * n + 2) + bytes([CMD_APPINFO_RES]) + body


def appicon(app_id, data, seq=1):
    """单帧 RGB565。分片会在固件 0x081E15C4 造成堆溢出，禁止。"""
    if len(data) != ICON_BYTES:
        raise ValueError(
            'icon must be exactly %d bytes (70x70 RGB565), got %d' % (ICON_BYTES, len(data)))
    body = le16(app_id) + bytes([seq, 0]) + le32(len(data)) + data
    return le16(len(body) + 2) + bytes([CMD_APPICON_RES]) + body


def invoke(app_id, dialog_id=0):
    body = le16(app_id) + bytes([dialog_id])
    return le16(len(body) + 2) + bytes([CMD_INVOKE_REQ]) + body


def register(app_id):
    return bytes([0, 0, CMD_REGISTER_REQ]) + le16(app_id)


def handshake(width_mm=126.72, height_mm=37.512, w=432, h=128,
              dpi=245.567, dialog_limit=512500):
    body = le32(4)
    body += le16(1) + le16(2) + le16(0)
    body += struct.pack('<f', width_mm) + struct.pack('<f', height_mm)
    body += le32(w) + le32(h)
    body += struct.pack('<f', dpi)
    body += le32(dialog_limit)
    # 握手 dataLength = body 全长（不含 cmd/appId），与真机抓包 0x22 一致
    return le16(len(body)) + bytes([CMD_HANDSHAKE_REQ]) + le16(0) + body


def settime(now=None, tz_hours=None, tz_minutes=None, is24h=1, dst_savings=0):
    now = time.time() if now is None else now
    if tz_hours is None:
        off = -time.timezone if not time.daylight else -time.altzone
        tz_minutes = (off // 60) % 60
        tz_hours = off // 3600
        tz_minutes = tz_minutes if off >= 0 else -tz_minutes
    p = bytes([1])
    p += le32(int(now))
    p += le32(tz_hours)
    p += le32(tz_minutes or 0)
    p += bytes([1, 1 if is24h else 0, 0, 2, 0])
    p += le32(0) + le32(0) + le32(dst_savings)
    return p


def parse_frame(raw):
    if len(raw) < 5:
        return None
    port = raw[0]
    ln = struct.unpack('<I', raw[1:5])[0]
    return port, ln, raw[5:5 + ln], raw[5 + ln:]


def hx(b):
    return ' '.join('%02X' % x for x in b)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('frame', help='给 payload 加蓝牙帧头')
    p.add_argument('port', type=int)
    p.add_argument('hex')

    p = sub.add_parser('appinfo')
    p.add_argument('app_id', type=int)
    p.add_argument('name')

    p = sub.add_parser('appicon')
    p.add_argument('app_id', type=int)
    p.add_argument('file')

    p = sub.add_parser('invoke')
    p.add_argument('app_id', type=int)
    p.add_argument('dialog_id', type=int, nargs='?', default=0)

    p = sub.add_parser('register')
    p.add_argument('app_id', type=int)

    p = sub.add_parser('handshake')
    p.add_argument('--w', type=int, default=432)
    p.add_argument('--h', type=int, default=128)

    p = sub.add_parser('settime')

    p = sub.add_parser('parse')
    p.add_argument('hex')

    a = ap.parse_args()

    if a.cmd == 'frame':
        print(hx(frame(a.port, bytes.fromhex(a.hex.replace(' ', '')))))
    elif a.cmd == 'appinfo':
        pkt = appinfo(a.app_id, a.name)
        print('cuip :', hx(pkt))
        print('frame:', hx(frame(PORT_CUP, pkt)))
    elif a.cmd == 'appicon':
        data = open(a.file, 'rb').read()
        pkt = appicon(a.app_id, data)
        print('cuip :', hx(pkt[:16]), '... total %d bytes' % len(pkt))
        print('frame: total %d bytes' % len(frame(PORT_CUP, pkt)))
    elif a.cmd == 'invoke':
        print(hx(frame(PORT_CUP, invoke(a.app_id, a.dialog_id))))
    elif a.cmd == 'register':
        print(hx(frame(PORT_CUP, register(a.app_id))))
    elif a.cmd == 'handshake':
        pkt = handshake(w=a.w, h=a.h)
        print('cuip :', hx(pkt), '(%d bytes)' % len(pkt))
        print('frame:', hx(frame(PORT_CUP, pkt)))
    elif a.cmd == 'settime':
        p = settime()
        print('payload: %s (%d bytes)' % (hx(p), len(p)))
        print('frame  :', hx(frame(1, p)))
    elif a.cmd == 'parse':
        raw = bytes.fromhex(a.hex.replace(' ', ''))
        r = parse_frame(raw)
        if not r:
            print('too short')
            return
        port, ln, payload, rest = r
        print('port=%d len=%d payload=%s' % (port, ln, hx(payload)))
        if port == PORT_CUP and len(payload) >= 5:
            dl = struct.unpack('<H', payload[0:2])[0]
            print('  cuip dataLength=%d cmd=%d appId=%d'
                  % (dl, payload[2], struct.unpack('<H', payload[3:5])[0]))
        if rest:
            print('  trailing %d bytes ignored' % len(rest))


if __name__ == '__main__':
    sys.exit(main())
