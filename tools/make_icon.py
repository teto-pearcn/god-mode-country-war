#!/usr/bin/env python3
"""生成应用图标 PNG（纯标准库，无第三方依赖），让仓库保持全文本。

用法：python3 tools/make_icon.py <res输出目录>
生成 mipmap-mdpi/hdpi/xhdpi/xxhdpi/xxxhdpi 下的 ic_launcher.png。
"""
import math
import pathlib
import struct
import sys
import zlib

SIZES = {'mipmap-mdpi': 48, 'mipmap-hdpi': 72, 'mipmap-xhdpi': 96,
         'mipmap-xxhdpi': 144, 'mipmap-xxxhdpi': 192}
BG = (8, 24, 38)        # 深蓝背景，与游戏背景一致
OCEAN = (23, 92, 140)   # 海洋
LAND = (64, 170, 92)    # 陆地
RIM = (150, 210, 255)   # 高光边


def pixel(x, y, size):
    cx = cy = size / 2
    r = size * 0.38
    d = math.hypot(x - cx, y - cy)
    if d > r:
        return BG
    if d > r - max(1.5, size * 0.02):
        return RIM
    # 用正弦条纹粗略模拟大陆形状
    lon = (x - cx) / r
    lat = (y - cy) / r
    land = math.sin(lon * 4.2 + 1.3) * math.cos(lat * 3.1) > 0.18
    # 左上高光
    light = max(0.0, 1.0 - math.hypot(x - cx * 0.7, y - cy * 0.65) / r)
    base = LAND if land else OCEAN
    return tuple(min(255, int(c + light * 45)) for c in base)


def write_png(path, size):
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # filter: none
        for x in range(size):
            rows += bytes(pixel(x, y, size))

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(rows), 9))
           + chunk(b'IEND', b''))
    path.write_bytes(png)


def main():
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'build/res')
    for folder, size in SIZES.items():
        d = out / folder
        d.mkdir(parents=True, exist_ok=True)
        write_png(d / 'ic_launcher.png', size)
    print('图标已生成到', out)


if __name__ == '__main__':
    main()
