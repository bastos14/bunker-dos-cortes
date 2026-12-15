#!/usr/bin/env python3
"""Confere (e, se preciso, conserta sem reencodar) a proporção dos cortes verticais.

Todo corte entregue precisa sair 1080x1920, sample_aspect_ratio 1:1 e display_aspect_ratio 9:16,
tanto no contêiner quanto no bitstream H.264. Motivo (15/12/2026): cortes 1080x1920 com SAR 256:81
(DAR 16:9) foram lidos pelo YouTube como vídeo horizontal comum, não como Short. Corrigir só o
metadado do contêiner NÃO basta: o SAR gravado no bitstream também precisa ser 1:1.

Uso:  python3 -I scripts/validar_proporcao.py ARQ.mp4 [ARQ2.mp4 ...] [--corrigir] [--largura 1080 --altura 1920]
Saída: tabela (arquivo, resolução, SAR, DAR, SAR no bitstream, aprovado/reprovado). Código 1 se algum reprovar.
Como biblioteca: sonda(), aprovado(), corrigir(), garantir(), tabela()."""
import argparse, json, os, subprocess, sys, tempfile

SAR_OK, DAR_OK = "1:1", "9:16"


def sonda(caminho):
    """Lê largura, altura, SAR e DAR do contêiner e o SAR do primeiro quadro (o que está no bitstream)."""
    def ffprobe(*args):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", *args, "-of", "json", caminho],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffprobe falhou em {caminho}: {r.stderr.strip()}")
        return json.loads(r.stdout or "{}")
    s = (ffprobe("-show_entries", "stream=width,height,sample_aspect_ratio,display_aspect_ratio").get("streams") or [{}])[0]
    f = (ffprobe("-read_intervals", "%+#1", "-show_entries", "frame=sample_aspect_ratio").get("frames") or [{}])[0]
    return {"largura": s.get("width"), "altura": s.get("height"),
            "sar": s.get("sample_aspect_ratio", "N/A"), "dar": s.get("display_aspect_ratio", "N/A"),
            "sar_bitstream": f.get("sample_aspect_ratio", "N/A")}


def aprovado(d, largura=1080, altura=1920):
    return (d["largura"] == largura and d["altura"] == altura and d["sar"] == SAR_OK
            and d["dar"] == DAR_OK and d["sar_bitstream"] == SAR_OK)


def corrigir(caminho):
    """Remux sem reencodar: SAR 1:1 no bitstream (h264_metadata) e DAR 9:16 no contêiner. Substitui o arquivo."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, tmp = tempfile.mkstemp(suffix=".mp4", dir=pasta); os.close(fd)
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-map", "0", "-c", "copy",
                        "-bsf:v", "h264_metadata=sample_aspect_ratio=1/1", "-aspect", DAR_OK,
                        "-movflags", "+faststart", tmp], check=True)
        os.replace(tmp, caminho)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def garantir(caminho, largura=1080, altura=1920, consertar=True):
    """Confere; se reprovar e consertar=True, conserta e confere de novo. Devolve (aprovado, dados, consertado)."""
    d = sonda(caminho)
    if aprovado(d, largura, altura):
        return True, d, False
    if not consertar or (d["largura"], d["altura"]) != (largura, altura):
        return False, d, False   # resolução errada não se conserta por remux
    corrigir(caminho)
    d2 = sonda(caminho)
    return aprovado(d2, largura, altura), d2, True


def tabela(linhas):
    """linhas: [(nome, dados, aprovado, consertado)] -> texto legível."""
    cab = f"{'arquivo':<60} {'resolução':>10} {'SAR':>6} {'DAR':>6} {'SAR bitstream':>13}  resultado"
    out = [cab]
    for nome, d, ok, fix in linhas:
        res = f"{d['largura']}x{d['altura']}"
        r = ("APROVADO" if ok else "REPROVADO") + (" (corrigido)" if fix and ok else "")
        out.append(f"{nome[:60]:<60} {res:>10} {d['sar']:>6} {d['dar']:>6} {d['sar_bitstream']:>13}  {r}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivos", nargs="+")
    ap.add_argument("--corrigir", action="store_true", help="tenta consertar (sem reencodar) os reprovados")
    ap.add_argument("--largura", type=int, default=1080); ap.add_argument("--altura", type=int, default=1920)
    a = ap.parse_args()
    linhas = []
    for arq in a.arquivos:
        ok, d, fix = garantir(arq, a.largura, a.altura, consertar=a.corrigir)
        linhas.append((os.path.basename(arq), d, ok, fix))
    print(tabela(linhas))
    return 0 if all(ok for _, _, ok, _ in linhas) else 1


if __name__ == "__main__":
    sys.exit(main())
