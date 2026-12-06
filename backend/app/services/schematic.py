"""
Convert a structure dict (as produced by ``Scene.to_structure()``) into a
Sponge Schematic v2 (``.schem``) file, readable by WorldEdit / FAWE / Litematica.

Implemented with a minimal NBT writer so no extra dependency is needed.
"""

from __future__ import annotations

import gzip
import io
import struct
from typing import Any

# Minecraft Java 1.20.1. WorldEdit upgrades older data versions automatically.
DATA_VERSION = 3465

AIR = "minecraft:air"

_TAG_BYTE = 1
_TAG_SHORT = 2
_TAG_INT = 3
_TAG_BYTE_ARRAY = 7
_TAG_STRING = 8
_TAG_LIST = 9
_TAG_COMPOUND = 10
_TAG_INT_ARRAY = 11


class _NBTWriter:
    def __init__(self) -> None:
        self.buf = io.BytesIO()

    def _w(self, fmt: str, *values: Any) -> None:
        self.buf.write(struct.pack(">" + fmt, *values))

    def _str(self, s: str) -> None:
        data = s.encode("utf-8")
        self._w("H", len(data))
        self.buf.write(data)

    def _header(self, tag: int, name: str) -> None:
        self._w("b", tag)
        self._str(name)

    def begin_compound(self, name: str) -> None:
        self._header(_TAG_COMPOUND, name)

    def end_compound(self) -> None:
        self._w("b", 0)

    def short(self, name: str, value: int) -> None:
        self._header(_TAG_SHORT, name)
        self._w("h", value)

    def int(self, name: str, value: int) -> None:
        self._header(_TAG_INT, name)
        self._w("i", value)

    def byte_array(self, name: str, data: bytes) -> None:
        self._header(_TAG_BYTE_ARRAY, name)
        self._w("i", len(data))
        self.buf.write(data)

    def int_array(self, name: str, values: list[int]) -> None:
        self._header(_TAG_INT_ARRAY, name)
        self._w("i", len(values))
        for v in values:
            self._w("i", v)

    def string(self, name: str, value: str) -> None:
        self._header(_TAG_STRING, name)
        self._str(value)

    def empty_compound_list(self, name: str) -> None:
        self._header(_TAG_LIST, name)
        self._w("b", _TAG_COMPOUND)
        self._w("i", 0)


def _block_state(block_type: str, properties: dict[str, Any] | None) -> str:
    if not properties:
        return block_type
    parts = []
    for key in sorted(properties):
        value = properties[key]
        if isinstance(value, bool):
            value = "true" if value else "false"
        parts.append(f"{key}={value}")
    return f"{block_type}[{','.join(parts)}]"


def _varint(value: int, out: bytearray) -> None:
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return


def structure_to_schem(structure: dict[str, Any]) -> bytes:
    """Return gzip-compressed Sponge Schematic v2 bytes for a structure dict."""
    blocks = structure.get("blocks") or []

    # Expand cuboids into individual voxels. Same rules as the frontend
    # renderer: ``end`` is exclusive, ``fill: False`` means hollow shell,
    # and later blocks overwrite earlier ones.
    voxels: dict[tuple[int, int, int], str] = {}
    for b in blocks:
        sx, sy, sz = (int(v) for v in b["start"])
        ex, ey, ez = (int(v) for v in b["end"])
        state = _block_state(b["type"], b.get("properties"))
        fill = b.get("fill", True)
        for x in range(sx, ex):
            for y in range(sy, ey):
                for z in range(sz, ez):
                    if (
                        fill
                        or x in (sx, ex - 1)
                        or y in (sy, ey - 1)
                        or z in (sz, ez - 1)
                    ):
                        voxels[(x, y, z)] = state

    # Drop anything outside non-negative space (structures are normalized to
    # start at 0, but be defensive) and size the box to fit every voxel.
    voxels = {p: s for p, s in voxels.items() if min(p) >= 0}
    width = max([int(structure.get("width") or 0)] + [p[0] + 1 for p in voxels]) or 1
    height = max([int(structure.get("height") or 0)] + [p[1] + 1 for p in voxels]) or 1
    length = max([int(structure.get("depth") or 0)] + [p[2] + 1 for p in voxels]) or 1
    if max(width, height, length) > 32767:
        raise ValueError("Structure is too large for a .schem file")

    palette: dict[str, int] = {AIR: 0}
    indices = [0] * (width * height * length)
    for (x, y, z), state in voxels.items():
        idx = palette.setdefault(state, len(palette))
        indices[x + z * width + y * width * length] = idx

    block_data = bytearray()
    for idx in indices:
        _varint(idx, block_data)

    w = _NBTWriter()
    w.begin_compound("Schematic")
    w.int("Version", 2)
    w.int("DataVersion", DATA_VERSION)
    w.begin_compound("Metadata")
    w.string("Generator", "MinecraftLM")
    w.end_compound()
    w.short("Width", width)
    w.short("Height", height)
    w.short("Length", length)
    w.int_array("Offset", [0, 0, 0])
    w.int("PaletteMax", len(palette))
    w.begin_compound("Palette")
    for state, idx in palette.items():
        w.int(state, idx)
    w.end_compound()
    w.byte_array("BlockData", bytes(block_data))
    w.empty_compound_list("BlockEntities")
    w.end_compound()

    return gzip.compress(w.buf.getvalue())
