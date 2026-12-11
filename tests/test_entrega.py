import datetime as dt, json, os, subprocess, sys, tempfile, unittest
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from entregar_dropbox import slug_titulo, proximos_slots, monta_txt, nome_base

TZ = ZoneInfo("America/Sao_Paulo")
HOR = ["12:00", "15:00", "18:00", "21:00"]
RAIZ = os.path.join(os.path.dirname(__file__), "..")
CAMP = {"hashtag_obrigatoria": "#allanstag", "marca_dagua_texto": "kick.com/allanstag"}
ST = {"nome": "Allan Stag", "canal": "https://kick.com/allanstag"}


class Entrega(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slug_titulo("Ele não acreditou no que viu #allanstag"), "EleNaoAcreditouNoQueViu")
        self.assertEqual(slug_titulo("#allanstag"), "MomentoDaLive")
        self.assertRegex(slug_titulo("Ação!! é: 100% mágica?"), r"^[A-Za-z0-9]+$")

    def test_slots_em_ordem_e_viram_o_dia(self):
        agora = dt.datetime(2026, 12, 11, 13, 0, tzinfo=TZ)
        s = proximos_slots(set(), HOR, agora, 5, TZ)
        self.assertEqual([f"{x:%d %H:%M}" for x in s], ["11 15:00", "11 18:00", "11 21:00", "12 12:00", "12 15:00"])

    def test_slots_pulam_ocupados(self):
        agora = dt.datetime(2026, 12, 11, 8, 0, tzinfo=TZ)
        ocup = {"2026-12-11 12:00", "2026-12-11 15:00"}
        s = proximos_slots(ocup, HOR, agora, 1, TZ)
        self.assertEqual(f"{s[0]:%d %H:%M}", "11 18:00")

    def test_txt_campos_na_ordem(self):
        corte = {"id": 1, "titulo": "Ele não acreditou #allanstag", "frase": "ele não acreditou", "vod": "u", "inicio_s": 10}
        t = monta_txt("tiktok", corte, dt.datetime(2026, 12, 12, 12, 0, tzinfo=TZ), CAMP, ST)
        campos = [l.split(":")[0] for l in t.splitlines()]
        self.assertEqual(campos, ["Projeto", "Rede", "Data de publicação", "Hora de publicação", "Formato", "Título",
                                  "Legenda", "Hashtags", "Tags / menções", "CTA", "Observação"])
        self.assertIn("Hora de publicação: 12:00", t)
        self.assertIn("#allanstag", t.split("Título:")[1].splitlines()[0])

    def test_nome_colisao(self):
        usados = set(); q = dt.datetime(2026, 12, 12, 12, 0, tzinfo=TZ)
        a = nome_base("tiktok", q, "Mesmo título #allanstag", usados)
        b = nome_base("tiktok", q, "Mesmo título #allanstag", usados)
        c = nome_base("tiktok", q, "Mesmo título #allanstag", usados)
        self.assertEqual(a, "BunkerDosCortes_TikTok_2026-12-12_MesmoTitulo")
        self.assertEqual((b, c), (a + "_2", a + "_3"))

    def test_dry_run_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as d:
            man = []
            for i in (1, 2):
                v = os.path.join(d, f"corte_{i:02d}.mp4")
                with open(v, "wb") as fh:
                    fh.write(b"x" * 10)
                man.append({"id": i, "arquivo": v, "vod": "https://kick.com/x", "inicio_s": 5, "fim_s": 40,
                            "frase": "olha isso", "titulo": "Olha isso #allanstag"})
            mpath = os.path.join(d, "manifesto.json"); json.dump(man, open(mpath, "w", encoding="utf-8"))
            saida = os.path.join(d, "dropbox")
            for _ in range(2):   # duas rodadas: a segunda não pode reutilizar horários
                subprocess.run([sys.executable, "-I", "scripts/entregar_dropbox.py", "--manifesto", mpath,
                                "--dry-run", saida, "--saida", os.path.join(d, "r.txt")], cwd=RAIZ, check=True,
                               capture_output=True)
            arqs = sorted(os.listdir(os.path.join(saida, "Bunker de Cortes")))
            self.assertEqual(len(arqs), 2 * 2 * 2 * 2)  # 2 rodadas x 2 cortes x 2 redes x (mp4+txt)
            for f in arqs:
                self.assertRegex(f, r"^[A-Za-z0-9_\-]+\.(mp4|txt)$")
            self.assertEqual(len([f for f in arqs if f.endswith(".mp4")]), len([f for f in arqs if f.endswith(".txt")]))
            with open(os.path.join(saida, "_agenda", "agenda.json"), encoding="utf-8") as fh:
                ag = json.load(fh)
            self.assertEqual(len(set(ag["tiktok"])), 4)
            self.assertFalse(any(f.startswith("_") for f in arqs))

    def test_sem_segredo_nao_faz_nada(self):
        env = {k: v for k, v in os.environ.items() if k != "RCLONE_CONFIG"}
        r = subprocess.run([sys.executable, "-I", "scripts/entregar_dropbox.py", "--manifesto", "nao_existe.json"],
                           cwd=RAIZ, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); self.assertIn("pulada", r.stdout)


if __name__ == "__main__":
    unittest.main()
