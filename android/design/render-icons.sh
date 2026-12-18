#!/bin/sh
# Renders launcher PNGs (Android 7.x fallback) and the 512x512 Google Play icon from icon.svg.
# Needs rsvg-convert (macOS: brew install librsvg). Run from anywhere: sh android/design/render-icons.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
res="$here/../app/src/main/res"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

body=$(sed -e '1d' -e '$d' "$here/icon.svg")
# Adaptive icons show the centre 72dp of the 108dp grid; legacy icons use the same crop with their own mask.
printf '%s\n' "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"18 18 72 72\"><defs><clipPath id=\"m\"><rect x=\"18\" y=\"18\" width=\"72\" height=\"72\" rx=\"16\"/></clipPath></defs><g clip-path=\"url(#m)\">$body</g></svg>" > "$tmp/square.svg"
printf '%s\n' "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"18 18 72 72\"><defs><clipPath id=\"m\"><circle cx=\"54\" cy=\"54\" r=\"36\"/></clipPath></defs><g clip-path=\"url(#m)\">$body</g></svg>" > "$tmp/round.svg"
# Google Play applies its own mask, so the store icon is a full square.
printf '%s\n' "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"18 18 72 72\">$body</svg>" > "$tmp/play.svg"

for pair in mdpi:48 hdpi:72 xhdpi:96 xxhdpi:144 xxxhdpi:192; do
  density=${pair%%:*}
  size=${pair##*:}
  mkdir -p "$res/mipmap-$density"
  rsvg-convert -w "$size" -h "$size" "$tmp/square.svg" -o "$res/mipmap-$density/ic_launcher.png"
  rsvg-convert -w "$size" -h "$size" "$tmp/round.svg" -o "$res/mipmap-$density/ic_launcher_round.png"
done
mkdir -p "$here/../play-store"
rsvg-convert -w 512 -h 512 "$tmp/play.svg" -o "$here/../play-store/icon-512.png"
# Play Console requires a 32-bit PNG; rsvg-convert drops the alpha channel for fully opaque images.
python3 - "$here/../play-store/icon-512.png" <<'PY'
import struct, sys, zlib
path = sys.argv[1]
data = open(path, 'rb').read()
chunks, pos = [], 8
while pos < len(data):
    length, kind = struct.unpack('>I4s', data[pos:pos + 8])
    chunks.append((kind, data[pos + 8:pos + 8 + length]))
    pos += 12 + length
width, height, depth, color = struct.unpack('>IIBB', chunks[0][1][:10])
if color == 6:
    sys.exit(0)
assert depth == 8 and color == 2, 'expected 8-bit RGB'
raw = zlib.decompress(b''.join(body for kind, body in chunks if kind == b'IDAT'))
stride, rows, prev = width * 3, [], bytearray(width * 3)
for y in range(height):
    kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
    for i in range(stride):
        a = line[i - 3] if i >= 3 else 0
        b = prev[i]
        c = prev[i - 3] if i >= 3 else 0
        if kind == 1: line[i] = (line[i] + a) & 255
        elif kind == 2: line[i] = (line[i] + b) & 255
        elif kind == 3: line[i] = (line[i] + (a + b) // 2) & 255
        elif kind == 4:
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
    rows.append(b'\0' + b''.join(bytes(line[x:x + 3]) + b'\xff' for x in range(0, stride, 3)))
    prev = line
def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
header = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(b''.join(rows), 9)) + chunk(b'IEND', b''))
PY
echo "Rendered launcher PNGs and play-store/icon-512.png"
