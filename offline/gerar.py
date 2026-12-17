"""Gera um arquivo HTML local ou um pacote macOS a partir do inventário."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import zipfile
import struct
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from catalogo import Catalogo  # noqa: E402
from fields import fields  # noqa: E402
from tracks import scan  # noqa: E402

YOUTUBE = re.compile(r"[A-Za-z0-9_-]{11}")


def positive(n):
    if type(n) is not int or not 1 <= n < 2**31:
        raise ValueError(
            "O número da parte ou do item precisa ser um inteiro positivo."
        )
    return n


def item(row):
    n = positive(row["number"])
    title = row["title"]
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"Título inválido no item {n}.")
    id_ = row.get("id") or ""
    missing = bool(row.get("unmatched")) or not YOUTUBE.fullmatch(id_)
    photo = row.get("existing") or row.get("photos") or ""
    if photo and not photo.startswith("https://photos.google.com/"):
        raise ValueError(f"Link do Fotos inválido no item {n}.")
    filename = Path(row.get("filename") or row.get("member") or title).name
    size, duration = row.get("bytes") or 0, row.get("duration") or 0
    if type(size) is not int or size < 0 or not math.isfinite(duration) or duration < 0:
        raise ValueError(f"Tamanho ou duração inválida no item {n}.")
    meta = fields(row, row.get("tags") or {}, row.get("tracks") or {})
    supplied = row.get("meta") or {}
    if supplied.get("date") and supplied["date"] != meta.get("date"):
        meta.pop("time", None)
        meta["source"] = "Inventário"
    meta.update(supplied)
    return [
        n,
        title,
        id_,
        row.get("sent") or "",
        size,
        round(duration),
        row.get("status") or "",
        photo,
        filename,
        row.get("localBytes"),
        meta,
        missing,
    ]


def render(manifest, part=None):
    rows = manifest["rows"]
    parts = {positive(r["part"]) for r in rows if "part" in r}
    if parts and any("part" not in r for r in rows):
        raise ValueError("Há itens sem número da parte.")
    if len(parts) > 1 and part is None:
        raise ValueError("Use --parte N para selecionar uma parte do inventário.")
    if part is None:
        part = next(iter(parts), manifest.get("part", 1))
    part = positive(part)
    if parts and part not in parts:
        raise ValueError("A parte solicitada não existe no inventário.")
    raw = [item(r) for r in rows if r.get("part", part) == part]
    if len({r[0] for r in raw}) != len(raw):
        raise ValueError("Dois itens com o mesmo número na lista.")
    identity = [[r[0], r[2], r[8], r[4]] for r in raw]
    seed = json.dumps([manifest.get("reference"), part, identity], ensure_ascii=True)
    ref = hashlib.sha256(seed.encode()).hexdigest()
    payload = json.dumps(dict(raw=raw, ref=ref, part=part), allow_nan=False)
    base = (HERE / "viewer.tpl").read_text(encoding="utf-8")
    base = base.replace("@@JS@@", (HERE / "viewer.js").read_text(encoding="utf-8"))
    # Inserir os títulos por último e escapar qualquer tag de fechamento do script.
    return base.replace("@@DATA@@", payload.replace("<", r"\u003c")), ref


def bundle(dest, html, ref):
    """Compila, empacota e assina localmente para uso no próprio Mac."""
    info = {
        "CFBundleDisplayName": "Revisar vídeos",
        "CFBundleName": "Revisar vídeos",
        "CFBundleIdentifier": "org.example.revisarvideos",
        "CFBundleExecutable": "Revisar",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0",
        "CFBundleVersion": "1",
        "LSMinimumSystemVersion": "13.0",
        "NSHighResolutionCapable": True,
        "ReviewReference": ref,
    }
    with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
        app = Path(stage) / dest.name
        contents = app / "Contents"
        (contents / "MacOS").mkdir(parents=True)
        (contents / "Resources").mkdir()
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        (contents / "Resources" / "lista.html").write_text(html, encoding="utf-8")
        subprocess.run(
            ["swiftc", HERE / "Revisar.swift", "-o", contents / "MacOS" / "Revisar"],
            check=True,
        )
        subprocess.run(["codesign", "--force", "--sign", "-", app], check=True)
        if os.path.lexists(dest):
            raise FileExistsError(dest)
        app.rename(dest)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventario", type=Path)
    parser.add_argument(
        "saida", type=Path, help="Novo arquivo .html ou novo aplicativo .app"
    )
    parser.add_argument(
        "--parte",
        type=int,
        help="Seleciona a parte do inventário ou define o número do ZIP",
    )
    parser.add_argument(
        "--exif", action="store_true", help="Ler metadados do ZIP com ExifTool"
    )
    parser.add_argument(
        "--camm", action="store_true", help="Procurar GPS em trilhas CAMM do ZIP"
    )
    args = parser.parse_args()
    dest = args.saida
    if dest.resolve().is_relative_to(HERE.parent):
        parser.error(
            "Escolha uma pasta de saída fora do repositório para manter seus dados em sigilo."
        )
    if os.path.lexists(dest):
        parser.error("Escolha um destino que ainda não exista.")
    if args.inventario.suffix.casefold() == ".zip":
        manifest = {"rows": Catalogo([args.inventario], exif=args.exif).rows}
        if args.parte is not None:
            for row in manifest["rows"]:
                row["part"] = args.parte
        if args.camm:
            with zipfile.ZipFile(args.inventario) as archive:
                for row in manifest["rows"]:
                    if row["format"] not in ("MP4", "MOV"):
                        continue
                    try:
                        with archive.open(row["member"]) as video:
                            row["tracks"] = scan(video, row["bytes"])
                    except (ValueError, KeyError, struct.error) as error:
                        print(
                            f"Item {row['number']} sem leitura CAMM ({type(error).__name__}).",
                            file=sys.stderr,
                        )
    else:
        if args.exif or args.camm:
            parser.error("--exif e --camm requerem um ZIP.")
        manifest = json.loads(args.inventario.read_text(encoding="utf-8"))
    try:
        html, ref = render(manifest, args.parte)
    except (ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    if dest.suffix == ".html":
        with dest.open("x", encoding="utf-8") as f:
            f.write(html)
    elif dest.suffix == ".app" and sys.platform == "darwin":
        bundle(dest, html, ref)
    else:
        parser.error("Use .html em qualquer plataforma ou .app no macOS.")


if __name__ == "__main__":
    main()
