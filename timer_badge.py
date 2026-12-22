"""Anneau du minuteur avec contours lissés, sans bibliothèque supplémentaire."""
import base64
import math
import struct
import zlib


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))


def _coverage(distance):
    return max(0.0, min(1.0, distance))


def badge_png(progress):
    """Crée un PNG RGBA. La progression va de 0 à 720."""
    size = 44
    center = size / 2
    end = max(0, min(720, progress)) * math.tau / 720
    radius = 15.5
    end_x, end_y = radius * math.sin(end), -radius * math.cos(end)
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            dx, dy = x + .5 - center, y + .5 - center
            distance = math.hypot(dx, dy)
            alpha = _coverage(21.5 - distance)
            if not alpha:
                rows.extend((0, 0, 0, 0))
                continue
            edge = _coverage(distance - 19.8)
            red = green = blue = 39 * edge
            track = _coverage(1.7 - abs(distance - radius))
            red = red * (1-track) + 74 * track
            green = green * (1-track) + 50 * track
            blue = blue * (1-track) + 20 * track
            if end:
                angle = math.atan2(dx, -dy) % math.tau
                if angle <= end:
                    arc_distance = abs(distance - radius)
                else:
                    arc_distance = min(math.hypot(dx, dy + radius),
                                       math.hypot(dx - end_x, dy - end_y))
                arc = _coverage(1.7 - arc_distance)
                red = red * (1-arc) + 255 * arc
                green = green * (1-arc) + 159 * arc
                blue = blue * (1-arc) + 10 * arc
            rows.extend((round(red), round(green), round(blue), round(255 * alpha)))
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) +
           _chunk(b"IDAT", zlib.compress(bytes(rows))) + _chunk(b"IEND", b""))
    return base64.b64encode(png)
