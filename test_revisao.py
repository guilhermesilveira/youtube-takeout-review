"""Exercita o fluxo local com bytes sintéticos, sem rede nem arquivos reais."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile
from types import SimpleNamespace

from app import Handler, prepare, state, exportar, outside
from catalogo import Catalogo


class Entrada:
    def __init__(self, request):
        self.rfile = io.BytesIO(request)
        self.out = bytearray()

    def makefile(self, *args, **kwargs):
        return self.rfile

    def sendall(self, b):
        self.out.extend(b)


class TestRevisao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.path = self.dir / "entrada.zip"
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("Takeout/aula_2000-02-29_17-51-46.mp4", b"abcdef")
            z.writestr("Takeout/aula.mp4", b"outro")
            z.writestr("Takeout/notas.txt", b"")
        self.source = Catalogo([self.path])
        self.db = self.dir / "teste.sqlite3"
        self.server = SimpleNamespace(db=self.db, source=self.source, server_port=9000)
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            prepare(db, self.source)

    def request(self, path, body=None, header="", host="localhost:9000"):
        data = b""
        method = "GET"
        if body is not None:
            method = "POST"
            data = json.dumps(body).encode()
            header += f"Content-Length: {len(data)}\r\nOrigin: http://localhost:9000\r\nContent-Type: application/json\r\nX-Revisao: 1\r\n"
        msg = Entrada(
            f"{method} /revisar/{path} HTTP/1.0\r\nHost: {host}\r\n{header}\r\n".encode()
            + data
        )
        Handler(msg, ("127.0.0.1", 9000), self.server)
        head, body = bytes(msg.out).split(b"\r\n\r\n", 1)
        return int(head.split()[1]), body

    def change(self, n, act):
        return dict(
            n=n,
            id=self.source.catalog[n]["id"],
            rev=0,
            values=[act, "Coleção", "Teste", "", ""],
            commitAlbum=True,
        )

    def test_entrada(self):
        self.assertEqual(self.request("")[0], 200)
        code, data = self.request("dados")
        out = json.loads(data)
        self.assertEqual(code, 200)
        self.assertEqual(len(out["catalog"]), 2)
        item = out["catalog"][0]
        self.assertTrue(item["unmatched"])
        self.assertEqual(item["meta"]["date"], "2000-02-29")
        self.assertEqual(item["meta"]["time"], "17:51:46")
        self.assertNotIn("member", item)
        self.assertEqual(out["rows"]["1"]["values"], [""] * 5)

    def test_host(self):
        self.assertEqual(self.request("dados", host="example.invalid")[0], 403)

    def test_intervalo(self):
        self.assertEqual(
            self.request("video/1", header="Range: bytes=1-3\r\n"), (206, b"bcd")
        )
        self.assertEqual(
            self.request("video/1", header="Range: bytes=-2\r\n"), (206, b"ef")
        )
        self.assertEqual(self.request("video/1", header="Range: bytes=8-\r\n")[0], 416)

    def test_escolhas(self):
        changes = [self.change(1, "guardar"), self.change(2, "pular")]
        code, data = self.request("salvar", changes)
        self.assertEqual((code, json.loads(data)["revs"]), (200, {"1": 1, "2": 1}))
        self.assertEqual(self.request("salvar", changes)[0], 409)
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            prepare(db, self.source)
            self.assertEqual(state(db)["names"], ["Coleção"])
            dest = self.dir / "saida"
            result = exportar(self.source, db, dest)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["sha256"], hashlib.sha256(b"abcdef").hexdigest())
            self.assertEqual((dest / result[0]["arquivo"]).read_bytes(), b"abcdef")
            with self.assertRaises(FileExistsError):
                exportar(self.source, db, dest)

    def test_rejeita_troca(self):
        changes = [
            self.change(1, "pular"),
            dict(self.change(2, "guardar"), id="errado"),
        ]
        self.assertEqual(self.request("salvar", changes)[0], 400)
        self.assertEqual(json.loads(self.request("dados")[1])["rows"]["1"]["rev"], 0)
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("Takeout/outro.mp4", b"a")
        self.assertEqual(self.request("video/1")[0], 410)
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            with self.assertRaises(ValueError):
                prepare(db, Catalogo([self.path]))

    def test_duplicatas(self):
        path = self.dir / "dupla.zip"
        with zipfile.ZipFile(path, "w") as z:
            for i in (1, 2):
                z.writestr(f"Takeout/{i} [{'x' * 11}].mp4", b"123")
        data = Catalogo([self.path, path])
        self.assertEqual(len(data.rows), 4)
        self.assertTrue(all(r["unmatched"] for r in data.rows))
        self.assertEqual(len(set(r["id"] for r in data.rows)), 4)

    def test_dados_fora_do_codigo(self):
        with self.assertRaises(ValueError):
            outside(Path(__file__).parent / "dados")
