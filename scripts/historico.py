#!/usr/bin/env python3
"""Fase 4: histórico anti-repetição (regra 15) e relatório diário de postagem.

Uso:
  historico.py check    --vod URL --trechos "ini-fim,ini-fim"   # sai 1 se algum trecho sobrepõe um já usado
  historico.py registrar --vod URL --inicio S --fim S --titulo T [--legenda L] [--data AAAA-MM-DD] [--hora HH:MM] [--status enviado|postado|descartado]
  historico.py relatorio [--data AAAA-MM-DD]                   # escreve relatorios/AAAA-MM-DD.md
"""
import argparse, json, os, re, sys, datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ = os.path.join(RAIZ, "historico.json")
MARGEM_S = 5  # trechos a menos de 5 s de distância contam como repetidos


def vod_id(url):
    m = re.search(r"videos/([0-9a-f-]+)", url or "")
    return m.group(1) if m else (url or "")


def carrega():
    if os.path.exists(ARQ):
        with open(ARQ, encoding="utf-8") as f:
            return json.load(f)
    return {"cortes": []}


def salva(h):
    with open(ARQ, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=2)
        f.write("\n")


def conflito(h, vod, ini, fim):
    v = vod_id(vod)
    for c in h["cortes"]:
        if c["vod"] != v or c.get("status") == "descartado":
            continue
        if ini < c["fim_s"] + MARGEM_S and fim > c["inicio_s"] - MARGEM_S:
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check"); c.add_argument("--vod", required=True); c.add_argument("--trechos", required=True)
    r = sp.add_parser("registrar")
    r.add_argument("--vod", required=True); r.add_argument("--inicio", type=float, required=True)
    r.add_argument("--fim", type=float, required=True); r.add_argument("--titulo", required=True)
    r.add_argument("--legenda", default=""); r.add_argument("--data", default="")
    r.add_argument("--hora", default=""); r.add_argument("--status", default="enviado")
    p = sp.add_parser("relatorio"); p.add_argument("--data", default="")
    a = ap.parse_args()
    h = carrega()

    if a.cmd == "check":
        ruim = 0
        for t in a.trechos.split(","):
            ini, fim = (float(x) for x in t.split("-"))
            c = conflito(h, a.vod, ini, fim)
            if c:
                print(f"REPETIDO {t}: já usado em {c['inicio_s']:.0f}-{c['fim_s']:.0f} ({c['titulo']}, {c.get('status')})")
                ruim += 1
            else:
                print(f"ok {t}")
        sys.exit(1 if ruim else 0)

    if a.cmd == "registrar":
        c = conflito(h, a.vod, a.inicio, a.fim)
        if c and c.get("status") != "descartado":
            print(f"AVISO: sobrepõe {c['titulo']} ({c['inicio_s']:.0f}-{c['fim_s']:.0f})")
        h["cortes"].append({"vod": vod_id(a.vod), "inicio_s": a.inicio, "fim_s": a.fim,
                            "titulo": a.titulo, "legenda": a.legenda, "data": a.data,
                            "hora": a.hora, "status": a.status})
        salva(h); print("registrado"); return

    if a.cmd == "relatorio":
        dia = a.data or datetime.date.today().isoformat()
        itens = sorted([c for c in h["cortes"] if c.get("data") == dia and c.get("status") != "descartado"],
                       key=lambda c: c.get("hora", ""))
        os.makedirs(os.path.join(RAIZ, "relatorios"), exist_ok=True)
        saida = os.path.join(RAIZ, "relatorios", f"{dia}.md")
        with open(saida, "w", encoding="utf-8") as f:
            f.write(f"# Postagens de {dia} (TikTok)\n\n")
            if not itens:
                f.write("Nada agendado para este dia.\n")
            for i, c in enumerate(itens, 1):
                f.write(f"## {i}. {c.get('hora') or 'horário livre'} - {c['titulo']}\n")
                f.write(f"- Live: {c['vod']} ({c['inicio_s']:.0f}-{c['fim_s']:.0f} s)\n")
                f.write(f"- Status: {c.get('status')}\n- Legenda: {c.get('legenda') or '(preencher)'}\n\n")
        print("escrito", saida)


if __name__ == "__main__":
    main()
