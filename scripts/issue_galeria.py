#!/usr/bin/env python3
"""Monta o texto da issue de aprovação a partir de galeria/picos_final.json.
A issue leva um bloco <!-- cortes-meta {...} --> que o scripts/aprovar.py lê quando o dono comenta 'aprovo ...'.
Saída: arquivo do corpo da issue e arquivo do título. Sem candidatos: não escreve nada e sai com código 3."""
import argparse, html, json, os, sys

def limpa(txt, limite):
    t = " ".join(str(txt).split())[:limite]
    # evita menção acidental a usuários do chat e HTML/markdown vindo de texto transcrito
    return html.escape(t).replace("|", "/").replace("@", "@​").replace("`", "'")

def meta_json(meta, ids):
    dados = {"vod_url": str(meta.get("vod", "")), "streamer": str(meta.get("streamer", "")),
             "galeria_run": str(meta.get("run", "")), "ids": ids,
             "modo": str(meta.get("modo") or "auto")}
    # '-' vira - dentro do JSON para que nunca apareça '-->' e feche o comentário HTML antes da hora
    return json.dumps(dados, ensure_ascii=True).replace("-", "\\u002d")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--galeria", default="galeria")
    ap.add_argument("--run-url", required=True)
    ap.add_argument("--saida", default="issue.md")
    ap.add_argument("--titulo-saida", default="titulo.txt")
    a = ap.parse_args()
    d = json.load(open(os.path.join(a.galeria, "picos_final.json"), encoding="utf-8"))
    picos, meta = d["top"], d.get("meta", {})
    if not picos:
        print("sem candidatos: nenhuma issue criada")
        return 3
    ids = [int(p["id"]) for p in picos]
    streamer = limpa(meta.get("streamer", "?"), 40)
    vod_id = limpa(str(meta.get("vod", "")).rstrip("/").rsplit("/", 1)[-1], 40)
    linhas = ["| # | início | nota | motivo |", "|---|---|---|---|"]
    for p in picos:
        linhas.append(f"| {p['id']} | {p['inicio_hms']} | {p['nota']:.0f} | {limpa(p.get('motivo', ''), 110)} |")
    corpo = f"""## Galeria pronta: {streamer}

VOD: {limpa(meta.get('vod', ''), 200)}
Candidatos: {len(picos)}
Layout dos cortes: {limpa(meta.get('modo') or 'auto', 10)} (auto = o padrão do streamer)
Galeria para assistir: [execução {limpa(meta.get('run', ''), 20)}]({a.run_url}) (artefato `galeria-{limpa(meta.get('run', ''), 20)}`, expira em 14 dias)

{chr(10).join(linhas)}

### Como aprovar
Comente nesta issue, por exemplo: `aprovo 1,3,5` ou `aprovo todos`. Para trocar o layout na hora: `aprovo 1,3 gta` ou `aprovo todos irl`.

Antes de aprovar, confira as regras da campanha: o streamer participa ativamente, sem familiares dele, sem marcas, apostas ou links, e a abertura não distorce o que aconteceu.
Só o dono do repositório consegue aprovar. Cada galeria aceita uma aprovação; para aprovar outros cortes do mesmo VOD, rode a galeria de novo.

<!-- cortes-meta {meta_json(meta, ids)} -->
"""
    open(a.saida, "w", encoding="utf-8").write(corpo)
    open(a.titulo_saida, "w", encoding="utf-8").write(
        f"Galeria {streamer} · VOD {vod_id} · {len(picos)} candidatos · execução {limpa(meta.get('run', ''), 20)}")
    print(f"issue montada: {len(picos)} candidatos")
    return 0

if __name__ == "__main__":
    sys.exit(main())
