#!/usr/bin/env python3
"""Fase 3: edição final 9:16 dos cortes aprovados.
Tela dividida (streamer em cima / jogo embaixo), frase de abertura no meio, marca d'água do campeonato o corte todo
e legenda palavra a palavra (Whisper maior). Logo própria só se config marcar ativa=true (hoje DESLIGADA)."""
import argparse, json, os, re, subprocess, sys, textwrap
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from picos import le_audio, compila_gatilhos, pontos_texto

def ass_t(t):
    t = max(t, 0); h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

PALAVROES = re.compile(r"^(caralh\w*|porra\w*|fod\w*|fud\w*|put[ao]s?|buceta\w*|merda\w*|cacete\w*|cuz[aã]o)$", re.I)

EN_STOP = set("the a an is are was were be been this that these those you your i me my we our they them he she it its and or but if so to of in on at for with from not no yes do does did have has had will would can could should what who why how when where there here just like get got go going come know think want need see look let join club illegal american library freely".split())

def es_ingles(texto):
    """Fala do jogo em inglês não vira legenda (regra 12: legendas só em português)."""
    pal = [re.sub(r"[^a-z]", "", w.lower()) for w in texto.split()]
    pal = [w for w in pal if w]
    return len(pal) >= 3 and sum(w in EN_STOP for w in pal) / len(pal) >= 0.4

def censura(w):
    """Esconde palavrão na legenda queimada (mantém a 1ª letra): 'caralho' -> 'C******'."""
    s = re.sub(r"[^\wÀ-ÿ]", "", w)
    if s and PALAVROES.match(s):
        return w.replace(s, s[0] + "*" * (len(s) - 1))
    return w

def limpa(t):
    return re.sub(r"[{}\\]", "", t).strip()

def transcreve(video, modelo):
    from faster_whisper import WhisperModel
    x = le_audio(video)
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(x, language="pt", vad_filter=True, beam_size=5, word_timestamps=True,
                           condition_on_previous_text=False)
    out = []
    for s in segs:
        out.append({"inicio": float(s.start), "fim": float(s.end), "texto": s.text.strip(),
                    "palavras": [{"w": limpa(w.word), "i": float(w.start), "f": float(w.end)} for w in (s.words or []) if limpa(w.word)]})
    return out

def escolhe_frase(segs, gat, max_pal):
    melhor, nota = None, -1
    for s in segs:
        if len(s["texto"].split()) < 3 or any(PALAVROES.match(re.sub(r"[^\wÀ-ÿ]", "", w)) for w in s["texto"].split()):
            continue   # frase de abertura nunca leva palavrão
        pts, _ = pontos_texto(s["texto"], gat)
        pts += min(len(s["texto"].split()), 12) * 0.02 - s["inicio"] * 0.005   # desempate: mais cedo e mais completa
        if pts > nota:
            melhor, nota = s, pts
    if not melhor:
        return ""
    pal = melhor["texto"].replace("...", " ").split()[:max_pal]
    return " ".join(pal).rstrip(",;:-")

def quebra(frase, larg=24):
    return r"\N".join(textwrap.wrap(frase.upper(), larg)[:3])

