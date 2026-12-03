"""
Figuras do relatório (Etapa 1): ensaio na bancada x simulação com os controladores do lgr.py.

Uso:  python figuras_etapa1.py ../dados/etapa1_vel.csv      (m1, velocidade)
      python figuras_etapa1.py ../dados/etapa1_pos.csv      (m2, posição)
      python figuras_etapa1.py ../dados/etapa1_vel_k505.csv --K 50.5 --V0 2.73 --cv 0.009890,-0.000765
          (simula com outra planta e outro PI: use os valores que estavam no ensaio)

Para cada ensaio:
  * simula o MESMO ensaio (mesma referência gravada) com o modelo não linear de planta.py;
  * mede, em cada degrau, sobressinal, tempo de acomodação (5 % e 2 %) e erro em regime;
  * salva docs/figuras/etapa1_<nome>.png com: referência, saída (bancada e simulação),
    sinal de controle u (PWM) e um zoom em um degrau.
"""
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import planta as P
from compara import CV, CP, ZM, ZS, LGRPos

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "figuras")
COR_REF, COR_BANCADA, COR_SIM = "0.25", "#2a78d6", "#eb6834"


def metricas_degraus(t, r, y, min_amostras=30):
    """Mp, ts (5 % e 2 %) e erro em regime para cada degrau da referência."""
    res = []
    idx = np.where(np.diff(r) != 0)[0] + 1
    for i, k in enumerate(idx):
        fim = idx[i + 1] if i + 1 < len(idx) else len(r)
        if fim - k < min_amostras:
            continue
        r0, r1 = r[k - 1], r[k]
        amp = r1 - r0
        seg = (y[k:fim] - r1) / amp          # 0 = alvo; > 0 = passou do alvo
        mp = max(0.0, seg.max() * 100)
        ts = {}
        for faixa in (0.05, 0.02):
            fora = np.where(np.abs(seg) > faixa)[0]
            ts[faixa] = (fora[-1] + 1) * P.TS if len(fora) else 0.0
        res.append(dict(t=t[k], r0=r0, r1=r1, mp=mp, ts5=ts[0.05], ts2=ts[0.02],
                        erro=r1 - np.mean(y[fim - 10:fim])))
    return res


def simula_ensaio(d, ctrl, K=P.K, v0=P.V0):
    r = d["r"]
    return P.simula(ctrl, lambda t: r[min(int(round(t / P.TS)), len(r) - 1)],
                    T=len(r) * P.TS, Kp=K, v0=v0, comp_zm=ZM, comp_zs=ZS)


