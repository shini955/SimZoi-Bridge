"""Leitura de recursos CLIP de pacotes DBPF do The Sims 4."""
import struct
import zlib

CLIP = 0x6B20C4F3

def clip_name(data):
    start = data.find(b"_pilC3S_")
    if start < 0 or start + 48 > len(data):
        return None
    if struct.unpack_from("<I", data, start+8)[0] != 2:
        return None
    offset = struct.unpack_from("<I", data, start+40)[0]
    if not offset or start+offset >= len(data):
        return None
    end = data.find(b"\0", start+offset, start+offset+1024)
    if end < 0:
        return None
    return data[start+offset:end].decode("ascii", errors="replace").strip() or None

def clips(path, include_data=False, types=(CLIP,)):
    with open(path, "rb") as f:
        header = f.read(96)
        if len(header) < 64 or header[:4] != b"DBPF" or struct.unpack_from("<I", header, 4)[0] != 2:
            raise ValueError("Arquivo DBPF versão 2 esperado.")
        count, short, size = struct.unpack_from("<III", header, 36)
        offset = short or struct.unpack_from("<Q", header, 64)[0]
        f.seek(offset)
        index = f.read(size)
        pos = 0
        def read(fmt):
            nonlocal pos
            value = struct.unpack_from(fmt, index, pos)
            pos += struct.calcsize(fmt)
            return value
        flags, = read("<I")
        if flags & ~7:
            raise ValueError("Flags de índice desconhecidas.")
        constants = {bit: read("<I")[0] for bit in (1, 2, 4) if flags & bit}
        results = []
        for _ in range(count):
            typ, group, high = (constants[bit] if bit in constants else read("<I")[0] for bit in (1, 2, 4))
            low, start, packed, unpacked = read("<IIII")
            extended = bool(packed & 0x80000000)
            packed &= 0x7fffffff
            compression = read("<HH")[0] if extended else 0
            if typ not in types or compression == 0xffe0:
                continue
            entry = {"type": typ, "instance": f"{high:08X}{low:08X}", "group": f"{group:08X}",
                     "compression": compression, "offset": start, "size": packed, "unpacked": unpacked}
            if include_data:
                f.seek(start)
                data = f.read(packed)
                if compression == 0x5a42:
                    data = zlib.decompress(data)
                elif compression != 0:
                    raise ValueError(f"Compressão CLIP não suportada: {compression:04X}")
                if len(data) != unpacked:
                    raise ValueError("Tamanho de recurso CLIP inválido.")
                entry["data"] = data
            results.append(entry)
        return results

def read_clip(path, index):
    entries = clips(path)
    if index < 0 or index >= len(entries):
        raise ValueError("Índice de CLIP inexistente.")
    return read_entry(path, entries[index])

def read_entry(path, entry):
    with open(path, "rb") as f:
        f.seek(entry["offset"])
        data = f.read(entry["size"])
    if entry["compression"] == 0x5a42:
        data = zlib.decompress(data)
    elif entry["compression"] != 0:
        raise ValueError(f"Compressão CLIP não suportada: {entry['compression']:04X}")
    if len(data) != entry["unpacked"]:
        raise ValueError("Tamanho de recurso CLIP inválido.")
    return data

def name_map(path):
    import codecs
    for entry in clips(path, types=(0x0166038C,)):
        if entry["group"] != "00000000" or entry["instance"] != "0000000000000000":
            continue
        data = read_entry(path, entry)
        version, count = struct.unpack_from("<II", data)
        if version != 1 or count > 1000000:
            return {}
        pos, names = 8, {}
        for _ in range(count):
            key, length = struct.unpack_from("<QI", data, pos)
            pos += 12
            if length > 65536:
                raise ValueError("NameMap inválido.")
            decoder = codecs.getincrementaldecoder("utf-8")()
            text, units = "", 0
            while units < length:
                if pos >= len(data):
                    raise ValueError("NameMap incompleto.")
                part = decoder.decode(data[pos:pos+1])
                pos += 1
                text += part
                units += len(part.encode("utf-16-le")) // 2
            names[key] = text
        return names
    return {}
