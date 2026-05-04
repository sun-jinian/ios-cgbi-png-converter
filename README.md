# iOS CgBI PNG Converter

A Python tool for converting iOS-specific CgBI PNG files into standard PNG files.

PNG files extracted from old iOS apps or IPA packages may not be standard PNG files. Apple’s iOS build process can modify PNG assets during packaging, which may cause them to fail to open in Photoshop, GIMP, browsers, image viewers, or other normal PNG tools.

This script restores iOS CgBI PNG files back into standard PNG format.

---

## Features

- Detects iOS CgBI PNG files automatically
- Removes the private `CgBI` chunk
- Decompresses raw deflate image data
- Converts BGRA pixel order back to standard RGBA
- Handles premultiplied alpha correction
- Rebuilds valid PNG chunks with correct CRC values
- Supports converting a single PNG file
- Supports converting an entire folder recursively
- Preserves folder structure when converting directories
- Copies standard PNG files without modifying them
- Skips non-PNG files
- Uses only Python standard library
- No external dependencies required

---

## Background

Some PNG files inside iOS app bundles are processed by Apple’s tools and are no longer fully standard PNG files.

iOS CgBI PNG files may differ from normal PNG files in several ways:

1. A private `CgBI` chunk is inserted into the PNG.
2. Pixel channels may be stored as BGRA instead of RGBA.
3. Image data may use raw deflate instead of normal zlib-compressed PNG data.
4. Alpha values may be premultiplied.

Because of these changes, extracted images may appear broken, unreadable, or have incorrect colors/transparency on non-iOS tools.

This converter attempts to reverse those changes and output a normal PNG file.

---

## Requirements

Python 3.6 or newer.

No third-party packages are required.

The script only uses Python standard library modules:

- `zlib`
- `struct`
- `shutil`
- `argparse`
- `pathlib`

---

## Installation

Clone the repository:

git clone https://github.com/YOUR_USERNAME/ios-cgbi-png-converter.git
cd ios-cgbi-png-converter


## USAGE

The script can convert either a single PNG file or an entire folder.

### Basic syntax

python format.py <input_path> [--out <output_directory>]

<input_path> can be:
A single PNG file
A folder containing PNG files
