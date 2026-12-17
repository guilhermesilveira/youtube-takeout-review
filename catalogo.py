"""Inventário do Takeout. O ZIP original não é modificado nem extraído."""

import hashlib
import json
import os
import re
import subprocess
import threading
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path
from datas import title_date, clean_date, location, value

MEDIA = set(
    "m2p m2v vob mp4 mpv mpg mpeg mpeg4 mp2 m4v 3gp 3gpp 3g2 mov qt avi mkv mts m2ts webm wmv flv f4v asf ts vob ogv mod mxf divx dv m2v h264 hevc avchd rm rmvb m4a mp3 wav".split()
)

MONTHS = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()


def metadata(row, tags):
    title = row["title"]
    day, clock = title_date(title)
    camera = value(
        tags,
        [
            "ExifIFD:DateTimeOriginal",
            "XMP-exif:DateTimeOriginal",
            "H264:DateTimeOriginal",
            "Keys:CreationDate",
            "UserData:DateTimeOriginal",
            "QuickTime:DateTimeOriginal",
        ],
    )
    created = clean_date(tags.get("QuickTime:CreateDate"))
    recorded = clean_date(camera)
    year = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", title) if not day else None
    meta = dict(
        fileDate=created, location=location(tags, {}), titleYear=year[1] if year else ""
    )
    if day:
        meta.update(date=day, time=clock, source="Título")
    elif recorded:
        meta.update(date=recorded, time=camera[11:19], source="Câmera")
    if created and (
        (day and day[:4] != created[:4]) or (year and year[1] != created[:4])
    ):
        meta["differentYear"] = True
    if recorded and day and day != recorded:
        meta["clockHint"] = True
    return {k: v for k, v in meta.items() if v}


def group(row):
    title = row["title"]
    t = unicodedata.normalize("NFD", title.casefold())
    t = "".join(x for x in t if not unicodedata.combining(x))
    m = row["meta"]
    date = m.get("date") or m.get("fileDate") or row["sent"]
    year = m.get("titleYear") or date[:4]
    suffix = " · " + year if year else ""
    for pattern, label in [
        (r"niver|parabens", "Aniversários"),
        (r"pascoa", "Páscoa"),
        (r"natal", "Natal"),
        (r"reveillon|ano novo", "Ano-novo"),
    ]:
        if re.search(pattern, t):
            return label + suffix
    loc = m.get("location", {})
    place = loc.get("nome") or loc.get("proximidade")
    if place:
        return place + suffix
    if len(date) >= 7 and date[5:7].isdigit() and 1 <= int(date[5:7]) <= 12:
        label = MONTHS[int(date[5:7]) - 1] + " de " + date[:4]
        return (
            ("Envios de " + label)
            if not (m.get("date") or m.get("fileDate"))
            else label.capitalize()
        )
    return "Data a conferir" + suffix


def tags_for(z, row):
    cmd = [
        "exiftool",
        "-config",
        "",
        "-api",
        "LargeFileSupport=1",
        "-api",
        "Geolocation",
        "-G1",
        "-s",
        "-n",
        "-j",
        "-a",
        "-",
    ]
    env = dict(os.environ, TZ="UTC")
    with (
        z.open(row["member"]) as inp,
        subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
        ) as p,
    ):
        out = []

        def read():
            while chunk := p.stdout.read(65536):
                if len(out) < 128:
                    out.append(chunk)

        t = threading.Thread(target=read, daemon=True)
        t.start()
        try:
            while chunk := inp.read(1 << 20):
                p.stdin.write(chunk)
            p.stdin.close()
        except BrokenPipeError:
            pass
        except Exception:
            p.kill()
            raise
        try:
            p.wait(timeout=120)
        except subprocess.TimeoutExpired:
            p.kill()
            raise
        t.join()
        return json.loads(b"".join(out))[0] if not p.returncode and out else {}


