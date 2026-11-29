"""Avaliador de clonagem de voz.

Compara áudios gerados por um modelo de voz com gravações reais da mesma pessoa.
As gravações reais servem de régua: cada medida do áudio gerado é comparada com
a variação natural que a própria voz real apresenta entre um trecho e outro.

Uso:
    python avaliador_voz.py --referencia pasta_voz_real --gerado pasta_voz_gerada
    python avaliador_voz.py --referencia real --gerado gerada --identidade --transcrever

Requisitos básicos: numpy, scipy e ffmpeg no PATH.
Opcionais:
    --identidade   precisa de torch e transformers (baixa o modelo WavLM-SV, ~400 MB)
    --transcrever  precisa de faster-whisper e de um .txt com o texto esperado ao
                   lado de cada áudio gerado (mesmo nome de arquivo)
"""
import argparse
import os
import html
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.signal import find_peaks

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

SR = 16000
FRAME = 640      # 40 ms
HOP = 160        # 10 ms
NFFT = 2048
SEG_S = 8        # tamanho dos trechos da referência, em segundos
MIN_S = 2        # duração mínima de fala útil
EXT = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma"}

ESCALARES = {
    "f0_mediana": ("Altura", "Hz"),
    "f0_extensao": ("Entonação", "semitons"),
    "brilho": ("Brilho", "Hz"),
    "equilibrio": ("Grave/agudo", "dB"),
    "ruido": ("Ruído", "dB"),
    "hnr": ("Harmonicidade", "dB"),
    "ritmo": ("Ritmo", "sílabas/s"),
    "pausas": ("Pausas", "%"),
}
EIXOS_RADAR = ["f0_mediana", "f0_extensao", "brilho", "equilibrio", "ruido", "hnr", "ritmo"]
DIMENSOES = {
    "Timbre": ["mfcc", "ltas", "brilho", "equilibrio"],
    "Altura": ["f0_mediana", "f0_extensao"],
    "Qualidade vocal": ["hnr", "ruido"],
    "Ritmo": ["ritmo", "pausas"],
}


# ---------------------------------------------------------------- áudio

def carregar(caminho):
    cmd = ["ffmpeg", "-v", "error", "-i", str(caminho), "-f", "f32le",
           "-ac", "1", "-ar", str(SR), "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace").strip())
    return np.frombuffer(r.stdout, np.float32).astype(np.float64)


def _banco_mel(n=40, fmin=50.0, fmax=7600.0):
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    inv = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = inv(np.linspace(mel(fmin), mel(fmax), n + 2))
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    fb = np.zeros((n, len(freqs)))
    for i in range(n):
        a, b, c = pts[i], pts[i + 1], pts[i + 2]
        fb[i] = np.clip(np.minimum((freqs - a) / (b - a), (c - freqs) / (c - b)), 0, None)
    return fb


JANELA = np.hanning(FRAME)
_wac = np.fft.irfft(np.abs(np.fft.rfft(JANELA, NFFT)) ** 2)[:FRAME]
WAC = _wac / _wac[0]
MEL = _banco_mel()
FREQS = np.fft.rfftfreq(NFFT, 1 / SR)