def gera_ass(cfg, ed, segs, frase, dur, marca, desloc=0.0, logo=False):
    W, H, top = ed["largura"], ed["altura"], ed["topo_altura"]
    fonte, dest = ed["fonte"], ed["legenda_cor_destaque"]
    pal = ed["paleta_bgr"]
    linhas = [f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Legenda,{fonte},76,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,7,0,2,40,40,{ed['legenda_margem_inferior']},1
Style: Frase,Bungee,{ed.get("frase_tamanho", 62)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00{pal["rosa"]},0,0,0,0,100,100,0,0,1,0,{ed.get("frase_sombra", 6)},5,40,40,0,1
Style: Marca,{fonte},46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,5,0,8,40,40,0,1

[Events]
Format: Layer,Start,End,Name,Style,MarginL,MarginR,MarginV,Effect,Text"""]
    fim = ass_t(dur)
    if marca:
        linhas.append(f"Dialogue: 2,{ass_t(0)},{fim},,Marca,0,0,0,,{{\\pos({W//2},{ed['marca_dagua_y']})}}{marca}")
    if frase:
        cx = W // 2 + (ed.get("logo_largura", 200) // 2 + 20 if logo else 0)
        linhas_f = textwrap.wrap(frase.upper(), 14 if logo else 19)[:3]
        lh = ed.get("frase_entrelinha", 68)
        for i, ln in enumerate(linhas_f):
            y = top + (i - (len(linhas_f) - 1) / 2) * lh
            linhas.append(f"Dialogue: 1,{ass_t(0)},{fim},,Frase,0,0,0,,{{\\pos({cx},{y:.0f})}}{ln}")
    n = ed["legenda_palavras_por_bloco"]
    cens = ed.get("censurar_palavroes", True)
    pal = [{**p, "w": censura(p["w"]) if cens else p["w"], "i": max(0.0, p["i"] + desloc), "f": max(0.0, p["f"] + desloc)}
           for s in segs if not es_ingles(s["texto"]) for p in s["palavras"]]
    blocos, atual = [], []
    for p in pal:
        if atual and (len(atual) >= n or p["i"] - atual[-1]["f"] > 0.8):
            blocos.append(atual); atual = []
        atual.append(p)
        if re.search(r"[.!?]$", p["w"]):
            blocos.append(atual); atual = []
    if atual:
        blocos.append(atual)
    for bi, b in enumerate(blocos):
        prox = blocos[bi + 1][0]["i"] if bi + 1 < len(blocos) else dur
        for k, p in enumerate(b):
            ini = p["i"]
            f = b[k + 1]["i"] if k + 1 < len(b) else min(p["f"] + 0.15, prox, dur)
            if f <= ini:
                continue
            txt = " ".join((f"{{\\c&H{dest}&}}{q['w'].upper()}{{\\c&HFFFFFF&}}" if j == k else q["w"].upper()) for j, q in enumerate(b))
            nchar = len(" ".join(q["w"] for q in b))
            fs = int(min(76, 980 / (0.66 * max(nchar, 1))))   # bloco longo diminui a fonte para caber na largura (1080 px)
            tam = f"{{\\fs{fs}}}" if fs < 76 else ""
            linhas.append(f"Dialogue: 0,{ass_t(ini)},{ass_t(f)},,Legenda,0,0,0,,{tam}{txt}")
    return "\n".join(linhas) + "\n"

def sonda(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", video], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return d["streams"][0]["width"], d["streams"][0]["height"], float(d["format"]["duration"])

def inicios(video):
    """start_time (s) de cada stream: diagnóstico de dessincronia entre vídeo e áudio."""
    out = {}
    for s in ("v", "a"):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", f"{s}:0", "-show_entries", "stream=start_time",
                            "-of", "csv=p=0", video], capture_output=True, text=True)
        try:
            out[s] = float(r.stdout.strip().splitlines()[0])
        except (ValueError, IndexError):
            out[s] = None
    return out

def par(v):
    return int(v) // 2 * 2

def camera_do_trecho(lay, inicio_s, vod=""):
    """Períodos de câmera valem só para o VOD indicado em 'vod' (id no link). Sem 'vod', valem para todos."""
    for per in lay.get("camera_periodos") or []:
        if per.get("vod") and per["vod"] not in (vod or ""):
            continue
        if inicio_s < per["ate_s"]:
            return per["camera"]
    return lay["camera"]

def filtro_audio(ed):
    """audio_atraso_s > 0 atrasa o áudio (boca aparece ANTES do som); < 0 adianta (boca DEPOIS do som)."""
    d = float(ed.get("audio_atraso_s", 0) or 0)
    pre = ""
    if d > 0:
        pre = f"adelay={int(d*1000)}|{int(d*1000)},"
    elif d < 0:
        pre = f"atrim=start={-d:.3f},asetpts=PTS-STARTPTS,"
    return pre + "loudnorm=I=-16:TP=-1.5:LRA=11"

def borda_util(video, iw, ih):
    """Detecta barras pretas nas bordas (ex.: 10 px no rodapé). Só aplica se a barra tiver >= 4 px e a área útil >= 60%."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", "1", "-t", "4", "-i", video, "-vf", "cropdetect=limit=16:round=2:reset=0",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    if not m:
        return None
    w, h, x, y = (int(v) for v in m[-1])
    if w * h < 0.6 * iw * ih or (iw - w < 4 and ih - h < 4):
        return None
    return w, h, x, y

def _borda_v(a, x, y0, y1, lim=22):
    return max((abs(a[y0:y1, x + k - 3].astype(int) - a[y0:y1, x + k + 3].astype(int)) > lim).mean() for k in range(-3, 4))

def _borda_h(a, y, x0, x1, lim=22):
    return max((abs(a[y + k - 3, x0:x1].astype(int) - a[y + k + 3, x0:x1].astype(int)) > lim).mean() for k in range(-3, 4))

def minicam_por_amostra(video, mc, crop=None, fps=2, larg=960):
    """True/False por amostra: a minicâmera está na tela? Procura as bordas RETAS do retângulo (direita e base) nas posições
    calibradas pelo print da live; cena comum quase nunca tem borda reta no mesmo lugar por 60% da altura."""
    import numpy as np
    iw, ih, _ = sonda(video)
    cw, ch = (crop[0], crop[1]) if crop else (iw, ih)
    alt = par(larg * ch / cw)
    cr = f"crop={crop[0]}:{crop[1]}:{crop[2]}:{crop[3]}," if crop else ""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf", f"{cr}fps={fps},scale={larg}:{alt},format=gray",
                        "-f", "rawvideo", "-"], capture_output=True, check=True)
    q = np.frombuffer(r.stdout, dtype=np.uint8)
    n = len(q) // (larg * alt)
    fr = q[: n * larg * alt].reshape(n, alt, larg)
    X = lambda f: int(f * larg); Y = lambda f: int(f * alt)
    jd, jb = mc.get("janela_dir", 0.015), mc.get("janela_base", 0.02)
    out = []
    for a in fr:
        d, xd = max((_borda_v(a, x, Y(mc["y"] + 0.07), Y(mc["borda_base"] - 0.07)), x)
                    for x in range(X(mc["borda_dir"] - jd), X(mc["borda_dir"] + jd) + 1))
        bb, yb = max((_borda_h(a, y, X(mc["x"] + 0.03), X(mc["borda_dir"] - 0.03)), y)
                     for y in range(Y(mc["borda_base"] - jb), min(Y(mc["borda_base"] + jb), alt - 7) + 1))
        out.append((d >= 0.6 and bb >= 0.5, xd / larg, yb / alt))
    return out