def scan(f):
    items = []
    with zipfile.ZipFile(f) as z:
        for pos, e in enumerate(z.infolist()):
            if e.is_dir():
                continue
            name = Path(e.filename)
            ext = name.suffix.lower()[1:]
            if ext not in MEDIA:
                continue
            if (
                e.flag_bits & 1
                or not e.filename.startswith("Takeout/")
                or e.file_size > 100 * 2**30
            ):
                raise ValueError("Entrada inesperada")
            items.append(
                dict(
                    number=len(items) + 1,
                    filename=name.name,
                    member=e.filename,
                    position=pos,
                    format=ext.upper(),
                    bytes=e.file_size,
                    compressed=e.compress_size,
                    crc32=f"{e.CRC:08x}",
                )
            )
    if len({v["member"] for v in items}) != len(items):
        raise ValueError("Não foi possível identificar os vídeos")

    return items


def identify(rows, fontes):
    """Somente um ID explícito ou um título único no catálogo pode criar um link."""
    videos = fontes.get("videos", {})
    names = fontes.get("nomes", {})
    for row in rows:
        stem = unicodedata.normalize("NFC", Path(row["filename"]).stem)
        match = re.search(r"\[([0-9A-Za-z_-]{11})\]\s*(?:\(\d+\))?$", stem)
        candidates = names.get(stem, [])
        vid = (
            match[1]
            if match
            else stem
            if stem in videos
            else candidates[0]
            if len(candidates) == 1
            else None
        )
        row["vid"] = (
            vid
            if vid
            and re.fullmatch(r"[a-zA-Z0-9_-]{11}", vid)
            and (match or vid in videos)
            else None
        )
    counts = Counter(v["vid"] for v in rows)
    for row in rows:
        vid = row.pop("vid")
        valid = bool(vid and counts[vid] == 1)
        data = videos.get(vid, {}) if valid else {}
        row.update(
            id=vid if valid else "local-" + row["key"],
            unmatched=not valid,
            title=data.get("title") or Path(row["filename"]).stem,
            sent=data.get("sent") or "",
            duration=data.get("duration") or 0,
            status=data.get("status") or "A conferir",
            youtube="https://youtube.com/watch?v=" + vid if valid else None,
        )


class Catalogo:
    def __init__(self, arquivos, fontes=None, exif=False):
        self.arquivos = {}
        self.partes = {}
        self.rows = []
        self.catalog = {}
        for part, path in enumerate(arquivos, 1):
            path = Path(path).resolve(strict=True)
            if not path.is_file() or path in self.arquivos.values():
                raise ValueError("Informe arquivos ZIP distintos")
            self.arquivos[part] = path
            items = scan(path)
            self.partes[part] = dict(total=len(items), complete=True)
            for r in items:
                key = hashlib.sha256(
                    json.dumps(
                        [part, path.name, r["member"], r["bytes"], r["crc32"]]
                    ).encode()
                ).hexdigest()
                r.update(n=len(self.rows) + 1, part=part, key=key)
                self.rows.append(r)
        identify(self.rows, fontes or {})
        self.scope = hashlib.sha256(
            json.dumps([(r["key"], r["id"]) for r in self.rows]).encode()
        ).hexdigest()
        for part, path in self.arquivos.items():
            with zipfile.ZipFile(path) as z:
                for r in self.rows:
                    if r["part"] != part:
                        continue
                    tags = tags_for(z, r) if exif else {}
                    r["meta"] = metadata(r, tags)
                    r["duration"] = r["duration"] or float(
                        tags.get("QuickTime:Duration") or 0
                    )
                    row = {
                        k: r[k]
                        for k in (
                            "n",
                            "id",
                            "title",
                            "part",
                            "number",
                            "sent",
                            "status",
                            "bytes",
                            "meta",
                            "unmatched",
                        )
                    }
                    row.update(
                        group=group(r),
                        topic="",
                        photos=None,
                        seconds=r["duration"],
                        preview="Takeout",
                    )
                    self.catalog[r["n"]] = row

    def readsource(self, n, stack):
        row = self.rows[n - 1]
        z = stack.enter_context(zipfile.ZipFile(self.arquivos[row["part"]]))
        i = z.infolist()[row["position"]]
        if (
            row["n"] != n
            or i.filename != row["member"]
            or i.file_size != row["bytes"]
            or f"{i.CRC:08x}" != row["crc32"]
        ):
            raise ValueError("O ZIP mudou desde o inventário")
        return i.file_size, stack.enter_context(z.open(i))
