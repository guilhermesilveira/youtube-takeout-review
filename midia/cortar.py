"""Divide MP4 sem recodificar e compara os pacotes de cada trilha."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

from mp4 import camera_source, readmoov, require, restore, verify_headers

FIELDS = (
    "codec_name", "codec_type", "codec_tag_string", "profile", "width", "height",
    "sample_aspect_ratio", "channels", "sample_rate", "channel_layout", "pix_fmt",
    "color_range", "color_space", "color_transfer", "color_primaries", "extradata_hash",
)


def probe(path):
    cmd = ["ffprobe", "-v", "error", "-show_entries",
           "format=duration:stream=" + ",".join(FIELDS) + ":stream_side_data",
           "-show_data_hash", "sha256", "-of", "json", str(path)]
    meta = json.loads(subprocess.check_output(cmd))
    seconds = float(meta["format"]["duration"])
    require(math.isfinite(seconds) and seconds > 0, "Duração inválida")
    return seconds, meta["streams"]


def hashes(files, tracks):
    """Acumula os SHA-256 em ordem por trilha, sem carregar os vídeos na memória."""
    digests = [hashlib.sha256() for _ in tracks]
    counts = [0 for _ in tracks]
    for path in files:
        cmd = ["ffprobe", "-v", "error", "-show_packets", "-show_data_hash", "sha256",
               "-show_entries", "packet=stream_index,data_hash", "-of", "compact=p=0:nk=0",
               str(path)]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            stream = None
            for line in proc.stdout:
                if b"stream_index=" in line:
                    require(stream is None, "Pacote sem hash")
                    stream = int(line.split(b"stream_index=")[1].split(b"|")[0])
                if b"data_hash=SHA256:" in line:
                    digest = line.split(b"data_hash=SHA256:")[1].strip().split(b"|")[0]
                    require(stream is not None and 0 <= stream < len(tracks)
                            and re.fullmatch(b"[0-9a-f]{64}", digest), "Pacote inválido")
                    counts[stream] += 1
                    digests[stream].update(digest)
                    stream = None
            require(proc.wait() == 0 and stream is None, "Leitura incompleta dos pacotes")
    require(all(counts), "Trilha vazia")
    return [dict(tipo=t["codec_type"], pacotes=n, sha256Sequencia=h.hexdigest())
            for t, n, h in zip(tracks, counts, digests)]


def decode(path, duration, has_audio):
    for start in (0, duration / 2, max(0, duration - 1)):
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2",
               "-ss", str(start), "-i", str(path), "-t", "0.5", "-map", "0:v:0",
               "-map", "0:a:0?", "-vf", "scale=192:-2", "-threads", "2",
               "-f", "framemd5", "pipe:1"]
        output = subprocess.check_output(cmd)
        for track in range(2 if has_audio else 1):
            require(any(line.startswith(f"{track},".encode()) for line in output.splitlines()),
                    f"Amostra sem dados na trilha {track} perto de {start:.3f}s")


def verify(source, pieces):
    duration, tracks = probe(source)
    require(sum(t["codec_type"] == "video" for t in tracks) == 1, "Esperada uma trilha de vídeo")
    _, original = readmoov(source)
    times = []
    for piece in pieces:
        sec, current = probe(piece)
        require(len(current) == len(tracks), "Quantidade de trilhas alterada")
        for before, after in zip(tracks, current):
            for key in (*FIELDS, "side_data_list"):
                require(before.get(key) == after.get(key), f"Campo alterado na trilha {key}")
        verify_headers(original, readmoov(piece)[1])
        decode(piece, sec, any(t["codec_type"] == "audio" for t in tracks))
        times.append(sec)
    delta = math.fsum(times) - duration
    require(abs(delta) < 0.25, f"Diferença de duração de {delta:.3f}s")
    reference = hashes([source], tracks)
    require(reference == hashes(pieces, tracks), "Os pacotes das partes diferem do original")
    return dict(duracao=duration, segundosPorParte=times, diferencaSegundos=delta, trilhas=reference)


def split(source, destination, count):
    require(2 <= count <= 999, "Escolha entre 2 e 999 partes")
    require(not destination.exists() and not destination.is_symlink(), "Destino já existe")
    duration, _ = probe(source)
    times = ",".join(f"{duration * i / count:.6f}" for i in range(1, count))
    offset, original = readmoov(source)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        adapted = camera_source(source, tmp, offset, original)
        work = Path(tmp)
        # Sem esse ajuste, as listas de edição podem ocultar pacotes CAMM no corte.
        options = (["-segment_format_options", "avoid_negative_ts=make_non_negative"]
                   if adapted != source else [])
        cmd = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror", "-i", str(adapted),
               "-map", "0", "-c", "copy", "-map_metadata", "0", "-f", "segment",
               "-segment_format", "mp4", *options, "-segment_times", times, "-segment_start_number", "1",
               "-reset_timestamps", "1", "parte-%03d.mp4"]
        subprocess.run(cmd, cwd=work, check=True)
        pieces = sorted(work.glob("parte-*.mp4"))
        require(len(pieces) == count, "Faltaram quadros-chave para os cortes solicitados")
        for piece in pieces:
            restore(piece, original)
        result = verify(source, pieces)
        destination.mkdir(mode=0o700)
        for piece in pieces:
            os.link(piece, destination / piece.name)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    cut = commands.add_parser("dividir")
    cut.add_argument("original", type=Path)
    cut.add_argument("destino", type=Path)
    cut.add_argument("--partes", type=int, default=2)
    check = commands.add_parser("conferir")
    check.add_argument("original", type=Path)
    check.add_argument("segmentos", nargs="+", type=Path)
    args = parser.parse_args()
    source = args.original.resolve(strict=True)
    require(source.is_file(), "Especifique um arquivo MP4 local")
    if args.command == "dividir":
        require(
            not args.destino.resolve().is_relative_to(Path(__file__).resolve().parents[1]),
            "Escolha um destino fora do repositório",
        )
        result = split(source, args.destino.absolute(), args.partes)
    else:
        pieces = [p.resolve(strict=True) for p in args.segmentos]
        require(all(p.is_file() for p in pieces), "Especifique arquivos MP4 locais")
        result = verify(source, pieces)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Falha na conferência ou no corte. {exc}") from exc