def tipo_do_corte(video, ir):
    """'pip' = minicâmera o corte todo | 'cheio' = sem minicâmera o corte todo | 'misto' = trocou no meio (cai no seguro: quadro inteiro).
    Devolve também a posição MEDIDA da borda direita e da base da minicâmera (varia um pouco de live para live)."""
    iw, ih, _ = sonda(video)
    am = minicam_por_amostra(video, ir["minicam"], borda_util(video, iw, ih))
    if not am:
        return "cheio", 0.0, None
    import statistics
    bruto = [x[0] for x in am]
    h = 3   # maioria numa janela de 7 amostras (~3,5 s): ignora oscilação do detector, mantém trocas reais de layout
    suave = [sum(bruto[max(0, i - h): i + h + 1]) * 2 > len(bruto[max(0, i - h): i + h + 1]) for i in range(len(bruto))]
    f = sum(suave) / len(suave)
    com = [x for x, ok in zip(am, suave) if ok]
    geo = (statistics.median(x[1] for x in com), ir["minicam"]["borda_base"]) if com else None   # só a borda direita é medida
    return ("pip" if f >= 0.9 else "cheio" if f <= 0.1 else "misto"), f, geo

def grafo_irl_pip(video, ed, ir, geo=None):
    """Minicâmera ampliada em cima, cena principal (sem a área da minicâmera) embaixo, como o layout do GTA."""
    W, H, top = ed["largura"], ed["altura"], ed["topo_altura"]
    bot = H - top
    iw, ih, _ = sonda(video)
    b = borda_util(video, iw, ih)
    fw, fh, fx, fy = b if b else (iw, ih, 0, 0)
    m = ir["minicam"]
    bd, bb = geo if geo else (m["borda_dir"], m["borda_base"])   # posição medida neste corte
    mx, my = par(m["x"] * fw + m["pad"] * fw), par(m["y"] * fh + m["pad"] * fh)
    mw, mh = par((bd - m["x"] - 2 * m["pad"]) * fw), par((bb - m["y"] - 2 * m["pad"]) * fh)
    sx = par((bd + 0.008) * fw); sw = par(fw - sx)
    return (f"[0:v]crop={fw}:{fh}:{fx}:{fy},split=2[a][b];"
            f"[a]crop={mw}:{mh}:{mx}:{my},scale={W}:{top}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{top},unsharp=5:5:0.7[t];"
            f"[b]crop={sw}:{fh}:{sx}:0,scale={W}:{bot}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{bot}[g];"
            f"[t][g]vstack[v]")

