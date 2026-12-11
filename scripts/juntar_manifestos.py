#!/usr/bin/env python3
"""Junta os manifestos dos cortes (um por job da Fase 3) em um só, para a entrega ao Dropbox.
Uso: python3 -I scripts/juntar_manifestos.py PASTA_DOS_ARTEFATOS --saida entrega/manifesto.json
Procura PASTA/**/manifesto.json; o campo 'arquivo' de cada corte passa a apontar para o mp4 ao lado do manifesto.
Ordena por id. Não falha se não houver manifesto (calibração gera só vídeos de teste): grava lista vazia."""
import argparse, glob, json, os, sys

def juntar(pasta):
    cortes = []
    for mf in sorted(glob.glob(os.path.join(pasta, "**", "manifesto.json"), recursive=True)):
        base = os.path.dirname(mf)
        for c in json.load(open(mf, encoding="utf-8")):
            mp4 = os.path.join(base, os.path.basename(c["arquivo"]))
            if os.path.exists(mp4):
                cortes.append({**c, "arquivo": os.path.abspath(mp4)})
    return sorted(cortes, key=lambda c: c["id"])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta"); ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    cortes = juntar(a.pasta)
    os.makedirs(os.path.dirname(os.path.abspath(a.saida)), exist_ok=True)
    json.dump(cortes, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"{len(cortes)} corte(s) no manifesto único.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
