"""Revisão local de originais do Takeout com decisões persistidas em SQLite."""

import argparse
import contextlib
import datetime
import os
import sqlite3
import threading
import subprocess
import zipfile
import urllib.parse
import json
import re
import shutil
import hashlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from catalogo import Catalogo

HERE = Path(__file__).resolve().parent
limited = threading.BoundedSemaphore(5)


def prepare(db, source):
    db.executescript("""
 CREATE TABLE IF NOT EXISTS projeto(scope TEXT PRIMARY KEY);
 CREATE TABLE IF NOT EXISTS videos(n INTEGER PRIMARY KEY, id TEXT UNIQUE, data TEXT NOT NULL, rev INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS alteracoes(n INTEGER, rev INTEGER, data TEXT, momento TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(n,rev));
 CREATE TABLE IF NOT EXISTS albuns(nome TEXT PRIMARY KEY);
 CREATE TABLE IF NOT EXISTS entregas(n INTEGER PRIMARY KEY, status TEXT, album TEXT, item TEXT, info TEXT);
 CREATE TABLE IF NOT EXISTS organizacoes(n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, rev INTEGER NOT NULL, album TEXT NOT NULL, link_album TEXT NOT NULL, copia TEXT NOT NULL);
 """)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if (
            not db.execute("SELECT 1 FROM projeto").fetchone()
            and not db.execute("SELECT 1 FROM videos").fetchone()
        ):
            db.execute("INSERT INTO projeto VALUES (?)", (source.scope,))
            db.executemany(
                "INSERT INTO videos(n,id,data) VALUES(?,?,?)",
                [(n, v["id"], json.dumps([""] * 5)) for n, v in source.catalog.items()],
            )
        if db.execute("select scope from projeto").fetchall() != [
            (source.scope,)
        ] or dict(db.execute("select n,id from videos")) != {
            n: r["id"] for n, r in source.catalog.items()
        }:
            raise ValueError(
                "O banco pertence a outro inventário. Use um banco novo ou confira a ordem dos ZIPs."
            )


def state(db):
    data = {
        n: dict(rev=rev, values=json.loads(val))
        for n, rev, val in db.execute("select n,rev,data from videos")
    }
    deliveries = {
        n: {"status": s, "album": a, "item": i}
        for n, s, a, i in db.execute("SELECT n,status,album,item FROM entregas")
    }
    for n, info in db.execute("SELECT n,info FROM entregas WHERE info IS NOT NULL"):
        receipt = json.loads(info)
        if len(receipt.get("arquivosFotos", [])) > 1:
            deliveries[n].update(
                segmentos=[part["fotos"] for part in receipt["arquivosFotos"]]
            )
    for n, album, url, decision in db.execute(
        "SELECT o.n,o.album,o.link_album,a.data FROM organizacoes o JOIN videos v ON v.n=o.n AND v.id=o.id JOIN alteracoes a ON a.n=o.n AND a.rev=o.rev"
    ):
        deliveries.setdefault(
            n,
            {
                "status": "Cópia no álbum · original pendente",
                "album": album,
                "item": None,
                "albumUrl": url,
                "decision": json.loads(decision),
            },
        )
    automaticas = {}
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='classificacoes_automaticas'"
    ).fetchone():
        for (
            n,
            rev,
            motivo,
            lote,
        ) in db.execute("""SELECT a.n,a.rev,a.motivo,a.lote FROM classificacoes_automaticas a
    JOIN videos v ON v.n=a.n AND v.id=a.video_id AND v.rev=a.rev"""):
            if data[n]["rev"] == rev:
                automaticas[n] = dict(rev=rev, motivo=motivo, lote=lote)
    return dict(
        automaticas=automaticas,
        rows=data,
        names=[x[0] for x in db.execute("SELECT nome FROM albuns ORDER BY nome")],
        delivered=deliveries,
    )


def update(db, changes, catalog):
    if not isinstance(changes, list) or not 1 <= len(changes) <= len(catalog):
        raise ValueError()
    seen = set()
    db.execute("BEGIN IMMEDIATE")
    for change in changes:
        n, rev, values = change["n"], change["rev"], change["values"]
        if (
            type(n) is not int
            or n not in catalog
            or n in seen
            or type(rev) is not int
            or not 0 <= rev < 2**62
            or not isinstance(values, list)
            or len(values) != 5
        ):
            raise ValueError()
        seen.add(n)
        if not all(
            isinstance(v, str) and len(v) <= length and "\0" not in v
            for v, length in zip(values, (10, 300, 180, 700, 10))
        ):
            raise ValueError()
        a, al, t, c, d = values
        if a not in ("", "guardar", "pular") or (
            d and datetime.date.fromisoformat(d).isoformat() != d
        ):
            raise ValueError()
        if change.get("id") != catalog[n]["id"]:
            raise ValueError()
        result = db.execute(
            "UPDATE videos SET data=?, rev=rev+1 WHERE n=? AND rev=? AND id=?",
            (json.dumps(values, ensure_ascii=False), n, rev, change["id"]),
        )
        if result.rowcount != 1:
            raise RuntimeError()
        db.execute(
            "INSERT INTO alteracoes(n,rev,data) VALUES(?,?,?)",
            (n, rev + 1, json.dumps(values, ensure_ascii=False)),
        )
        if a == "guardar" and al.strip() and change.get("commitAlbum"):
            existing = [v[0].casefold() for v in db.execute("select nome from albuns")]
            if al.strip().casefold() not in existing:
                db.execute("insert into albuns values(?)", (al.strip(),))
    revs = {change["n"]: change["rev"] + 1 for change in changes}
    db.commit()
    return {"ok": True, "revs": revs}