def figura(arq, K=P.K, v0=P.V0, cv=None):
    d = P.carrega(arq)
    modo = int(d["modo"][-1])
    vel = modo == 1
    pi = ([cv[0], cv[1], 0], [1, -1.0, 0]) if cv else CV
    ctrl = P.ControladorZ(*pi, usa="w") if vel else LGRPos(*CP, usa="th")
    sim = simula_ensaio(d, ctrl, K, v0)
    yk = "w" if vel else "th"
    unid = "rad/s" if vel else "rad"
    ylab = f"ω [{unid}]" if vel else f"θ [{unid}]"
    nome = os.path.splitext(os.path.basename(arq))[0]

    mb = metricas_degraus(d["t"], d["r"], d[yk])
    ms = metricas_degraus(sim["t"], sim["r"], sim[yk])
    print(f"\n{nome}  (modo m{modo})")
    print(f"{'degrau':>16} | {'bancada: Mp   ts5%  ts2%  erro':>34} | {'simulação: Mp   ts5%  ts2%':>27}")
    for b, s in zip(mb, ms):
        print(f"{b['r0']:7.2f}→{b['r1']:7.2f} | {b['mp']:12.1f}% {b['ts5']:5.2f} {b['ts2']:5.2f} {b['erro']:+6.2f} |"
              f" {s['mp']:13.1f}% {s['ts5']:5.2f} {s['ts2']:5.2f}")
    # o 1º degrau parte do repouso (atrito estático): fica fora das médias
    ok = mb[1:] if len(mb) > 2 else mb
    oks = ms[1:] if len(ms) > 2 else ms
    resumo = (f"bancada: Mp médio {np.mean([m['mp'] for m in ok]):.1f} %, ts(5 %) médio "
              f"{np.mean([m['ts5'] for m in ok]):.2f} s, |erro| médio {np.mean([abs(m['erro']) for m in ok]):.2f} {unid}"
              f"   ·   simulação: Mp {np.mean([m['mp'] for m in oks]):.1f} %, ts(5 %) {np.mean([m['ts5'] for m in oks]):.2f} s")
    print(resumo)

    fig = plt.figure(figsize=(12, 7))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.6, 1])
    ax = fig.add_subplot(gs[0, :2]); au = fig.add_subplot(gs[1, :2], sharex=ax)
    az = fig.add_subplot(gs[0, 2]); azu = fig.add_subplot(gs[1, 2], sharex=az)
    for a_y, a_u in ((ax, au), (az, azu)):
        a_y.plot(d["t"], d["r"], "--", c=COR_REF, lw=1.2, label="referência")
        a_y.plot(d["t"], d[yk], c=COR_BANCADA, lw=1.6, label="bancada")
        a_y.plot(sim["t"], sim[yk], c=COR_SIM, lw=1.3, alpha=.9, label="simulação")
        a_u.plot(d["t"], d["u"], c=COR_BANCADA, lw=1.3, label="u bancada")
        a_u.plot(sim["t"], sim["u"], c=COR_SIM, lw=1.1, alpha=.9, label="u simulação")
        a_y.grid(alpha=.3); a_u.grid(alpha=.3)
    ax.set_ylabel(ylab); au.set_ylabel("u [V] (PWM)"); au.set_xlabel("t [s]")
    ax.legend(fontsize=8, loc="lower right"); au.legend(fontsize=8, loc="lower right")
    titulo = "Velocidade (m1): PI pelo LGR" if vel else "Posição (m2): avanço pelo LGR"
    ax.set_title(titulo)
    # zoom: 2º degrau de subida (o 1º parte do repouso)
    sub = [m for m in mb if m["r1"] > m["r0"]]
    m = sub[1] if len(sub) > 1 else mb[0]
    az.set_xlim(m["t"] - 0.05, m["t"] + 0.45)
    lo, hi = sorted((m["r0"], m["r1"]))
    amp = hi - lo
    az.set_ylim(lo - 0.15 * amp, hi + 0.25 * amp)
    az.axhspan(m["r1"] - 0.05 * amp, m["r1"] + 0.05 * amp, color="C2", alpha=.12, label="faixa de 5 %")
    az.axhline(m["r1"] + 0.10 * (m["r1"] - m["r0"]), c="C3", ls=":", lw=1, label="Mp = 10 %")
    az.axvline(m["t"] + 0.2, c="gray", ls="--", lw=1, label="ts = 0,2 s")
    az.set_title(f"Zoom: degrau {m['r0']:.3g} → {m['r1']:.3g}"); az.legend(fontsize=7, loc="lower right")
    azu.set_xlabel("t [s]")
    fig.text(0.01, 0.005, resumo, fontsize=8, color="0.3")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    saida = os.path.join(FIG, f"{nome}.png")
    fig.savefig(saida, dpi=120)
    print("figura:", os.path.normpath(saida))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivos", nargs="*",
                    default=[os.path.join(os.path.dirname(__file__), "..", "dados", "etapa1_vel.csv")])
    ap.add_argument("--K", type=float, default=P.K, help="ganho da planta na simulação [rad/s/V]")
    ap.add_argument("--V0", type=float, default=P.V0, help="atrito seco na simulação [V]")
    ap.add_argument("--cv", help="b0,b1 do PI usado no ensaio (padrão: o do compara.py)")
    a = ap.parse_args()
    cv = [float(x) for x in a.cv.split(",")] if a.cv else None
    for arq in a.arquivos:
        figura(arq, a.K, a.V0, cv)
