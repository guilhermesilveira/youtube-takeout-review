"""Leitura opcional de posições CAMM em vídeos MP4 sem extrair o vídeo do ZIP."""

from itertools import islice, repeat
from struct import unpack_from, iter_unpack

MAX_BOX = 64 << 20
MAX_CHUNK = 16 << 20


def u32(buf, offset=0):
    return unpack_from(">I", buf, offset)[0]


def boxes(data):
    start = 0
    while start + 8 <= len(data):
        size, kind = unpack_from(">I4s", data, start)
        header = 8
        if size == 1:
            size = unpack_from(">Q", data, start + 8)[0]
            header = 16
        elif size == 0:
            size = len(data) - start
        if not header <= size <= len(data) - start:
            raise ValueError("Bloco MP4 inválido.")
        yield kind, data[start + header : start + size]
        start += size


def chunks(track):
    media = dict(boxes(dict(boxes(track))[b"mdia"]))
    if media[b"hdlr"][8:12] != b"camm":
        return
    table = dict(boxes(dict(boxes(media[b"minf"]))[b"stbl"]))
    stsz = table[b"stsz"]
    default, total = unpack_from(">II", stsz, 4)
    if total > MAX_BOX // 4:
        raise ValueError("Tabela CAMM muito grande.")
    samples = (
        repeat(default, total)
        if default
        else (n for (n,) in iter_unpack(">I", stsz[12:]))
    )
    off = table[b"co64"] if b"co64" in table else table[b"stco"]
    offsets = iter_unpack(">Q" if b"co64" in table else ">I", off[8:])
    changes = {index: n for index, n, _ in iter_unpack(">III", table[b"stsc"][8:])}
    per, consumed = 0, 0
    for index, (position,) in enumerate(offsets, 1):
        per = changes.get(index, per)
        consumed += per
        if not per or consumed > total:
            raise ValueError("Índices CAMM inválidos.")
        size = sum(islice(samples, per))
        if not 0 < size <= MAX_CHUNK:
            raise ValueError("Tamanho CAMM inválido.")
        yield position, size


def gps(data):
    pos = 0
    while pos + 4 <= len(data):
        record = unpack_from("<H", data, pos + 2)[0]
        size = {0: 16, 1: 12, 2: 16, 3: 16, 4: 16, 5: 28, 6: 60, 7: 16}.get(record)
        if not size or pos + size > len(data):
            return
        if record in (5, 6):
            lat, lon = unpack_from("<dd", data, pos + (4 if record == 5 else 16))
            mode = 2 if record == 5 else unpack_from("<I", data, pos + 12)[0]
            if mode in (2, 3) and abs(lat) <= 90 and abs(lon) <= 180 and (lat or lon):
                return lat, lon
        pos += size


def scan(stream, length):
    """Procura a primeira posição válida, inclusive com o índice no fim do MP4."""
    while stream.tell() + 8 <= length:
        start = stream.tell()
        size, kind = unpack_from(">I4s", stream.read(8))
        if size == 1:
            size = unpack_from(">Q", stream.read(8))[0]
        elif size == 0:
            size = length - start
        end = start + size
        if not stream.tell() <= end <= length:
            raise ValueError("Índice MP4 inválido.")
        if kind != b"moov":
            stream.seek(end)
            continue
        if size > MAX_BOX:
            raise ValueError("Índice MP4 muito grande.")
        movie = stream.read(end - stream.tell())
        for name, content in boxes(movie):
            if name != b"trak":
                continue
            for offset, count in chunks(content):
                if offset + count > length:
                    raise ValueError("Amostra fora do vídeo.")
                stream.seek(offset)
                point = gps(stream.read(count))
                if point:
                    return {"first": [point]}
        break
    return {}
