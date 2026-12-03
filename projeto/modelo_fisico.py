"""
Modelo do motor C.C. a partir dos parâmetros da Tabela 1 do enunciado (seção 2 do trabalho).

Equações do motor de excitação independente:
    elétrica:   v = Ra i + La di/dt + Kg·φ ω          (f.c.e.m. = Kg·φ ω)
    mecânica:   Jm dω/dt + Bm ω = Kt·φ i             (torque = Kt·φ i)

Aplicando Laplace com condições iniciais nulas e eliminando I(s):

    Ω(s)        Kt·φ
    ---- = --------------------------------------
    V(s)    (La s + Ra)(Jm s + Bm) + Kt·φ Kg·φ

    Θ(s)/V(s) = Ω(s)/V(s) · 1/s

Redução de ordem: os dois polos de Ω/V ficam muito afastados (polo elétrico ~44x mais rápido
que o mecânico). O polo elétrico some em menos de 2 ms, bem dentro do primeiro período de
amostragem (20 ms), então pode ser desprezado (La ≈ 0), preservando o ganho estático:

    Ω(s)/V(s) ≈ K / (τ s + 1)          (1ª ordem, velocidade)
    Θ(s)/V(s) ≈ K / (s (τ s + 1))      (2ª ordem, posição)

Execute:  python modelo_fisico.py
Imprime as funções de transferência, compara com o modelo identificado na bancada
(planta.py) e salva docs/figuras/modelo_fisico.png.
"""
import os
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from scipy import signal

import planta as P

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "figuras")

# ---------------- Tabela 1 do enunciado ----------------
RA = 33.0          # resistência de armadura [Ω]
LA = 14e-3         # indutância de armadura [H]
KG = 13e-3         # constante de f.c.e.m. Kg·φ [V·s/rad]
KT = 13e-3         # constante de torque Kt·φ [N·m/A]
BM = 1e-8          # atrito viscoso [N·m·s/rad]
JM = 1e-7          # momento de inércia [N·m·s²/rad]


def modelo_completo():
    """Ω(s)/V(s) de 2ª ordem (num, den) em potências decrescentes de s."""
    den = [LA * JM, RA * JM + LA * BM, RA * BM + KT * KG]
    return [KT], den


def modelo_reduzido():
    """Aproximação de 1ª ordem: mantém o ganho estático e o polo mecânico (dominante)."""
    num, den = modelo_completo()
    polos = np.roots(den)
    p_dom = polos[np.argmin(np.abs(polos))]          # o mais lento
    K = num[0] / den[2]
    tau = -1 / p_dom.real
    return K, tau, polos


def tau_sem_indutancia():
    """τ obtido fazendo La = 0 direto nas equações: τ = Ra Jm / (Ra Bm + Kt Kg)."""
    return RA * JM / (RA * BM + KT * KG)


if __name__ == "__main__":
    num, den = modelo_completo()
    K, tau, polos = modelo_reduzido()
    tau_e, tau_m = sorted(-1 / polos.real)
    print("Modelo completo (Tabela 1):")
    print(f"  Ω(s)/V(s) = {num[0]:.4g} / ({den[0]:.4g} s² + {den[1]:.4g} s + {den[2]:.4g})")
    print(f"  polos: {polos[0].real:.1f} e {polos[1].real:.1f} rad/s"
          f"  ->  τ_elétrica = {tau_e*1e3:.3f} ms, τ_mecânica = {tau_m*1e3:.2f} ms"
          f"  (razão {tau_m/tau_e:.0f}x)")
    print(f"  ganho estático K = Kt/(Ra Bm + Kt Kg) = {K:.2f} rad/s/V")
    print("\nModelo reduzido (La ≈ 0):")
    print(f"  Ω(s)/V(s) = {K:.2f} / ({tau:.5f} s + 1)        τ = {tau*1e3:.2f} ms")
    print(f"  (com La = 0 direto nas equações: τ = Ra Jm/(Ra Bm + Kt Kg) = {tau_sem_indutancia()*1e3:.2f} ms)")
    print(f"  Θ(s)/V(s) = {K:.2f} / (s ({tau:.5f} s + 1))")
    print("\nModelo identificado na bancada (planta.py):")
    print(f"  K = {P.K:.2f} rad/s/V   τ = {P.TAU*1e3:.2f} ms")
    print(f"  diferença: τ {100*(P.TAU/tau-1):+.1f} %,  K {100*(P.K/K-1):+.1f} %")

    # ---- figura: resposta ao degrau de 1 V dos três modelos ----
    matplotlib.use("Agg") if os.environ.get("SEM_JANELA") else None
    t = np.linspace(0, 0.12, 1200)
    _, y_c = signal.step((num, den), T=t)
    _, y_r = signal.step(([K], [tau, 1]), T=t)
    _, y_i = signal.step(([P.K], [P.TAU, 1]), T=t)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].plot(t * 1e3, y_c, lw=2.5, label="completo (2ª ordem, Tabela 1)")
    ax[0].plot(t * 1e3, y_r, "--", lw=2, label="reduzido (1ª ordem, La ≈ 0)")
    ax[0].plot(t * 1e3, y_i, ":", lw=2, c="k", label="identificado na bancada")
    ax[0].set_xlabel("t [ms]"); ax[0].set_ylabel("ω [rad/s] para degrau de 1 V")
    ax[0].set_title("Resposta ao degrau: modelos de velocidade"); ax[0].grid(alpha=.3)
    ax[0].legend(fontsize=8)
    z = t < 0.004
    ax[1].plot(t[z] * 1e3, y_c[z], lw=2.5, label="completo")
    ax[1].plot(t[z] * 1e3, y_r[z], "--", lw=2, label="reduzido")
    ax[1].set_xlabel("t [ms]"); ax[1].set_title("Zoom nos primeiros 4 ms: efeito de La")
    ax[1].grid(alpha=.3); ax[1].legend(fontsize=8)
    fig.tight_layout()
    os.makedirs(FIG, exist_ok=True)
    fig.savefig(os.path.join(FIG, "modelo_fisico.png"), dpi=120)
    print("\nFigura: docs/figuras/modelo_fisico.png")
    if os.environ.get("SEM_JANELA") is None:
        plt.show()
