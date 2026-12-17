"""Amostras de áudio locais para identificar vídeos com nomes pouco informativos."""

import json
import os
from pathlib import Path
import subprocess
import argparse


def amostras(caminho, modelo):
    from faster_whisper import WhisperModel
    import numpy as np

    m = WhisperModel(
        str(modelo),
        device="cpu",
        compute_type="int8",
        cpu_threads=5,
        local_files_only=True,
    )
    dur = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-protocol_whitelist",
                "file",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(caminho),
            ]
        )
    )
    for seek in sorted({0, max(int(dur * 0.45) - 20, 0), max(int(dur) - 65, 0)}):
        data = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-protocol_whitelist",
                "file",
                "-v",
                "error",
                "-ss",
                str(seek),
                "-i",
                str(caminho),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-t",
                "35",
                "-f",
                "s16le",
                "pipe:1",
            ]
        )
        if len(data) < 16000:
            continue
        seg, info = m.transcribe(
            np.frombuffer(data, dtype="<i2").astype("float32") / 32768,
            beam_size=2,
            condition_on_previous_text=False,
            vad_filter=True,
            word_timestamps=False,
        )
        for s in seg:
            if s.avg_logprob > -0.85 and s.no_speech_prob < 0.5:
                yield dict(
                    t=round(s.start + seek, 1),
                    lang=info.language,
                    text=s.text.strip(),
                    p=round(s.avg_logprob, 3),
                )


if __name__ == "__main__":
    os.umask(0o077)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument("--modelo", type=Path, required=True)
    args = ap.parse_args()
    if not args.video.is_file() or not args.modelo.is_dir():
        ap.error("Informe um vídeo e uma pasta de modelo local.")
    print(
        json.dumps(
            list(amostras(args.video.resolve(), args.modelo.resolve())),
            ensure_ascii=False,
        )
    )
