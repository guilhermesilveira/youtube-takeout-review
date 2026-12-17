"""Conserva os descritores esféricos e os dados da câmera em cortes MP4."""

import os
import struct
from pathlib import Path
from shutil import copyfileobj


STSD = (b"mdia", b"minf", b"stbl", b"stsd")
HANDLER = (b"mdia", b"hdlr")


def require(value, message):
    if not value:
        raise ValueError(message)


def atoms(buf):
    pos = 0
    while pos < len(buf):
        size, kind = struct.unpack_from(">I4s", buf, pos)
        require(8 <= size <= len(buf) - pos, "Átomo MP4 inválido ou não suportado")
        yield kind, buf[pos:pos + size]
        pos += size


def children(atom, key):
    return [a for k, a in atoms(atom[8:]) if k == key]


def get(atom, keys):
    for key in keys:
        fields = children(atom, key)
        require(len(fields) == 1, f"Campo ausente ou repetido {key!r}")
        atom = fields[0]
    return atom


def build(atom, replacements, append=b""):
    body = b"".join(replacements.get(a, a) for _, a in atoms(atom[8:])) + append
    return struct.pack(">I", len(body) + 8) + atom[4:8] + body


def change(atom, keys, replacement):
    if not keys:
        return replacement
    child = get(atom, keys[:1])
    return build(atom, {child: change(child, keys[1:], replacement)})


def readmoov(path):
    """Lê apenas os metadados. Aceita mdat de 64 bits e moov antes do mdat."""
    with path.open("rb") as file:
        size = file.seek(0, 2)
        file.seek(0)
        while file.tell() < size:
            pos = file.tell()
            length, kind = struct.unpack(">I4s", file.read(8))
            if length == 1:
                length = struct.unpack(">Q", file.read(8))[0]
            require(file.tell() - pos <= length <= size - pos, "Cabeçalho MP4 inválido")
            if kind == b"moov":
                require(length <= 128 * 1024**2, "Metadados MP4 muito grandes")
                file.seek(pos)
                moov = file.read(length)
                require(struct.unpack_from(">I", moov)[0] == length, "moov estendido")
                require(not children(moov, b"mvex"), "MP4 fragmentado não suportado")
                return pos, moov
            file.seek(pos + length)
    raise ValueError("MP4 sem átomo moov")


def spherical(track):
    return [atom for atom in children(track, b"uuid") if b"GSpherical" in atom]


def camera_source(source, folder, offset, moov):
    """Adapta o identificador CAMM numa cópia temporária para o multiplexador."""
    replacements = {}
    for track in children(moov, b"trak"):
        desc = get(track, STSD)
        if desc[20:24] != b"camm":
            continue
        handler = get(track, HANDLER)
        require(handler[16:20] in (b"camm", b"meta"), "Formato CAMM não reconhecido")
        modified = change(track, STSD, desc[:20] + b"gpmd" + desc[24:])
        if handler[16:20] == b"camm":
            modified = change(modified, HANDLER, handler[:16] + b"gpmd" + handler[20:])
        replacements[track] = modified
    if not replacements:
        return source
    converted = build(moov, replacements)
    require(len(converted) == len(moov), "Tamanho do cabeçalho alterado")
    dest = Path(folder) / "camera.mp4"
    with source.open("rb") as src, dest.open("xb") as out:
        copyfileobj(src, out, length=2**20)
        out.seek(offset)
        out.write(converted)
    return dest


def restore(piece, original):
    """Edita apenas as partes novas com o moov no fim, sem deslocar o mdat."""
    offset, moov = readmoov(piece)
    require(offset + len(moov) == piece.stat().st_size, "moov fora do fim do segmento")
    replacements = {}
    for src, dst in zip(children(original, b"trak"), children(moov, b"trak"), strict=True):
        desc, current = get(src, STSD), get(dst, STSD)
        require(desc[12:16] == current[12:16] == struct.pack(">I", 1),
                "A trilha deve ter uma única descrição de amostra")
        camm = desc[20:24] == b"camm"
        require(desc[20:24] == current[20:24] or (camm and current[20:24] == b"gpmd"),
                "Formato ou ordem das trilhas alterados")
        updated = dst
        if camm or spherical(src) or b"sv3d" in desc or b"st3d" in desc:
            updated = change(updated, STSD, desc)
        if camm:
            updated = change(updated, HANDLER, get(src, HANDLER))
        if spherical(src) and not spherical(dst):
            updated = build(updated, {}, b"".join(spherical(src)))
        require(spherical(src) == spherical(updated), "Projeção esférica alterada")
        replacements[dst] = updated
    with piece.open("r+b") as file:
        file.seek(offset)
        file.write(build(moov, replacements))
        file.truncate()
        file.flush()
        os.fsync(file.fileno())


def verify_headers(original, piece):
    for src, dst in zip(children(original, b"trak"), children(piece, b"trak"), strict=True):
        require(spherical(src) == spherical(dst), "Metadados GSpherical divergentes")
        desc = get(src, STSD)
        if desc[20:24] == b"camm" or b"sv3d" in desc or b"st3d" in desc:
            require(desc == get(dst, STSD), "Descritor esférico ou da câmera divergente")
        if desc[20:24] == b"camm":
            require(get(src, HANDLER) == get(dst, HANDLER), "Dados CAMM divergentes")