def grafo_irl(video, ed, ir, inteiro=False):
    """IRL sem minicâmera: quadro ampliado 4:3 (corta as laterais; cheio_x = posição do recorte) centralizado sobre fundo desfocado."""
    W, H = ed["largura"], ed["altura"]
    iw, ih, _ = sonda(video)
    b = borda_util(video, iw, ih)
    cr = f"crop={b[0]}:{b[1]}:{b[2]}:{b[3]}," if b else ""
    bw, bh = W // 4, H // 4
    return (f"[0:v]{cr}split=2[a][b];"
            f"[a]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},boxblur={ir.get('desfoque', '8:3')},"
            f"eq=brightness={ir.get('brilho', -0.12)}:saturation=1.1,scale={W}:{H}:flags=bicubic[bg];"
            + (f"[b]scale={W}:-2:flags=lanczos[fg];" if inteiro else
               f"[b]scale=-2:{ir['cheio_altura']}:flags=lanczos,crop={W}:{ir['cheio_altura']}:(iw-{W})*{ir.get('cheio_x', 0.5)}:0[fg];") +
            f"[bg][fg]overlay=0:{ir['video_y']}[v]")

def renderiza(video, ass, saida, lay, ed, logo, inicio_s=0, max_s=None, vod="", ir=None, tipo="cheio", geo=None):
    W, H, top = ed["largura"], ed["altura"], ed["topo_altura"]
    bot = H - top
    iw, ih, _ = sonda(video)
    if ir:
        g = grafo_irl_pip(video, ed, ir, geo) if tipo == "pip" else grafo_irl(video, ed, ir, inteiro=(tipo == "misto"))
    else:
        c = camera_do_trecho(lay, inicio_s, vod); j = lay["jogo"]
        cw, ch = par(c["w"] * iw), par(c["h"] * ih)
        cx, cy = par(c["x"] * iw), par(c["y"] * ih)
        jh = par(j.get("h", 1.0) * ih); jw = min(par(jh * W / bot), iw)
        jx, jy = min(par(j["x"] * iw), iw - jw), par(j.get("y", 0.0) * ih)
        g = (f"[0:v]split=2[a][b];"
             f"[a]crop={cw}:{ch}:{cx}:{cy},scale={W}:{top}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{top},unsharp=5:5:0.7[t];"
             f"[b]crop={jw}:{jh}:{jx}:{jy},scale={W}:{bot}:force_original_aspect_ratio=increase,crop={W}:{bot}[g];"
             f"[t][g]vstack[v]")
    ent = ["-i", video]
    pal = ed["paleta"]; bh = ed.get("faixa_altura", 230); y0 = top - bh // 2
    g += (f";[v]drawbox=x=0:y={y0}:w={W}:h={bh}:color=0x{pal['fundo']}@0.94:t=fill,"
          f"drawbox=x=0:y={y0}:w={W}:h=7:color=0x{pal['ciano']}:t=fill,"
          f"drawbox=x=0:y={y0 + bh - 7}:w={W}:h=7:color=0x{pal['rosa']}:t=fill[v]")
    if logo:
        lw = ed.get("logo_largura", 200)
        ent += ["-i", logo]
        g += f";[1:v]scale={lw}:{lw}:flags=lanczos[l];[v][l]overlay=44:{top}-h/2[v]"
    g += f";[v]ass={ass}[o]"
    lim = ["-t", str(max_s)] if max_s else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ent, *lim, "-filter_complex", g, "-map", "[o]", "-map", "0:a?",
                    "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", str(ed["crf"]), "-pix_fmt", "yuv420p",
                    "-af", filtro_audio(ed), "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", saida], check=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--picos", default="", help="galeria/picos_final.json")
    ap.add_argument("--aprovados", default="todos", help="ids separados por vírgula ou 'todos'")
    ap.add_argument("--vod", required=True); ap.add_argument("--streamer", default="allanstag")
    ap.add_argument("--saida", default="cortes"); ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--altura-max", type=int, default=1080, help="altura máxima do vídeo baixado (teste: 480)")
    ap.add_argument("--atrasos", default="", help="calibração: lista de audio_atraso_s (ex: -0.2,0,0.2); gera 14 s de cada")
    ap.add_argument("--com-logo", action="store_true", help="força a logo própria (teste); sem isso vale config marca_dagua_propria.ativa")
    ap.add_argument("--trechos", default="", help="alternativa à galeria: lista inicio-fim em segundos do VOD (ex: 11460-11495,21474-21509)")
    ap.add_argument("--modo", choices=["gta", "irl"], default="gta", help="gta = câmera em cima + jogo embaixo; irl = quadro inteiro sobre fundo desfocado")
    ap.add_argument("--streamers", default="streamers.yaml"); ap.add_argument("--titulos", default="titulos.yaml")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    st = yaml.safe_load(open(a.streamers, encoding="utf-8"))["streamers"][a.streamer]
    lay = st["layout"]; ed = cfg["edicao"]; camp = dict(cfg["campanha"])
    rc = st.get("regras_da_campanha") or {}   # hashtag e marca d'água valem por streamer/campeonato
    if rc.get("hashtag_no_titulo"): camp["hashtag_obrigatoria"] = rc["hashtag_no_titulo"]
    if "marca_dagua_obrigatoria" in rc: camp["marca_dagua_texto"] = rc["marca_dagua_obrigatoria"] or ""   # vazio = sem marca d'água
    ir = None
    if a.modo == "irl":   # a faixa do título fica logo acima do vídeo; a marca d'água acima da faixa
        ir = cfg["edicao_irl"]
        ed_base = ed
        ed_irl = {**ed, "topo_altura": ir["video_y"] - ed.get("faixa_altura", 230) // 2, "marca_dagua_y": ir["marca_dagua_y"]}
        ed_pip = {**ed, "topo_altura": ir["pip_topo"]}   # como o GTA: faixa na divisória, marca d'água no topo
    manual = yaml.safe_load(open(a.titulos, encoding="utf-8")) or {} if os.path.exists(a.titulos) else {}
    gat = compila_gatilhos(cfg["picos"]["palavras_gatilho"])
    logo = None
    mp = cfg.get("marca_dagua_propria", {})
    if (mp.get("ativa") or a.com_logo) and os.path.exists(mp["arquivo"]):
        logo = mp["arquivo"]
    if a.trechos.strip():
        picos = []
        for k, par_ in enumerate(a.trechos.split(","), 1):
            i0, f0 = (float(x) for x in par_.split("-"))
            picos.append({"id": k, "inicio_s": i0, "fim_s": f0, "duracao_s": f0 - i0, "inicio_hms": f"{int(i0)//3600:02d}:{int(i0)%3600//60:02d}:{int(i0)%60:02d}",
                          "nota": None, "motivo": "trecho escolhido manualmente"})
    else:
        picos = json.load(open(a.picos, encoding="utf-8"))["top"]
    ids = None if a.aprovados.strip().lower() == "todos" else {int(x) for x in a.aprovados.split(",") if x.strip()}
    os.makedirs(a.saida, exist_ok=True); os.makedirs("tmp", exist_ok=True)
    manifesto = []
    for p in picos:
        if ids is not None and p["id"] not in ids:
            continue
        n = f"{p['id']:02d}"; bruto = f"tmp/{n}.mp4"
        print(f"== corte {n}: {p['inicio_hms']} ({p['duracao_s']:.0f}s)", flush=True)
        for f in os.listdir("tmp"):
            if f.startswith(n + "."):
                os.remove(os.path.join("tmp", f))
        subprocess.run(["yt-dlp", "--no-playlist", "--quiet", "--force-keyframes-at-cuts",
                        "--download-sections", f"*{int(p['inicio_s'])}-{int(p['fim_s'])}",
                        "-f", f"b[height<={a.altura_max}]/bv*[height<={a.altura_max}]+ba/best", "--merge-output-format", "mp4",
                        "-o", f"tmp/{n}.%(ext)s", a.vod], check=True)
        _, _, dur = sonda(bruto)
        print(f"   start_time vídeo/áudio: {inicios(bruto)} | formato baixado: {os.path.getsize(bruto)//1024} KB", flush=True)
        tipo, geo = "cheio", None
        if ir:
            tipo, frac, geo = tipo_do_corte(bruto, ir)
            ed = ed_pip if tipo == "pip" else ed_irl
            print(f"   layout IRL do corte: {tipo} (minicâmera em {frac:.0%} das amostras)", flush=True)
        segs = transcreve(bruto, ed["whisper_modelo_legenda"])
        frase = limpa(str(manual.get(str(int(p["inicio_s"])), ""))) or escolhe_frase(segs, gat, ed["frase_max_palavras"])
        if a.atrasos.strip():
            for d in [float(x) for x in a.atrasos.split(",") if x.strip()]:
                ed2 = {**ed, "audio_atraso_s": d}
                assd = f"tmp/{n}_{d:+.2f}.ass"
                open(assd, "w", encoding="utf-8").write(gera_ass(cfg, ed2, segs, frase, dur, camp["marca_dagua_texto"], desloc=d, logo=bool(logo)))
                renderiza(bruto, assd, f"{a.saida}/calibra_{n}_atraso{d:+.2f}.mp4", lay, ed2, logo, p["inicio_s"], max_s=14, vod=a.vod, ir=ir, tipo=tipo, geo=geo)
            os.remove(bruto)
            continue
        ass = f"tmp/{n}.ass"
        open(ass, "w", encoding="utf-8").write(gera_ass(cfg, ed, segs, frase, dur, camp["marca_dagua_texto"],
                                                        desloc=float(ed.get("audio_atraso_s", 0) or 0), logo=bool(logo)))
        out = f"{a.saida}/corte_{n}.mp4"
        renderiza(bruto, ass, out, lay, ed, logo, p["inicio_s"], vod=a.vod, ir=ir, tipo=tipo, geo=geo)
        titulo = (frase[:1].upper() + frase[1:] if frase else "Momento da live") + " " + camp["hashtag_obrigatoria"]
        manifesto.append({"id": p["id"], "arquivo": out, "vod": a.vod, "inicio_s": p["inicio_s"], "fim_s": p["fim_s"],
                          "duracao_s": round(dur, 1), "frase": frase, "titulo": titulo, "nota": p.get("nota"),
                          "motivo": p.get("motivo"), "logo_propria": bool(logo), "modo": a.modo, "layout_irl": tipo if ir else None,
                          "texto": " ".join(s["texto"] for s in segs)})
        os.remove(bruto)
    json.dump(manifesto, open(f"{a.saida}/manifesto.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"{'id':>3} {'dur':>5}  frase de abertura | título")
    for m in manifesto:
        print(f"{m['id']:>3} {m['duracao_s']:>5}  {m['frase']} | {m['titulo']}")

if __name__ == "__main__":
    main()
