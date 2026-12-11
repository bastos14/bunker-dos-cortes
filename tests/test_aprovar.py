import json, os, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from aprovar import decide

VOD = "https://kick.com/allanstag/videos/1a2b3c4d-1111-2222-3333-444455556666"

def corpo(ids=(1, 2, 3, 4), vod=VOD, streamer="allanstag", run="123456"):
    meta = json.dumps({"vod_url": vod, "streamer": streamer, "galeria_run": run, "ids": list(ids)})
    return f"texto\n<!-- cortes-meta {meta} -->\n"

class Aprovar(unittest.TestCase):
    def test_ignora_conversa(self):
        self.assertEqual(decide("legal, obrigado", corpo(), [])["acao"], "ignorar")

    def test_aprova_lista(self):
        r = decide("Aprovo 3, 1,3", corpo(), [])
        self.assertEqual((r["acao"], r["aprovados"], r["streamer"], r["galeria_run"]), ("ok", "1,3", "allanstag", "123456"))

    def test_aprova_todos(self):
        self.assertEqual(decide("aprovo todos", corpo(), [])["aprovados"], "todos")

    def test_numero_inexistente(self):
        r = decide("aprovo 1,9", corpo(), [])
        self.assertEqual(r["acao"], "erro"); self.assertIn("9", r["msg"])

    def test_ja_aprovada(self):
        self.assertEqual(decide("aprovo 1", corpo(), ["aprovacao-cortes", "aprovado"])["acao"], "erro")

    def test_comando_mal_escrito(self):
        self.assertEqual(decide("aprovo 1;rm -rf", corpo(), [])["acao"], "erro")

    def test_vod_invalido_ou_injecao(self):
        for ruim in ["https://evil.example/x", VOD + " -f x=y", "https://kick.com/a/videos/abc; id"]:
            self.assertEqual(decide("aprovo 1", corpo(vod=ruim), [])["acao"], "erro", ruim)

    def test_streamer_e_run_invalidos(self):
        self.assertEqual(decide("aprovo 1", corpo(streamer="A b"), [])["acao"], "erro")
        self.assertEqual(decide("aprovo 1", corpo(run="12x"), [])["acao"], "erro")

    def test_sem_meta(self):
        self.assertEqual(decide("aprovo 1", "sem bloco", [])["acao"], "erro")

class IssueGaleria(unittest.TestCase):
    def test_gera_issue_com_meta_que_o_aprovar_le(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(f"{t}/g")
            picos = [{"id": i, "inicio_hms": "0:01:00", "fim_hms": "0:01:35", "duracao_s": 35, "nota": 80 - i,
                      "motivo": "pico @alguem | <b>x</b>"} for i in (1, 2, 3)]
            json.dump({"meta": {"streamer": "allanstag", "vod": VOD, "run": "999", "modo": "irl"}, "top": picos}, open(f"{t}/g/picos_final.json", "w"))
            script = os.path.join(os.path.dirname(__file__), "..", "scripts", "issue_galeria.py")
            subprocess.run([sys.executable, script, "--galeria", f"{t}/g", "--run-url", "https://github.com/x/y/actions/runs/999",
                            "--saida", f"{t}/i.md", "--titulo-saida", f"{t}/t.txt"], check=True)
            md = open(f"{t}/i.md", encoding="utf-8").read()
            self.assertNotIn("<b>", md); self.assertNotIn("@alguem", md)
            r = decide("aprovo 1,2", md, ["aprovacao-cortes"])
            self.assertEqual((r["acao"], r["aprovados"]), ("ok", "1,2"))
            self.assertEqual(r["vod_url"], VOD)
            self.assertEqual(r["modo"], "irl")   # o modo escolhido ao subir o VOD atravessa a issue



class TestModoPorVod(unittest.TestCase):
    def meta(self, modo=None):
        d = {"vod_url": VOD, "streamer": "allanstag", "galeria_run": "123456", "ids": [1, 2, 3]}
        if modo is not None:
            d["modo"] = modo
        return f"x\n<!-- cortes-meta {json.dumps(d)} -->\n"

    def test_issue_antiga_sem_modo_vira_auto(self):
        self.assertEqual(decide("aprovo 1", self.meta(), [])["modo"], "auto")

    def test_modo_da_galeria_e_repassado(self):
        self.assertEqual(decide("aprovo todos", self.meta("irl"), [])["modo"], "irl")

    def test_comentario_troca_o_modo(self):
        r = decide("aprovo 1,3 gta", self.meta("irl"), [])
        self.assertEqual((r["acao"], r["aprovados"], r["modo"]), ("ok", "1,3", "gta"))
        self.assertEqual(decide("Aprovo todos IRL.", self.meta("gta"), [])["modo"], "irl")

    def test_modo_invalido_na_galeria_para(self):
        self.assertEqual(decide("aprovo 1", self.meta("xyz; rm"), [])["acao"], "erro")

    def test_modo_invalido_no_comentario_nao_passa(self):
        self.assertEqual(decide("aprovo 1 podcast", self.meta("irl"), [])["acao"], "erro")

if __name__ == "__main__":
    unittest.main()
