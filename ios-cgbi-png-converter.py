#!/usr/bin/env python3
"""
fix_ios_png.py — 将 iOS IPA 内的 CgBI PNG 转换为标准 PNG

iOS 对 PNG 做了三处私有改动：
  1. 在 IHDR 前插入 CgBI chunk
  2. 像素通道顺序改为 BGRA（标准是 RGBA）
  3. 图像数据使用原始 deflate（去掉了 zlib 头和校验尾）

本脚本逐一还原，输出可被 PS / GIMP / 浏览器正常打开的标准 PNG。

用法：
  # 转换单个文件
  python fix_ios_png.py icon.png

  # 转换整个文件夹（递归）
  python fix_ios_png.py ./assets/

  # 指定输出目录
  python fix_ios_png.py ./assets/ --out ./fixed/

依赖：Python 3.6+，仅用标准库（zlib / struct / pathlib）
"""

import sys
import zlib
import struct
import shutil
import argparse
from pathlib import Path


# ── PNG chunk 工具 ────────────────────────────────────────────────────────────

def read_chunks(data: bytes):
    """逐块解析 PNG，返回 [(chunk_type, chunk_data), ...]"""
    assert data[:8] == b'\x89PNG\r\n\x1a\n', "不是 PNG 文件"
    offset = 8
    chunks = []
    while offset < len(data):
        length = struct.unpack('>I', data[offset:offset+4])[0]
        chunk_type = data[offset+4:offset+8]
        chunk_data = data[offset+8:offset+8+length]
        # crc = data[offset+8+length:offset+12+length]  # 暂不校验
        chunks.append((chunk_type, chunk_data))
        offset += 12 + length
    return chunks


def make_chunk(chunk_type: bytes, data: bytes) -> bytes:
    """生成一个合法的 PNG chunk（含长度和 CRC）"""
    c = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack('>I', len(data)) + chunk_type + data + struct.pack('>I', c)


PNG_SIG = b'\x89PNG\r\n\x1a\n'


# ── CgBI 检测 ─────────────────────────────────────────────────────────────────

def is_cgbi(data: bytes) -> bool:
    chunks = read_chunks(data)
    return any(ct == b'CgBI' for ct, _ in chunks)


# ── 核心转换 ──────────────────────────────────────────────────────────────────

def convert_cgbi(data: bytes) -> bytes:
    chunks = read_chunks(data)

    # 1. 解析 IHDR 拿到宽高
    ihdr_data = next(cd for ct, cd in chunks if ct == b'IHDR')
    width, height = struct.unpack('>II', ihdr_data[:8])
    bit_depth   = ihdr_data[8]
    color_type  = ihdr_data[9]   # 6 = RGBA

    # 2. 拼接所有 IDAT 原始 deflate 数据
    raw_deflate = b''.join(cd for ct, cd in chunks if ct == b'IDAT')

    # 3. 用原始 deflate 解压（wbits=-15 表示无 zlib 头）
    try:
        raw_pixels = zlib.decompress(raw_deflate, -15)
    except zlib.error as e:
        # 部分文件其实保留了 zlib 头，兜底尝试
        raw_pixels = zlib.decompress(raw_deflate)

    # 4. BGRA → RGBA，同时 un-premultiply alpha
    bytes_per_pixel = 4  # 仅处理 RGBA / BGRA
    row_size = 1 + width * bytes_per_pixel  # 1 byte filter + pixels
    out_rows = bytearray()

    for y in range(height):
        row_start = y * row_size
        filter_byte = raw_pixels[row_start]
        out_rows.append(filter_byte)
        for x in range(width):
            px_start = row_start + 1 + x * bytes_per_pixel
            b, g, r, a = raw_pixels[px_start:px_start+4]
            # un-premultiply
            if a != 0:
                r = min(255, (r * 255 + a // 2) // a)
                g = min(255, (g * 255 + a // 2) // a)
                b = min(255, (b * 255 + a // 2) // a)
            out_rows += bytes([r, g, b, a])

    # 5. 重新压缩为标准 zlib
    compressed = zlib.compress(bytes(out_rows), 9)

    # 6. 重组 PNG（跳过 CgBI chunk，重建 IDAT）
    new_chunks = []
    for ct, cd in chunks:
        if ct == b'CgBI':
            continue          # 删除私有 chunk
        elif ct == b'IDAT':
            continue          # 旧数据全部跳过
        elif ct == b'IEND':
            new_chunks.append(make_chunk(b'IDAT', compressed))
            new_chunks.append(make_chunk(b'IEND', b''))
        else:
            new_chunks.append(make_chunk(ct, cd))

    return PNG_SIG + b''.join(new_chunks)


# ── 文件处理 ──────────────────────────────────────────────────────────────────

def process_file(src: Path, dst: Path):
    data = src.read_bytes()
    try:
        if not data[:8] == PNG_SIG:
            print(f"  [跳过] {src.name}  ← 不是 PNG")
            return
        if not is_cgbi(data):
            # 不是 CgBI，直接复制
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"  [复制] {src.name}  ← 标准 PNG，无需转换")
            return
        fixed = convert_cgbi(data)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(fixed)
        print(f"  [转换] {src.name}  →  {dst}")
    except Exception as e:
        print(f"  [错误] {src.name}: {e}")


def main():
    parser = argparse.ArgumentParser(description="CgBI iOS PNG → 标准 PNG 转换器")
    parser.add_argument('input', help='输入文件或文件夹路径')
    parser.add_argument('--out', default=None,
                        help='输出目录（默认：在原文件旁生成 _fixed 后缀）')
    args = parser.parse_args()

    src_path = Path(args.input)

    if src_path.is_file():
        if args.out:
            out_dir = Path(args.out)
            dst = out_dir / src_path.name
        else:
            dst = src_path.with_stem(src_path.stem + '_fixed')
        process_file(src_path, dst)

    elif src_path.is_dir():
        out_dir = Path(args.out) if args.out else src_path.parent / (src_path.name + '_fixed')
        png_files = list(src_path.rglob('*.png'))
        print(f"找到 {len(png_files)} 个 PNG 文件，输出到: {out_dir}\n")
        for f in png_files:
            rel = f.relative_to(src_path)
            dst = out_dir / rel
            process_file(f, dst)
        print(f"\n完成！共处理 {len(png_files)} 个文件。")
    else:
        print(f"路径不存在: {src_path}")
        sys.exit(1)


if __name__ == '__main__':
    main()