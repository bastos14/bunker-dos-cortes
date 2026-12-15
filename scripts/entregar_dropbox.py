#!/usr/bin/env python3
"""Entrega dos cortes aprovados ao Dropbox, no formato combinado com a Muse.

Para cada corte editado (cortes/manifesto.json) e para cada rede de saída do config.yaml
(redes_de_saida: tiktok, shorts) grava 2 arquivos juntos na pasta do app do Dropbox:
  <Projeto>_<Rede>_<AAAA-MM-DD>_<Titulo>.mp4   o vídeo (9:16 já editado)
  <Projeto>_<Rede>_<AAAA-MM-DD>_<Titulo>.txt   Projeto, Rede, data, hora, formato, título, legenda, ...
A data e a hora saem dos horários do config.yaml (entrega.horarios), sempre no próximo horário livre.
Os horários já usados ficam em <agenda_pasta>/agenda.json (no Dropbox, FORA da pasta que a Muse lê).

Não mexe em gate, hashtag obrigatória nem marca d'água: o título já vem do editar.py com a hashtag.
Nunca publica em rede social; só grava arquivos. Sem segredo no log: a configuração do rclone vem do
ambiente (RCLONE_CONFIG) e este script nunca a imprime.

Uso: python3 -I scripts/entregar_dropbox.py --manifesto cortes/manifesto.json [--dry-run PASTA]
Sem RCLONE_CONFIG e sem --dry-run, avisa e sai sem fazer nada (código 0)."""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys, unicodedata
from zoneinfo import ZoneInfo
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validar_proporcao import garantir, tabela

NOME_REDE = {"tiktok": "TikTok", "shorts": "YouTube"}
FORMATO = "Vídeo"


def slug_titulo(titulo, limite=60):
    """CamelCase sem acento, sem espaço e sem caractere especial. Hashtags saem."""
    sem_hash = " ".join(p for p in titulo.split() if not p.startswith("#"))
    ascii_ = unicodedata.normalize("NFKD", sem_hash).encode("ascii", "ignore").decode()
    palavras = re.findall(r"[A-Za-z0-9]+", ascii_)
    s = "".join(p[:1].upper() + p[1:].lower() for p in palavras)[:limite]
    return s or "MomentoDaLive"


def proximos_slots(ocupados, horarios, a_partir, n, tz):
    """n próximos horários livres (a partir de 'a_partir'), em ordem; marca como ocupados."""
    d = a_partir.astimezone(tz).date()
    saida = []
    for _ in range(90):
        for h in horarios:
            hh, mm = (int(x) for x in h.split(":"))
            t = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz)
            chave = t.strftime("%Y-%m-%d %H:%M")
            if t >= a_partir and chave not in ocupados:
                saida.append(t); ocupados.add(chave)
                if len(saida) == n:
                    return saida
        d += dt.timedelta(days=1)
    raise RuntimeError("Sem horário livre nos próximos 90 dias; revise entrega.horarios.")


def monta_txt(rede_id, corte, quando, camp, st):
    rede = NOME_REDE[rede_id]
    titulo = corte["titulo"]
    if rede_id == "shorts" and len(titulo) > 100:
        titulo = titulo[:100].rstrip()
    frase = corte.get("frase") or "Momento da live"
    if rede_id == "shorts":
        legenda = (f"{titulo}\n\nCorte da live de {st.get('nome', '')} ({st.get('canal', '')}). "
                   f"{camp['hashtag_obrigatoria']}").strip()
    else:
        legenda = titulo
    obs = (f"Campanha {st.get('nome', '')}: hashtag no título e marca d'água {camp['marca_dagua_texto']} "
           f"já aplicadas. Origem: {corte.get('vod', '')} a partir de {corte.get('inicio_s', '')} s. "
           f"Frase de abertura: {frase}")
    return (f"Projeto: Bunker dos Cortes\nRede: {rede}\n"
            f"Data de publicação: {quando:%Y-%m-%d}\nHora de publicação: {quando:%H:%M}\n"
            f"Formato: {FORMATO}\nTítulo: {titulo}\nLegenda: {legenda}\n"
            f"Hashtags: {camp['hashtag_obrigatoria']}\nTags / menções: nenhuma\nCTA: nenhum\n"
            f"Observação: {obs}\n")


def nome_base(rede_id, quando, titulo, usados):
    """Nome sem repetir nenhum já usado (nem em rodadas anteriores): repetido ganha _2, _3..."""
    base = f"BunkerDosCortes_{NOME_REDE[rede_id]}_{quando:%Y-%m-%d}_{slug_titulo(titulo)}"
    if base in usados:
        n = 2
        while f"{base}_{n}" in usados:
            n += 1
        base = f"{base}_{n}"
    usados.add(base)
    return base


