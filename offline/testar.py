"""Testes locais com dados artificiais. Nenhum vídeo real é aberto."""

import io
import json
import struct
import unittest

from gerar import item, render
from tracks import scan


def box(kind, data):
    return struct.pack(">I4s", len(data) + 8, kind) + data


class TesteOffline(unittest.TestCase):
    def test_template(self):
        row = {"number": 1, "title": "</script><script>@@JS@@", "unmatched": True}
        html, key = render({"rows": [row]})
        self.assertEqual(html.count("</script>"), 1)
        self.assertNotIn(row["title"], html)
        self.assertTrue(item(row)[-1])
        self.assertNotEqual(key, render({"rows": [row]}, 2)[1])
        self.assertIn("const {raw,ref,part}=", html)
        raw = json.loads(html.split("const {raw,ref,part}=")[1].split(";\n", 1)[0])
        self.assertEqual(raw["raw"][0][1], row["title"])
        with self.assertRaises(ValueError):
            render({"rows": [row, row]})
        with self.assertRaises(ValueError):
            item({**row, "existing": "javascript:void(0)"})

    def test_parts(self):
        manifest = {
            "rows": [
                {"number": 1, "part": 1, "title": "Primeiro teste"},
                {"number": 1, "part": 2, "title": "Segundo teste"},
            ]
        }
        with self.assertRaises(ValueError):
            render(manifest)
        with self.assertRaises(ValueError):
            render(manifest, 3)
        html, _ = render(manifest, 2)
        self.assertIn("Segundo teste", html)
        self.assertNotIn("Primeiro teste", html)

    def test_camm(self):
        point = (1.0, -1.0)
        sample = struct.pack("<HHddd", 0, 5, *point, 0)
        table = box(b"stsz", struct.pack(">III", 0, len(sample), 1))
        table += box(b"stco", struct.pack(">III", 0, 1, 8))
        table += box(b"stsc", struct.pack(">IIIII", 0, 1, 1, 1, 1))
        media = box(b"hdlr", bytes(8) + b"camm") + box(b"minf", box(b"stbl", table))
        movie = box(b"mdat", sample) + box(b"moov", box(b"trak", box(b"mdia", media)))
        tags = scan(io.BytesIO(movie), len(movie))
        self.assertEqual(tags["first"][0], point)
        entry = item(
            {
                "number": 1,
                "title": "Teste",
                "tracks": tags,
                "meta": {"source": "Inventário"},
            }
        )
        self.assertEqual(entry[-2]["location"]["gps"], list(point))
        self.assertEqual(entry[-2]["source"], "Inventário")


if __name__ == "__main__":
    unittest.main()
