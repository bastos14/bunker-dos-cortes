import json, os, subprocess, sys, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import juntar_manifestos as jm

def corte(base, i):
    os.makedirs(base)
    open(os.path.join(base, f"corte_{i:02d}.mp4"), "wb").write(b"x")
    json.dump([{"id": i, "arquivo": f"cortes/corte_{i:02d}.mp4", "titulo": f"T{i}"}], open(os.path.join(base, "manifesto.json"), "w"))

class Juntar(unittest.TestCase):
    def test_junta_ordena_e_aponta_para_o_mp4_ao_lado(self):
        with tempfile.TemporaryDirectory() as d:
            corte(os.path.join(d, "corte-3-9"), 3); corte(os.path.join(d, "corte-1-9"), 1)
            r = jm.juntar(d)
            self.assertEqual([c["id"] for c in r], [1, 3])
            for c in r:
                self.assertTrue(os.path.isabs(c["arquivo"]) and os.path.exists(c["arquivo"]))

    def test_sem_manifesto_grava_lista_vazia(self):
        with tempfile.TemporaryDirectory() as d:
            saida = os.path.join(d, "e", "m.json")
            subprocess.run([sys.executable, "-I", os.path.join(RAIZ, "scripts", "juntar_manifestos.py"), d, "--saida", saida], check=True, capture_output=True)
            self.assertEqual(json.load(open(saida)), [])

    def test_ignora_manifesto_sem_mp4(self):
        with tempfile.TemporaryDirectory() as d:
            corte(os.path.join(d, "a"), 1); os.remove(os.path.join(d, "a", "corte_01.mp4"))
            self.assertEqual(jm.juntar(d), [])

if __name__ == "__main__":
    unittest.main()