def rclone(args, cfg_env):
    subprocess.run(["rclone", *args], check=True, env=cfg_env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifesto", default="cortes/manifesto.json")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--streamers", default="streamers.yaml")
    ap.add_argument("--streamer", default="allanstag")
    ap.add_argument("--saida", default="entrega.txt", help="resumo legível da entrega")
    ap.add_argument("--dry-run", default=None, metavar="PASTA", help="grava numa pasta local em vez do Dropbox")
    a = ap.parse_args()

    if not a.dry_run and not os.environ.get("RCLONE_CONFIG"):
        print("::warning::Sem RCLONE_CONFIG (segredo RCLONE_CONF não cadastrado): entrega ao Dropbox pulada.")
        return 0

    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    st = yaml.safe_load(open(a.streamers, encoding="utf-8"))["streamers"][a.streamer]
    camp, ent = cfg["campanha"], cfg["entrega"]
    larg, alt = cfg["edicao"]["largura"], cfg["edicao"]["altura"]
    redes = cfg["redes_de_saida"]
    for r in redes:
        if r not in NOME_REDE:
            sys.exit(f"::error::Rede '{r}' sem nome definido em NOME_REDE.")
    if len(ent["horarios"]) > cfg["publicacao"]["max_cortes_por_dia_por_rede"]:
        sys.exit("::error::entrega.horarios tem mais horários que max_cortes_por_dia_por_rede.")
    tz = ZoneInfo(ent["fuso"])
    agora = dt.datetime.now(tz) + dt.timedelta(minutes=ent["antecedencia_min"])
    cortes = json.load(open(a.manifesto, encoding="utf-8"))
    if not cortes:
        print("Nenhum corte no manifesto; nada a entregar.")
        return 0

    cfg_env = dict(os.environ)
    base_remota = f"{ent['remote']}:"
    pasta_muse, pasta_agenda = ent["pasta_muse"], ent["agenda_pasta"]
    trab = "tmp_entrega"
    shutil.rmtree(trab, ignore_errors=True); os.makedirs(trab)
    ag_local = os.path.join(trab, "agenda.json")

    # agenda (horários já usados), guardada no Dropbox fora da pasta da Muse
    if a.dry_run:
        os.makedirs(a.dry_run, exist_ok=True)
        ag_origem = os.path.join(a.dry_run, pasta_agenda, "agenda.json")
        if os.path.exists(ag_origem):
            shutil.copy(ag_origem, ag_local)
    else:
        subprocess.run(["rclone", "copyto", f"{base_remota}{pasta_agenda}/agenda.json", ag_local],
                       env=cfg_env, stderr=subprocess.DEVNULL)  # pode não existir ainda
    agenda = json.load(open(ag_local, encoding="utf-8")) if os.path.exists(ag_local) else {}

    linhas, usados = [], set(agenda.get("_nomes", []))
    conferencia, reprovados = [], []
    try:
        for c in sorted(cortes, key=lambda x: x["id"]):
            # Trava de proporção: 1080x1920, SAR 1:1, DAR 9:16 (contêiner e bitstream). Reprovado = não entrega,
            # nem em nenhuma rede. Tenta consertar sem reencodar (numa cópia) e confere de novo.
            copia = os.path.join(trab, f"conferido_{c['id']:02d}.mp4")
            shutil.copy(c["arquivo"], copia)
            try:
                ok, d, fix = garantir(copia, larg, alt)
            except Exception as e:   # ffprobe/ffmpeg falhou: arquivo ilegível também não segue
                ok, d, fix = False, {"largura": "?", "altura": "?", "sar": "?", "dar": "?", "sar_bitstream": str(e)[:13]}, False
            conferencia.append((os.path.basename(c["arquivo"]), d, ok, fix))
            if not ok:
                reprovados.append(c["id"])
                print(f"::error::corte {c['id']:02d} reprovado na proporção; NÃO entregue.")
                continue
            for rede_id in redes:
                ocupados = set(agenda.get(rede_id, []))
                quando = proximos_slots(ocupados, ent["horarios"], agora, 1, tz)[0]
                base = nome_base(rede_id, quando, c["titulo"], usados)
                mp4, txt = os.path.join(trab, base + ".mp4"), os.path.join(trab, base + ".txt")
                shutil.copy(copia, mp4)
                open(txt, "w", encoding="utf-8").write(monta_txt(rede_id, c, quando, camp, st))
                if a.dry_run:
                    destino = os.path.join(a.dry_run, pasta_muse)
                    os.makedirs(destino, exist_ok=True)
                    shutil.copy(mp4, destino); shutil.copy(txt, destino)
                else:
                    # o .txt vai por último: a Muse só vê a legenda quando o vídeo já está inteiro
                    rclone(["copyto", "--immutable", mp4, f"{base_remota}{pasta_muse}/{base}.mp4"], cfg_env)
                    rclone(["copyto", "--immutable", txt, f"{base_remota}{pasta_muse}/{base}.txt"], cfg_env)
                agenda.setdefault(rede_id, []).append(quando.strftime("%Y-%m-%d %H:%M"))
                linhas.append(f"corte {c['id']:02d} -> {NOME_REDE[rede_id]} {quando:%Y-%m-%d %H:%M}  {base}")
    finally:
        agenda["_nomes"] = sorted(usados)
        json.dump(agenda, open(ag_local, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if a.dry_run:
            os.makedirs(os.path.join(a.dry_run, pasta_agenda), exist_ok=True)
            shutil.copy(ag_local, os.path.join(a.dry_run, pasta_agenda, "agenda.json"))
        else:
            subprocess.run(["rclone", "copyto", ag_local, f"{base_remota}{pasta_agenda}/agenda.json"],
                           env=cfg_env)
        shutil.rmtree(trab, ignore_errors=True)

    resumo = "Entregue em Dropbox (pasta do app, 'Bunker de Cortes'):\n" + "\n".join(linhas) + "\n"
    if conferencia:
        resumo += "\nConferência de proporção (esperado 1080x1920, SAR 1:1, DAR 9:16):\n" + tabela(conferencia) + "\n"
    if reprovados:
        resumo += "\nNÃO ENTREGUES (reprovados na proporção): cortes " + ", ".join(f"{i:02d}" for i in reprovados) + "\n"
    open(a.saida, "w", encoding="utf-8").write(resumo)
    print(resumo)
    return 1 if reprovados else 0


if __name__ == "__main__":
    sys.exit(main())