def extrair(x):
    """Devolve as medidas de um trecho de áudio, ou None se houver pouca fala."""
    if len(x) < FRAME * 2:
        return None
    pico = np.max(np.abs(x))
    if pico < 1e-4:
        return None
    x = x / pico
    n = 1 + (len(x) - FRAME) // HOP
    quadros = x[np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]]
    energia = 10 * np.log10(np.mean(quadros ** 2, axis=1) + 1e-12)
    fala = energia > np.percentile(energia, 95) - 35
    if fala.sum() * HOP / SR < MIN_S:
        return None

    P = np.abs(np.fft.rfft(quadros * JANELA, NFFT)) ** 2

    # F0 por autocorrelação (60 a 400 Hz)
    ac = np.fft.irfft(P)[:, :FRAME]
    ac = ac / (ac[:, :1] + 1e-12) / WAC
    lo, hi = SR // 400, SR // 60
    faixa = ac[:, lo:hi]
    maximo = faixa.max(axis=1)
    primeiro = np.argmax(faixa >= 0.9 * maximo[:, None], axis=1)
    for i in range(n):  # sobe até o pico local, evita erro de oitava
        j = primeiro[i]
        while j + 1 < faixa.shape[1] and faixa[i, j + 1] > faixa[i, j]:
            j += 1
        primeiro[i] = j
    r = np.clip(faixa[np.arange(n), primeiro], 0, 0.999)
    f0 = SR / (primeiro + lo)
    sonoro = fala & (r > 0.5)
    if sonoro.sum() < 30:
        return None
    f0v = f0[sonoro]

    # espectro nos quadros sonoros
    Pv = P[sonoro]
    mag = np.sqrt(Pv)
    banda = (FREQS >= 100) & (FREQS <= 7600)
    centroide = np.sum(FREQS * mag, axis=1) / (np.sum(mag, axis=1) + 1e-12)
    planicidade = np.exp(np.mean(np.log(Pv[:, banda] + 1e-12), axis=1)) / (np.mean(Pv[:, banda], axis=1) + 1e-12)
    graves = Pv[:, (FREQS >= 50) & (FREQS < 1000)].sum(axis=1)
    agudos = Pv[:, (FREQS >= 1000) & (FREQS <= 7600)].sum(axis=1)

    logmel = np.log(P[fala] @ MEL.T + 1e-10)
    mfcc = dct(logmel, type=2, norm="ortho", axis=1)[:, 1:14]
    ltas = 10 / math.log(10) * logmel.mean(axis=0)

    # ritmo: picos do envelope de energia entre o início e o fim da fala
    idx = np.flatnonzero(fala)
    ini, fim = idx[0], idx[-1] + 1
    env = np.convolve(energia, np.ones(5) / 5, mode="same")[ini:fim]
    picos, _ = find_peaks(env, prominence=4, distance=10)
    picos = [p for p in picos if fala[ini + p]]
    dur_fala = fala[ini:fim].sum() * HOP / SR

    return {
        "f0_mediana": float(np.median(f0v)),
        "f0_extensao": float(12 * np.log2(np.percentile(f0v, 90) / np.percentile(f0v, 10))),
        "brilho": float(np.median(centroide)),
        "equilibrio": float(np.median(10 * np.log10((agudos + 1e-12) / (graves + 1e-12)))),
        "ruido": float(np.median(10 * np.log10(planicidade + 1e-12))),
        "hnr": float(np.mean(10 * np.log10(r[sonoro] / (1 - r[sonoro])))),
        "ritmo": float(len(picos) / max(dur_fala, 1e-6)),
        "pausas": float(100 * (1 - fala[ini:fim].mean())),
        "mfcc": mfcc.mean(axis=0),
        "ltas": ltas - ltas.mean(),
    }


def listar(caminhos):
    arqs = []
    for c in caminhos:
        p = Path(c)
        arqs += [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.suffix.lower() in EXT)
    return arqs


def trechos(x):
    tam = SEG_S * SR
    if len(x) <= tam:
        return [x]
    partes = [x[i:i + tam] for i in range(0, len(x), tam)]
    if len(partes[-1]) < MIN_S * SR * 1.5:
        partes.pop()
    return partes


# ---------------------------------------------------------------- comparação

def distancia(nome, a, b):
    d = a - b
    return float(np.linalg.norm(d)) if nome == "mfcc" else float(np.sqrt(np.mean(d ** 2)))


def montar_regua(refs):
    """Média e desvio de cada medida entre os trechos reais."""
    regua = {}
    for k in ESCALARES:
        v = np.array([r[k] for r in refs])
        piso = max(0.05 * abs(v.mean()), 1e-3)
        regua[k] = (float(v.mean()), float(max(v.std(ddof=1), piso)))
    for k in ("mfcc", "ltas"):
        M = np.array([r[k] for r in refs])
        soma = M.sum(axis=0)
        loo = [distancia(k, M[i], (soma - M[i]) / (len(M) - 1)) for i in range(len(M))]
        regua[k] = (float(np.mean(loo)), float(max(np.std(loo, ddof=1), 0.05 * np.mean(loo))))
        regua[k + "_centro"] = M.mean(axis=0)
    return regua


def nota(z):
    return 100 / (1 + (z / 2) ** 2)


