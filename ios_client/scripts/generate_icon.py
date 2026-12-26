#!/usr/bin/env python3
"""生成 1024x1024 无 Alpha 通道（RGB）的 VideoLingo Remote App 图标。"""

import math
import os
import struct
import zlib

SIZE = 1024


def _clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))


def _blend(dst, src, alpha: float):
    inv = 1.0 - alpha
    return (
        dst[0] * inv + src[0] * alpha,
        dst[1] * inv + src[1] * alpha,
        dst[2] * inv + src[2] * alpha,
    )


def _point_in_rounded_rect(x, y, cx, cy, hw, hh, r) -> float:
    dx = max(abs(x - cx) - (hw - r), 0.0)
    dy = max(abs(y - cy) - (hh - r), 0.0)
    return math.hypot(dx, dy) - r


def _point_in_triangle(px, py, ax, ay, bx, by, cx, cy) -> bool:
    def sign(x1, y1, x2, y2, x3, y3):
        return (x1 - x3) * (y2 - y3) - (x2 - x3) * (y1 - y3)

    d1 = sign(px, py, ax, ay, bx, by)
    d2 = sign(px, py, bx, by, cx, cy)
    d3 = sign(px, py, cx, cy, ax, ay)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def _write_png_rgb(path: str, width: int, height: int, raw_rgb_rows: bytes) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)  # color_type=2 (RGB, no alpha)
    idat = zlib.compress(raw_rgb_rows, level=6)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", idat))
        f.write(chunk(b"IEND", b""))


def main():
    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "VideoLingoRemote",
        "Assets.xcassets",
        "AppIcon.appiconset",
        "AppIcon-1024.png",
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    rows = bytearray()
    cx = SIZE / 2.0
    cy = SIZE / 2.0

    # 播放三角形顶点
    ax, ay = 438.0, 355.0
    bx, by = 438.0, 669.0
    tx, ty = 678.0, 512.0

    for y in range(SIZE):
        rows.append(0)  # filter byte
        ty_norm = y / (SIZE - 1.0)
        for x in range(SIZE):
            tx_norm = x / (SIZE - 1.0)
            # 深海蓝到科技靛紫的渐变底色
            t = 0.55 * tx_norm + 0.45 * ty_norm
            r = 12.0 + 38.0 * t
            g = 24.0 + 78.0 * (1.0 - abs(ty_norm - 0.35))
            b = 68.0 + 162.0 * (0.4 + 0.6 * t)

            # 右上角柔和青蓝光晕
            glow_d = math.hypot(x - 760.0, y - 240.0) / 560.0
            if glow_d < 1.0:
                ga = (1.0 - glow_d) ** 2 * 0.45
                r, g, b = _blend((r, g, b), (56.0, 189.0, 248.0), ga)

            # 左下角暖紫光晕
            glow_d2 = math.hypot(x - 240.0, y - 820.0) / 540.0
            if glow_d2 < 1.0:
                ga2 = (1.0 - glow_d2) ** 2 * 0.42
                r, g, b = _blend((r, g, b), (129.0, 140.0, 248.0), ga2)

            # 中央毛玻璃感圆角卡片
            card_sdf = _point_in_rounded_rect(x, y, cx, cy, 290.0, 290.0, 88.0)
            if card_sdf < 1.5:
                ca = max(0.0, min(1.0, 1.5 - card_sdf))
                r, g, b = _blend((r, g, b), (255.0, 255.0, 255.0), ca * 0.16)
                if -5.0 < card_sdf < 1.0:
                    r, g, b = _blend((r, g, b), (224.0, 242.0, 254.0), ca * 0.38)

            # 右上无线信号弧线
            dist_sig = math.hypot(x - 670.0, y - 340.0)
            angle = math.degrees(math.atan2(340.0 - y, x - 670.0))
            if -10.0 <= angle <= 100.0:
                for rad in (85.0, 140.0):
                    if abs(dist_sig - rad) < 13.0:
                        sa = max(0.0, min(1.0, (13.0 - abs(dist_sig - rad)) / 2.5))
                        r, g, b = _blend((r, g, b), (125.0, 211.0, 252.0), sa * 0.92)

            # 中心白色播放图标
            if _point_in_triangle(x, y, ax, ay, bx, by, tx, ty):
                r, g, b = _blend((r, g, b), (248.0, 250.0, 252.0), 0.98)

            # 底部三段进度小圆条（象征 Stage A / B / C）
            for idx, bx0 in enumerate((336.0, 466.0, 596.0)):
                seg_sdf = _point_in_rounded_rect(x, y, bx0 + 46.0, 742.0, 46.0, 13.0, 13.0)
                if seg_sdf < 1.0:
                    aa = max(0.0, min(1.0, 1.0 - seg_sdf))
                    color = (56.0, 189.0, 248.0) if idx == 0 else ((99.0, 102.0, 241.0) if idx == 1 else (52.0, 211.0, 153.0))
                    r, g, b = _blend((r, g, b), color, aa * 0.95)

            rows.append(_clamp(r))
            rows.append(_clamp(g))
            rows.append(_clamp(b))

    _write_png_rgb(out_path, SIZE, SIZE, bytes(rows))
    print(f"Generated AppIcon: {out_path}")


if __name__ == "__main__":
    main()