def ranged_start(src, start):
    if not isinstance(src, zipfile.ZipExtFile):
        src.seek(start)
        return
    while start:
        b = src.read(min(start, 2 << 20))
        if not b:
            raise IOError()
        start -= len(b)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def access(self):
        host = self.headers.get("Host", "").lower()

        port = self.server.server_port
        return self.client_address[0] == "127.0.0.1" and host in (
            f"localhost:{port}",
            f"127.0.0.1:{port}",
        )

    def end_headers(self):
        for k, v in [
            ("Cache-Control", "private, no-store, max-age=0"),
            ("Cloudflare-CDN-Cache-Control", "no-store"),
            ("Cross-Origin-Resource-Policy", "same-origin"),
            ("Referrer-Policy", "strict-origin-when-cross-origin"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("X-Robots-Tag", "noindex, nofollow"),
            (
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src 'self'; connect-src 'self'; frame-src https://www.youtube-nocookie.com https://www.youtube.com; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            ),
        ]:
            self.send_header(k, v)
        super().end_headers()

    def respond(self, status, value, mime="application/json"):
        if not isinstance(value, bytes):
            value = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(value)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(value)

    def do_POST(self):
        if not self.access():
            return self.respond(403, {})
        host = self.headers.get("Host", "")
        expected = "http://" + host
        if (
            self.headers.get("Origin") != expected
            or self.headers.get("X-Revisao") != "1"
            or self.headers.get_content_type() != "application/json"
        ):
            return self.respond(403, {})
        if self.path != "/revisar/salvar":
            return self.respond(404, {})
        try:
            count = int(self.headers.get("Content-Length", "0"))
            if not 1 <= count <= 1000000:
                raise ValueError()
            body = json.loads(self.rfile.read(count))
            with contextlib.closing(sqlite3.connect(self.server.db)) as db:
                answer = update(db, body, self.server.source.catalog)
            self.respond(200, answer)
        except RuntimeError:
            self.respond(409, {"error": "conflito"})
        except (ValueError, TypeError, KeyError):
            self.respond(400, {})

    def do_GET(self):
        if not self.access():
            return self.respond(403, {})
        path = urllib.parse.urlsplit(self.path).path

        source = self.server.source
        if path in ("/", "/revisar", "/revisar/"):
            return self.respond(200, (HERE / "web.html").read_bytes(), "text/html")
        if path == "/revisar/dados":
            with contextlib.closing(sqlite3.connect(self.server.db)) as db:
                db.execute("BEGIN")
                result = state(db)
            return self.respond(
                200,
                {
                    **result,
                    "catalog": list(source.catalog.values()),
                    "base": [],
                    "partes": source.partes,
                    "scope": source.scope,
                },
            )
        if path == "/revisar/health":
            return self.respond(200, {"ok": True})
        raw = path.startswith("/origem-")
        m = re.fullmatch(
            "/revisar/video/([0-9]{1,12})",
            path.replace("/origem-", "/revisar/video/") if raw else path,
        )
        if not m or int(m[1]) not in source.catalog:
            return self.respond(404, {})
        n = int(m[1])
        if not raw and not limited.acquire(timeout=6):
            return self.respond(503, {})
        try:
            if not raw and (
                source.rows[n - 1]["format"] not in ("MP4", "M4V", "MOV", "WEBM")
                or urllib.parse.urlsplit(self.path).query == "compat=1"
            ):
                if not shutil.which("ffmpeg"):
                    return self.respond(415, {"error": "Instale FFmpeg para a prévia."})
                return self.convert(n)
            with contextlib.ExitStack() as stack:
                try:
                    size, stream = source.readsource(n, stack)
                except (OSError, ValueError, IndexError, zipfile.BadZipFile):
                    return self.respond(410, {"error": "ZIP alterado ou indisponível"})
                interval = self.headers.get("Range")
                start = 0
                end = size - 1
                if interval:
                    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", interval)
                    if not match or not any(match.groups()):
                        return self.respond(416, {})
                    a, b = match.groups()
                    if a:
                        start = int(a)
                        end = min(int(b), end) if b else end
                    else:
                        start = max(0, size - int(b))
                    if start > end or start >= size:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.end_headers()
                        return
                self.send_response(206 if interval else 200)
                if interval:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header(
                    "Content-Type",
                    "video/webm"
                    if source.rows[n - 1]["format"] == "WEBM"
                    else "video/mp4",
                )
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                if self.command == "HEAD":
                    return
                ranged_start(stream, start)
                left = end - start + 1
                while left:
                    b = stream.read(min(left, 256 * 1024))
                    if not b:
                        break
                    self.wfile.write(b)
                    left -= len(b)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        finally:
            if not raw:
                limited.release()

    def convert(self, n):
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.end_headers()
        if self.command == "HEAD":
            return

        video = [
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "19",
            "-g",
            "48",
        ]
        path = f"http://127.0.0.1:{self.server.server_port}/origem-{n}"
        cmd = [
            "ffmpeg",
            "-loglevel",
            "error",
            "-nostdin",
            "-i",
            path,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            *video,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "empty_moov+frag_keyframe+default_base_moof",
            "-f",
            "mp4",
            "pipe:1",
        ]
        with subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as p:
            try:
                while chunk := p.stdout.read(65536):
                    self.wfile.write(chunk)
            finally:
                p.terminate()

    do_HEAD = do_GET


def exportar(source, db, destino):
    """Extrai só as decisões concluídas e mantém os nomes reais no manifesto."""
    rows = state(db)["rows"]
    destino.mkdir(mode=0o700, parents=True, exist_ok=False)
    saida = []
    for r in source.rows:
        n = r["n"]
        acao, album, titulo, comentario, data = rows[n]["values"]
        if acao != "guardar" or not album.strip():
            continue
        nome = f"{n:06d}." + r["format"].lower()
        path = destino / nome
        with contextlib.ExitStack() as stack:
            total, inp = source.readsource(n, stack)
            h = hashlib.sha256()
            with path.open("xb") as f:
                while chunk := inp.read(2 << 20):
                    f.write(chunk)
                    h.update(chunk)
            with path.open("rb") as f:
                if (
                    path.stat().st_size != total
                    or hashlib.file_digest(f, "sha256").digest() != h.digest()
                ):
                    raise IOError("Falha na conferência do original")
        saida.append(
            dict(
                n=n,
                id=r["id"],
                parte=r["part"],
                numero=r["number"],
                arquivo=nome,
                origem=r["member"],
                sha256=h.hexdigest(),
                bytes=total,
                rev=rows[n]["rev"],
                album=album.strip(),
                titulo=titulo or r["title"],
                comentario=comentario,
                data=data or r["meta"].get("date", ""),
                hora=r["meta"].get("time", ""),
            )
        )
    with (destino / "selecionados.json").open("x", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)
    return saida


def outside(path):
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(HERE):
        raise ValueError("Guarde dados privados fora do repositório.")
    return path


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("zips", type=Path, nargs="+")
    ap.add_argument(
        "--fontes", type=Path, help="Catálogo opcional de títulos e IDs do canal"
    )
    ap.add_argument("--exif", action="store_true", help="Ler metadados com ExifTool")
    ap.add_argument("--banco", type=Path)
    ap.add_argument("--porta", type=int, default=0)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--inventario", type=Path, help="Salvar o inventário e sair")
    mode.add_argument(
        "--extrair", type=Path, help="Extrair os itens escolhidos para uma pasta nova"
    )
    args = ap.parse_args()
    if not args.banco and not args.inventario:
        ap.error("Informe --banco ou --inventario")
    if args.exif and not shutil.which("exiftool"):
        ap.error("ExifTool não encontrado")
    source = Catalogo(
        args.zips,
        json.loads(args.fontes.read_text(encoding="utf-8")) if args.fontes else {},
        args.exif,
    )
    if args.inventario:
        with outside(args.inventario).open("x", encoding="utf-8") as f:
            json.dump({"rows": source.rows}, f, ensure_ascii=False, indent=2)
        return
    database = outside(args.banco)
    if args.extrair and not database.is_file():
        ap.error("Banco de decisões não encontrado")
    with contextlib.closing(sqlite3.connect(database)) as db:
        prepare(db, source)
        if args.extrair:
            db.execute("BEGIN")
            arquivos = exportar(source, db, outside(args.extrair))
            print(len(arquivos), "originais conferidos")
            return
    with ThreadingHTTPServer(("127.0.0.1", args.porta), Handler) as server:
        server.db = database
        server.source = source
        print(
            f"Abra http://127.0.0.1:{server.server_port}/revisar/ no navegador local.",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
