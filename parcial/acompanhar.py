"""Confere as entradas completas de um ZIP local, mesmo sem o diretório central."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import zlib

LOCAL = b"PK\x03\x04"
CENTRAL = b"PK\x01\x02"
DESCRITOR = b"PK\x07\x08"
CABECALHO = struct.Struct("<4s5H3I2H")
BLOCO = 1 << 20
LIMITE = 100 << 30
MAX32 = 0xFFFFFFFF


def tamanhos(extra, bruto, compactado):
    """Resolve os campos ZIP64 de um cabeçalho com tamanhos já conhecidos."""
    if MAX32 not in (bruto, compactado):
        return bruto, compactado
    while len(extra) >= 4:
        tipo, n = struct.unpack_from("<HH", extra)
        if len(extra) < n + 4:
            break
        if tipo == 1:
            bloco = extra[4 : 4 + n]
            if len(bloco) < 8 * (bruto == MAX32) + 8 * (compactado == MAX32):
                break
            if bruto == MAX32:
                bruto = struct.unpack_from("<Q", bloco)[0]
                bloco = bloco[8:]
            if compactado == MAX32:
                compactado = struct.unpack_from("<Q", bloco)[0]
            return bruto, compactado
        extra = extra[4 + n :]
    raise ValueError("Tamanhos ZIP64 ausentes")


def descritor(f, inicio, fim):
    """Só aceita o descritor assinado alinhado com o cabeçalho seguinte."""
    pos = inicio
    while pos + 20 <= fim:
        f.seek(pos)
        dados = f.read(min(BLOCO + 27, fim - pos))
        i = dados.find(DESCRITOR)
        while 0 <= i < BLOCO:
            for formato in ("<IQQ", "<III"):
                depois = i + 4 + struct.calcsize(formato)
                if dados[depois : depois + 4] not in (LOCAL, CENTRAL):
                    continue
                crc, comprimido, bruto = struct.unpack_from(formato, dados, i + 4)
                if inicio + comprimido == pos + i:
                    return crc, comprimido, bruto, pos + depois
            i = dados.find(DESCRITOR, i + 1)
        pos += BLOCO
    return None


def conferir(f, inicio, metodo, comprimido, bruto, esperado):
    """Lê o conteúdo em blocos, sem descompactá-lo para o disco."""
    if bruto > LIMITE or metodo == 0 and comprimido != bruto:
        raise ValueError("Tamanho inválido ou acima do limite")
    f.seek(inicio)
    restante = comprimido
    dec = zlib.decompressobj(-15) if metodo == 8 else None
    sha = hashlib.sha256()
    total = crc = 0
    while restante:
        entrada = f.read(min(BLOCO, restante))
        if not entrada:
            raise ValueError("Origem truncada durante a leitura")
        restante -= len(entrada)
        while entrada:
            dados = dec.decompress(entrada, BLOCO) if dec else entrada
            entrada = dec.unconsumed_tail if dec else b""
            if dec and dec.unused_data:
                raise ValueError("Bytes extras depois de Deflate")
            total += len(dados)
            if total > bruto:
                raise ValueError("Conteúdo maior que o tamanho declarado")
            sha.update(dados)
            crc = zlib.crc32(dados, crc)
    if total != bruto or crc != esperado or dec and not dec.eof:
        raise ValueError("Falha no CRC, no tamanho ou no fim do fluxo Deflate")
    return sha.hexdigest()


def entradas(caminho):
    """Lê uma vez até o tamanho observado na abertura, ignorando o final incompleto."""
    if caminho.is_symlink() or not caminho.is_file():
        raise ValueError("Informe um arquivo regular")
    with caminho.open("rb") as f:
        origem = os.fstat(f.fileno())
        fim = origem.st_size
        if not stat.S_ISREG(origem.st_mode):
            raise ValueError("Origem inválida")
        pos = 0
        while pos + CABECALHO.size <= fim:
            f.seek(pos)
            assinatura, _, flags, metodo, _, _, crc, comprimido, bruto, n, m = (
                CABECALHO.unpack(f.read(CABECALHO.size))
            )
            if assinatura in (CENTRAL, b"PK\x05\x06"):
                return
            if assinatura != LOCAL or flags & 1 or metodo not in (0, 8) or not n:
                raise ValueError(f"Cabeçalho não suportado na posição {pos}")
            inicio = pos + CABECALHO.size + n + m
            if inicio > fim:
                return
            nome = f.read(n).decode("utf-8" if flags & 0x800 else "cp437")
            extra = f.read(m)
            if flags & 8:
                info = descritor(f, inicio, fim)
                if info is None:
                    return
                crc, comprimido, bruto, proximo = info
            else:
                bruto, comprimido = tamanhos(extra, bruto, comprimido)
                proximo = inicio + comprimido
                if proximo > fim:
                    return
            sha = conferir(f, inicio, metodo, comprimido, bruto, crc)
            agora = caminho.stat()
            if (
                (origem.st_dev, origem.st_ino) != (agora.st_dev, agora.st_ino)
                or agora.st_size < fim
                or caminho.is_symlink()
            ):
                raise ValueError("Origem substituída ou encurtada")
            if not nome.endswith("/"):
                yield dict(
                    member=nome,
                    method=metodo,
                    start=inicio,
                    bytes=bruto,
                    compressed=comprimido,
                    crc32=f"{crc:08x}",
                    sha256=sha,
                )
            pos = proximo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", type=Path)
    args = parser.parse_args()
    try:
        for item in entradas(args.arquivo):
            print(json.dumps(item, ensure_ascii=False), flush=True)
    except (OSError, ValueError, struct.error, zlib.error) as erro:
        parser.exit(1, f"Falha na conferência: {erro}\n")


if __name__ == "__main__":
    main()