def avaliar(feat, regua):
    z = {}
    for k in ESCALARES:
        m, s = regua[k]
        z[k] = (feat[k] - m) / s
    for k in ("mfcc", "ltas"):
        m, s = regua[k]
        z[k] = max(0.0, (distancia(k, feat[k], regua[k + "_centro"]) - m) / s)
    dims = {d: float(np.mean([nota(z[k]) for k in ks])) for d, ks in DIMENSOES.items()}
    return z, dims


# ---------------------------------------------------------------- opcionais

class Identidade:
    """Semelhança de locutor com embeddings WavLM (x-vector)."""

    def __init__(self):
        import torch
        from transformers import AutoFeatureExtractor, WavLMForXVector
        self.torch = torch
        nome = "microsoft/wavlm-base-plus-sv"
        self.fe = AutoFeatureExtractor.from_pretrained(nome)
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.modelo = WavLMForXVector.from_pretrained(nome).to(self.dev).eval()

    def vetor(self, x):
        ent = self.fe(x.astype(np.float32), sampling_rate=SR, return_tensors="pt").to(self.dev)
        with self.torch.no_grad():
            e = self.modelo(**ent).embeddings[0]
        e = e / e.norm()
        return e.cpu().numpy()


def regua_identidade(vetores):
    V = np.array(vetores)
    soma = V.sum(axis=0)
    loo = []
    for i in range(len(V)):
        c = soma - V[i]
        loo.append(float(V[i] @ c / np.linalg.norm(c)))
    centro = V.mean(axis=0)
    return centro / np.linalg.norm(centro), float(np.mean(loo)), float(max(np.std(loo, ddof=1), 0.01))


def normalizar_texto(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower())).strip()


def levenshtein(a, b):
    ant = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(ant[j] + 1, atual[j - 1] + 1, ant[j - 1] + (ca != cb)))
        ant = atual
    return ant[-1]


# ---------------------------------------------------------------- relatório

def radar_svg(z, tam=260):
    c, R = tam / 2, tam / 2 - 44
    n = len(EIXOS_RADAR)
    ang = [-math.pi / 2 + 2 * math.pi * i / n for i in range(n)]
    pt = lambda v, a: (c + R * v * math.cos(a), c + R * v * math.sin(a))
    poli = lambda vs: " ".join("%.1f,%.1f" % pt(v, a) for v, a in zip(vs, ang))
    val = [min(1, max(0, 0.5 + z[k] / 8)) for k in EIXOS_RADAR]
    s = ['<svg viewBox="0 0 %d %d" width="%d" role="img">' % (tam, tam, tam)]
    s.append('<circle cx="%g" cy="%g" r="%g" class="faixa"/>' % (c, c, R * 0.75))
    s.append('<circle cx="%g" cy="%g" r="%g" class="miolo"/>' % (c, c, R * 0.25))
    s.append('<circle cx="%g" cy="%g" r="%g" class="borda"/>' % (c, c, R))
    s.append('<circle cx="%g" cy="%g" r="%g" class="ref"/>' % (c, c, R * 0.5))
    for k, a in zip(EIXOS_RADAR, ang):
        x, y = pt(1, a)
        s.append('<line x1="%g" y1="%g" x2="%.1f" y2="%.1f" class="eixo"/>' % (c, c, x, y))
        lx, ly = pt(1.17, a)
        anc = "middle" if abs(math.cos(a)) < 0.3 else ("start" if math.cos(a) > 0 else "end")
        s.append('<text x="%.1f" y="%.1f" text-anchor="%s">%s</text>' % (lx, ly + 4, anc, ESCALARES[k][0]))
    s.append('<polygon points="%s" class="ger"/>' % poli(val))
    for v, a in zip(val, ang):
        s.append('<circle cx="%.1f" cy="%.1f" r="3" class="ponto"/>' % pt(v, a))
    s.append("</svg>")
    return "".join(s)


