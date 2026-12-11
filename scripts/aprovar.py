#!/usr/bin/env python3
"""Lê o comentário de aprovação de uma issue de galeria e decide o que o workflow deve fazer.
Entrada (variáveis de ambiente): COMMENT_BODY, ISSUE_BODY, ISSUE_LABELS (JSON com os nomes dos rótulos).
Saída: linhas chave=valor em $GITHUB_OUTPUT (ou stdout): acao = ignorar | erro | ok, msg, vod_url, streamer,
galeria_run, aprovados, modo. Todo valor que vai para o disparo da Fase 3 é validado aqui; falha fechando.
Quem pode comentar já é filtrado no workflow (só o dono do repositório)."""
import json, os, re, sys

VOD_RE = re.compile(r"^https://(?:www\.)?(?:kick\.com/[A-Za-z0-9_-]{1,40}/videos/[A-Za-z0-9-]{8,64}|twitch\.tv/videos/\d{5,15})$")
STREAMER_RE = re.compile(r"^[a-z0-9_]{1,40}$")
RUN_RE = re.compile(r"^\d{1,20}$")
META_RE = re.compile(r"<!--\s*cortes-meta\s+(\{.*?\})\s*-->", re.S)
APROVO_RE = re.compile(r"^aprovo\s+(todos|\d{1,3}(?:[\s,]+\d{1,3})*)(?:\s+(gta|irl|auto))?\s*[.!]?$")
MODOS = ("auto", "gta", "irl")
AJUDA = "Use `aprovo 1,3,5` (números da tabela) ou `aprovo todos`; para trocar o layout, termine com `gta` ou `irl` (ex.: `aprovo 1,3 irl`)."

def decide(comentario, corpo_issue, rotulos):
    c = " ".join((comentario or "").strip().lower().split())
    if not c.startswith("aprov"):
        return {"acao": "ignorar"}
    if "aprovado" in rotulos:
        return {"acao": "erro", "msg": "Esta galeria já foi aprovada. Para outros cortes do mesmo VOD, rode a galeria de novo."}
    m = APROVO_RE.match(c)
    if not m:
        return {"acao": "erro", "msg": "Não entendi o comentário. " + AJUDA}
    achado = META_RE.search(corpo_issue or "")
    if not achado:
        return {"acao": "erro", "msg": "Não encontrei os dados da galeria nesta issue (bloco cortes-meta)."}
    try:
        meta = json.loads(achado.group(1))
        vod, streamer, run = str(meta["vod_url"]), str(meta["streamer"]), str(meta["galeria_run"])
        ids_validos = {int(x) for x in meta["ids"]}
        modo = str(meta.get("modo") or "auto")   # issues antigas não têm o campo
    except (ValueError, KeyError, TypeError):
        return {"acao": "erro", "msg": "Os dados da galeria nesta issue estão ilegíveis."}
    if not (VOD_RE.match(vod) and STREAMER_RE.match(streamer) and RUN_RE.match(run) and ids_validos and modo in MODOS):
        return {"acao": "erro", "msg": "Os dados da galeria nesta issue não passaram na validação (VOD, streamer ou execução)."}
    if m.group(1) == "todos":
        aprovados = "todos"
    else:
        pedidos = [int(x) for x in re.split(r"[\s,]+", m.group(1))]
        fora = sorted(set(pedidos) - ids_validos)
        if fora:
            return {"acao": "erro", "msg": f"Os números {', '.join(map(str, fora))} não existem nesta galeria (vão de {min(ids_validos)} a {max(ids_validos)})."}
        aprovados = ",".join(str(i) for i in sorted(set(pedidos)))
    modo = m.group(2) or modo   # o que vier no comentário vale mais que o da galeria
    return {"acao": "ok", "vod_url": vod, "streamer": streamer, "galeria_run": run, "aprovados": aprovados, "modo": modo}

def main():
    try:
        rotulos = json.loads(os.environ.get("ISSUE_LABELS", "[]"))
    except ValueError:
        rotulos = []
    r = decide(os.environ.get("COMMENT_BODY", ""), os.environ.get("ISSUE_BODY", ""), rotulos)
    destino = os.environ.get("GITHUB_OUTPUT")
    saida = open(destino, "a", encoding="utf-8") if destino else sys.stdout
    for k, v in r.items():
        saida.write(f"{k}={' '.join(str(v).split())}\n")
    print(f"acao={r['acao']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
