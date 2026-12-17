import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from parcial.acompanhar import BLOCO, entradas


class SemSeek(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation()


def pacote(saida, metodo, conteudo, zip64=False):
    with zipfile.ZipFile(saida, "w", compression=metodo) as z:
        with z.open("Takeout/cena.mp4", "w", force_zip64=zip64) as video:
            video.write(conteudo)
        corte = saida.tell()
        z.writestr("Takeout/créditos.txt", "Fim")
    return saida.getvalue(), corte


class ParcialTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "teste.zip.part"

    def ler(self, dados):
        self.path.write_bytes(dados)
        resultado = list(entradas(self.path))
        self.assertEqual(self.path.read_bytes(), dados)
        return resultado

    def test_cabecalho_e_descritor(self):
        for tipo in (io.BytesIO, SemSeek):
            for metodo in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                for zip64 in (False, True):
                    with self.subTest(tipo=tipo, metodo=metodo, zip64=zip64):
                        conteudo = b"PK\x07\x08" + b"a" * (2 * BLOCO - 6)
                        dados, corte = pacote(tipo(), metodo, conteudo, zip64)
                        self.assertEqual(self.ler(dados[: corte - 1]), [])
                        itens = self.ler(dados[: corte + 5])
                        self.assertEqual(len(itens), 1)
                        self.assertEqual(
                            itens[0]["sha256"], hashlib.sha256(conteudo).hexdigest()
                        )
                        self.assertEqual(itens[0]["bytes"], len(conteudo))
                        self.assertEqual(
                            self.ler(dados)[1]["member"], "Takeout/créditos.txt"
                        )

    def test_corrupcao(self):
        dados, _ = pacote(SemSeek(), 0, b"abc")
        with self.assertRaisesRegex(ValueError, "CRC"):
            self.ler(dados.replace(b"abc", b"xyz", 1))

    def test_limite_de_bloco(self):
        dados, _ = pacote(SemSeek(), 0, b"a" * (BLOCO - 2))
        self.assertEqual(len(self.ler(dados)), 2)


if __name__ == "__main__":
    unittest.main()