CSS = """
:root{--bg:#f7f7f5;--card:#fff;--tx:#1d1d1f;--mut:#6b6b70;--ln:#dcdcd8;--ac:#6d4fd6;--ok:#1f8a4c;--med:#b07a00;--bad:#c0392b;--faixa:#e9f4ec}
@media (prefers-color-scheme:dark){:root{--bg:#161618;--card:#202024;--tx:#ececee;--mut:#9a9aa2;--ln:#38383e;--ac:#a48bff;--ok:#5fd08c;--med:#e0b24a;--bad:#ff7b6b;--faixa:#1f3327}}
body{margin:0;padding:24px 16px;background:var(--bg);color:var(--tx);font:15px/1.5 system-ui,sans-serif}
main{max-width:1000px;margin:auto}h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 12px}
p{color:var(--mut);margin:4px 0 12px;max-width:70ch}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--ln);border-radius:10px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:8px 12px;text-align:right;border-bottom:1px solid var(--ln);white-space:nowrap}
th:first-child,td:first-child{text-align:left}tr:last-child td{border-bottom:0}th{font-weight:600;color:var(--mut);font-size:13px}
.ok{color:var(--ok)}.med{color:var(--med)}.bad{color:var(--bad)}.geral{font-weight:700}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--ln);border-radius:10px;padding:12px;text-align:center}
.card h3{font-size:14px;margin:0 0 4px;overflow-wrap:anywhere}
svg{max-width:100%;height:auto}svg text{font-size:10.5px;fill:var(--mut)}
.faixa{fill:var(--faixa)}.miolo{fill:var(--card)}.borda{fill:none;stroke:var(--ln)}.eixo{stroke:var(--ln)}
.ref{fill:none;stroke:var(--ok);stroke-dasharray:4 3}.ger{fill:var(--ac);fill-opacity:.25;stroke:var(--ac);stroke-width:2}.ponto{fill:var(--ac)}
"""


def classe(v):
    return "ok" if v >= 70 else ("med" if v >= 45 else "bad")


def gerar_html(resultados, regua, n_ref, extras, destino):
    dims = list(DIMENSOES) + extras
    e = html.escape
    h = ["<!doctype html><html lang='pt-BR'><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>Avaliação de voz</title><style>%s</style><main>" % CSS,
         "<h1>Avaliação de voz clonada</h1>",
         "<p>%d áudios gerados comparados com %d trechos da voz real. Notas de 0 a 100: "
         "100 significa igual à média da voz real; 50 significa no limite da variação natural dela.</p>"
         % (len(resultados), n_ref),
         "<h2>Notas por áudio</h2><div class='tw'><table><tr><th>Áudio</th><th>Geral</th>"]
    h += ["<th>%s</th>" % e(d) for d in dims]
    h.append("</tr>")
    linhas = resultados + ([media_geral(resultados, dims)] if len(resultados) > 1 else [])
    for r in linhas:
        h.append("<tr><td>%s</td><td class='geral %s'>%.0f</td>" % (e(r["nome"]), classe(r["geral"]), r["geral"]))
        for d in dims:
            v = r["dims"].get(d)
            h.append("<td class='%s'>%.0f</td>" % (classe(v), v) if v is not None else "<td>–</td>")
        h.append("</tr>")
    h.append("</table></div>")

    h.append("<h2>Perfil de cada áudio</h2><p>O círculo tracejado é a média da voz real e a faixa "
             "colorida é a variação natural dela. O polígono é o áudio gerado: quanto mais perto do "
             "tracejado, mais parecido. Para fora é mais que a voz real, para dentro é menos.</p><div class='grade'>")
    for r in resultados:
        h.append("<div class='card'><h3>%s</h3>%s</div>" % (e(r["nome"]), radar_svg(r["z"])))
    h.append("</div>")

    h.append("<h2>Medidas</h2><div class='tw'><table><tr><th>Áudio</th>")
    h += ["<th>%s (%s)</th>" % (e(n), e(u)) for n, u in ESCALARES.values()]
    h.append("</tr><tr><td>Voz real (média ± desvio)</td>")
    h += ["<td>%.1f ± %.1f</td>" % regua[k] for k in ESCALARES]
    h.append("</tr>")
    for r in resultados:
        h.append("<tr><td>%s</td>" % e(r["nome"]))
        for k in ESCALARES:
            zz = abs(r["z"][k])
            h.append("<td class='%s'>%.1f</td>" % ("ok" if zz < 2 else ("med" if zz < 3 else "bad"), r["medidas"][k]))
        h.append("</tr>")
    h.append("</table></div></main></html>")
    Path(destino).write_text("".join(h), encoding="utf-8")


def media_geral(resultados, dims):
    d = {}
    for k in dims:
        v = [r["dims"][k] for r in resultados if r["dims"].get(k) is not None]
        d[k] = float(np.mean(v)) if v else None
    return {"nome": "Média", "geral": float(np.mean([r["geral"] for r in resultados])), "dims": d}


