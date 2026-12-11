import os, sys, unittest
import yaml

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import editar  # noqa: E402


class TestModo(unittest.TestCase):
    def test_auto_usa_o_modo_do_streamer(self):
        self.assertEqual(editar.resolve_modo("auto", {"modo": "irl"}), "irl")

    def test_auto_sem_modo_no_streamer_e_gta(self):
        self.assertEqual(editar.resolve_modo("auto", {}), "gta")

    def test_forcar_vale_mais_que_o_streamer(self):
        self.assertEqual(editar.resolve_modo("gta", {"modo": "irl"}), "gta")
        self.assertEqual(editar.resolve_modo("irl", {}), "irl")

    def test_modo_invalido_no_yaml_para(self):
        with self.assertRaises(SystemExit):
            editar.resolve_modo("auto", {"modo": "xyz"})

    def test_allanstag_esta_em_irl_e_os_outros_nao_mudaram(self):
        st = yaml.safe_load(open(os.path.join(RAIZ, "streamers.yaml"), encoding="utf-8"))["streamers"]
        self.assertEqual(editar.resolve_modo("auto", st["allanstag"]), "irl")
        for k, v in st.items():
            if k != "allanstag":
                self.assertEqual(editar.resolve_modo("auto", v), "gta", k)


if __name__ == "__main__":
    unittest.main()
