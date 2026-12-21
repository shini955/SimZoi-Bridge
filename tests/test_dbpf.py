import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from dbpf import clips, read_clip, name_map, CLIP


def package(resources):
    header = bytearray(96)
    struct.pack_into("<4sII", header, 0, b"DBPF", 2, 1)
    payload, entries = bytearray(), bytearray()
    for typ, instance, data in resources:
        packed = zlib.compress(data)
        entries.extend(struct.pack("<IIIIIIIHH", typ, 0, instance >> 32,
                                   instance & 0xffffffff, 96 + len(payload),
                                   len(packed) | 0x80000000, len(data), 0x5a42, 1))
        payload.extend(packed)
    index = struct.pack("<I", 0) + entries
    struct.pack_into("<III", header, 36, len(resources), 0, len(index))
    struct.pack_into("<Q", header, 64, 96 + len(payload))
    return header + payload + index


class PackageTests(unittest.TestCase):
    def test_clip_and_name_map(self):
        name = "Example_é"
        names = struct.pack("<IIQI", 1, 1, 123, len(name)) + name.encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.package"
            path.write_bytes(package([(0x0166038C, 0, names), (CLIP, 123, b"clip data")]))
            self.assertEqual(len(clips(path)), 1)
            self.assertEqual(read_clip(path, 0), b"clip data")
            self.assertEqual(name_map(path)[123], name)


if __name__ == "__main__":
    unittest.main()