# ---------------------------------------------------------------- principal

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Avalia áudios gerados contra gravações reais da mesma voz.")
    ap.add_argument("--referencia", required=True, nargs="+", help="pastas ou arquivos com a voz real")
    ap.add_argument("--gerado", required=True, nargs="+", help="pastas ou arquivos com os áudios gerados")
    ap.add_argument("--saida", default="relatorio_voz.html", help="arquivo HTML do relatório")
    ap.add_argument("--identidade", action="store_true", help="mede semelhança de locutor (torch + transformers)")
    ap.add_argument("--transcrever", action="store_true", help="mede erros de pronúncia com Whisper e .txt ao lado do áudio")
    ap.add_argument("--idioma", default="pt")
    a = ap.parse_args()

    arqs_ref, arqs_ger = listar(a.referencia), listar(a.gerado)
    if not arqs_ref or not arqs_ger:
        sys.exit("Nenhum áudio encontrado em --referencia ou --gerado.")

    ident = Identidade() if a.identidade else None
    whisper = None
    if a.transcrever:
        from faster_whisper import WhisperModel
        whisper = WhisperModel("small")

    refs, vet_ref = [], []
    for f in arqs_ref:
        for t in trechos(carregar(f)):
            ft = extrair(t)
            if ft:
                refs.append(ft)
                if ident:
                    vet_ref.append(ident.vetor(t))
    if len(refs) < 4:
        sys.exit("Referência insuficiente: são necessários pelo menos 4 trechos de fala "
                 "(cerca de 30 s no total). Encontrados: %d." % len(refs))
    regua = montar_regua(refs)
    if ident:
        centro_id, id_m, id_s = regua_identidade(vet_ref)

    extras = (["Identidade"] if ident else []) + (["Inteligibilidade"] if whisper else [])
    resultados = []
    for f in arqs_ger:
        x = carregar(f)
        ft = extrair(x)
        if not ft:
            print("Ignorado (pouca fala): %s" % f.name)
            continue
        z, dims = avaliar(ft, regua)
        r = {"nome": f.name, "z": z, "dims": dims,
             "medidas": {k: ft[k] for k in ESCALARES}}
        if ident:
            # média por trecho, para ser comparável com a régua (também feita por trecho)
            cos = float(np.mean([ident.vetor(t) @ centro_id for t in trechos(x)]))
            r["semelhanca_locutor"] = cos
            r["semelhanca_real_vs_real"] = id_m
            dims["Identidade"] = nota(max(0.0, (id_m - cos) / id_s))
        if whisper:
            txt = f.with_suffix(".txt")
            if txt.exists():
                esperado = normalizar_texto(txt.read_text(encoding="utf-8"))
                segs, _ = whisper.transcribe(str(f), language=a.idioma)
                ouvido = normalizar_texto(" ".join(s.text for s in segs))
                cer = levenshtein(esperado, ouvido) / max(len(esperado), 1)
                r["cer"], r["transcricao"] = cer, ouvido
                dims["Inteligibilidade"] = 100 * max(0.0, 1 - cer)
        r["geral"] = float(np.mean(list(dims.values())))
        resultados.append(r)

    if not resultados:
        sys.exit("Nenhum áudio gerado pôde ser avaliado.")

    dims_todas = list(DIMENSOES) + extras
    print("\nReferência: %d trechos de %d arquivo(s)\n" % (len(refs), len(arqs_ref)))
    print("%-32s %6s  %s" % ("Áudio", "Geral", "  ".join("%-16s" % d for d in dims_todas)))
    for r in resultados + ([media_geral(resultados, dims_todas)] if len(resultados) > 1 else []):
        cols = "  ".join("%-16s" % ("%.0f" % r["dims"][d] if r["dims"].get(d) is not None else "-") for d in dims_todas)
        print("%-32s %6.0f  %s" % (r["nome"][:32], r["geral"], cols))

    gerar_html(resultados, regua, len(refs), extras, a.saida)
    Path(a.saida).with_suffix(".json").write_text(
        json.dumps({"referencia": {k: regua[k] for k in list(ESCALARES) + ["mfcc", "ltas"]},
                    "resultados": resultados}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nRelatório: %s" % a.saida)


if __name__ == "__main__":
    main()
