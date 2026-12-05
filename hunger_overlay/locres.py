import struct
import zlib

MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")


def source_hash(text):
    return zlib.crc32(text.encode("utf-32-le"))


class Reader:
    def __init__(self, data, start):
        self.data, self.pos, self.start = data, start, start

    def take(self, fmt):
        value = struct.unpack_from(fmt, self.data, self.pos)[0]
        self.pos += struct.calcsize(fmt)
        return value

    def text(self):
        size = self.take("<i")
        if size < 0:
            raw = self.data[self.pos : self.pos - 2 * size]
            self.pos -= 2 * size
            return raw.decode("utf-16-le").rstrip("\x00")
        raw = self.data[self.pos : self.pos + size]
        self.pos += size
        return raw.decode("latin-1").rstrip("\x00")


def table(data):
    start = data.find(MAGIC)
    if start < 0:
        return {}
    reader = Reader(data, start + len(MAGIC))
    version = reader.take("<B")
    offset = reader.take("<q")
    if version < 2:
        return {}
    reader.take("<I")
    entries = []
    for _ in range(reader.take("<I")):
        reader.take("<I")
        reader.text()
        for _ in range(reader.take("<I")):
            reader.take("<I")
            reader.text()
            entries.append((reader.take("<I"), reader.take("<i")))
    reader.pos = start + offset
    strings = []
    for _ in range(reader.take("<i")):
        strings.append(reader.text())
        reader.take("<i")
    found = {}
    for hashed, index in entries:
        if 0 <= index < len(strings):
            found.setdefault(hashed, strings[index])
    return found


def translate(text, found):
    for candidate in (text, text.strip()):
        if source_hash(candidate) in found:
            return found[source_hash(candidate)].strip()
    return None
