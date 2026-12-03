"""
ETAPA 1 - Projeto por Lugar Geométrico das Raízes (LGR) no plano z.

Especificações do trabalho (resposta ao degrau, velocidade e posição):
    tempo de acomodação ts ≈ 0,2 s (critério de 2 %),  sobressinal Mp ≤ 10 %,
    erro nulo em regime para degrau.

Roteiro:
  1. Especificações -> ζ e ωn -> polos desejados em s -> polos desejados em z (z = e^{sT}).
  2. Planta discretizada com ZOH (planta.py): Gω(z) e Gθ(z).
  3. Estrutura do controlador escolhida pelo requisito de erro nulo:
       velocidade: planta tipo 0  -> PI  C(z) = Kc (z - zc)/(z - 1)   (integrador)
       posição:    planta tipo 1  -> avanço C(z) = Kc (z - a)/(z - p) (já tem integrador)
  4. Condição de ÂNGULO do LGR: escolhe o zero (PI) ou o polo (avanço) para que o LGR passe
     exatamente pelo polo desejado.  Condição de MÓDULO: dá o ganho Kc nesse ponto.
  5. Simulação linear (confere Mp e ts) e não linear (atrito, saturação, encoder).

Por que no plano z e não em s?
  τ ≈ 19 ms é praticamente igual a T = 20 ms. Projetar em s e discretizar depois (emulação)
  só funciona bem com T ~10x menor que a dinâmica. Aqui discretizamos a PLANTA com ZOH,
  que é exato para o PWM (tensão constante entre amostras), e projetamos direto em z.

Execute:  python lgr.py
Gera as figuras em ../docs/figuras/ e imprime os comandos para a serial.
"""
import os
import numpy as np
import matplotlib.pyplot as plt
from scipy import signal

import planta as P
import modelo_fisico as MF

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "figuras")
os.makedirs(FIG, exist_ok=True)

# ===================== Especificações (mude aqui) =====================
TS_ESPEC = 0.20       # tempo de acomodação desejado [s] (critério de 2 %: ts = 4/(ζ ωn))
MP_ESPEC = 0.10       # sobressinal máximo
ZM = 3.0              # compensação de atrito com o motor girando (comando zm)
ZS = 4.0              # compensação com o motor parado (comando zs)
BANDA = 0.10          # banda morta do erro de posição (comando bp)
ZR = 10.0             # rampa de partida da posição (comando zr), ver docs/00 §6.2
K_REAJUSTE = 50.5     # K medido no ensaio de 2026-12-03 (u em regime), usado no PI do firmware


def polo_desejado(ts=TS_ESPEC, mp=MP_ESPEC, T=P.TS):
    zeta = -np.log(mp) / np.sqrt(np.pi ** 2 + np.log(mp) ** 2)
    wn = 4 / (zeta * ts)
    s = -zeta * wn + 1j * wn * np.sqrt(1 - zeta ** 2)
    return zeta, wn, s, np.exp(s * T)


def projeta_pi(num_g, den_g, zd):
    """PI C = Kc (z - zc)/(z - 1) com o LGR passando por zd."""
    G = np.polyval(num_g, zd) / np.polyval(den_g, zd)
    phi = np.pi - np.angle(G) + np.angle(zd - 1)          # ângulo que (zd - zc) precisa ter
    zc = zd.real - zd.imag / np.tan(phi)
    Kc = abs((zd - 1) / ((zd - zc) * G))
    return Kc, zc


def projeta_avanco(num_g, den_g, zd, a):
    """Avanço C = Kc (z - a)/(z - p): o zero cancela o polo a da planta, o polo p é escolhido
    pela condição de ângulo."""
    G = np.polyval(np.polymul([1, -a], num_g), zd) / np.polyval(den_g, zd)
    th = np.angle(G) + np.pi                              # ângulo que (zd - p) precisa ter
    p = zd.real - zd.imag / np.tan(th)
    Kc = abs((zd - p) / G)
    return Kc, p


def malha_fechada(bc, ac, num_g, den_g):
    nl, dl = np.polymul(bc, num_g), np.polymul(ac, den_g)
    return nl, np.polyadd(dl, nl)


def metricas(num, den, n=150):
    _, y = signal.dstep((num, den, P.TS), n=n)
    y = np.squeeze(y[0]); yf = y[-1]
    mp = max(0.0, (y.max() - yf) / yf * 100)
    fora = np.where(np.abs(y - yf) > 0.02 * abs(yf))[0]
    ts = (fora[-1] + 1) * P.TS if len(fora) else 0.0
    return mp, ts, yf, y


def grade_z(ax):
    th = np.linspace(0, 2 * np.pi, 400)
    ax.plot(np.cos(th), np.sin(th), "k", lw=0.8)
    for z in (0.3, 0.5, 0.7, 0.9):       # curvas de amortecimento constante
        wn = np.linspace(0, np.pi / P.TS, 200)
        s = -z * wn + 1j * wn * np.sqrt(1 - z ** 2)
        zz = np.exp(s * P.TS)
        ax.plot(zz.real, zz.imag, ":", c="gray", lw=0.7)
        ax.plot(zz.real, -zz.imag, ":", c="gray", lw=0.7)
        ax.text(zz.real[60], zz.imag[60], f"ζ={z}", fontsize=7, color="gray")
    ax.axhline(0, c="k", lw=0.4); ax.axvline(0, c="k", lw=0.4)
    ax.set_aspect("equal"); ax.set_xlim(-1.1, 1.1); ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel("Re(z)"); ax.set_ylabel("Im(z)")


def desenha_lgr(ax, num_ol, den_ol, kmax, kc, zd, titulo):
    ks = np.linspace(0, kmax, 4000)
    raizes = np.array([np.roots(np.polyadd(den_ol, k * np.asarray(num_ol))) for k in ks])
    grade_z(ax)
    ax.plot(raizes.real, raizes.imag, ".", ms=1.2, c="C0")
    pa, za = np.roots(den_ol), np.roots(num_ol)
    ax.plot(pa.real, pa.imag, "x", ms=9, mew=2, c="k", label="polos MA")
    ax.plot(za.real, za.imag, "o", ms=8, mfc="none", mew=2, c="k", label="zeros MA")
    ax.plot([zd.real, zd.real], [zd.imag, -zd.imag], "*", ms=15, c="gold", mec="k",
            label="polos desejados")
    pf = np.roots(np.polyadd(den_ol, kc * np.asarray(num_ol)))
    ax.plot(pf.real, pf.imag, "s", c="C3", ms=6, label=f"MF com Kc = {kc:.4g}")
    ax.set_title(titulo); ax.legend(fontsize=7, loc="lower left")
    return pf


class LGRPos(P.ControladorZ):          # com a banda morta de erro, igual ao firmware
    def __call__(s, k, r, w, th):
        v = super().__call__(k, r, w, th)
        if abs(r - th) <= BANDA:
            s.u[0] = 0
            return 0.0
        return v


def projeto(K, tau, zd):
    """Projeta PI (velocidade) e avanço (posição) para uma planta K/(τs+1)."""
    a = np.exp(-P.TS / tau)
    nw, dw = P.tf_velocidade_z(K, tau)
    nt, dt = P.tf_posicao_z(K, tau)
    Kv, zc = projeta_pi(nw, dw, zd)
    Kp, pp = projeta_avanco(nt, dt, zd, a)
    return dict(a=a, nw=nw, dw=dw, nt=nt, dt=dt,
                bv=[Kv, -Kv * zc], av=[1, -1], Kv=Kv, zc=zc,
                bp=[Kp, -Kp * a], ap=[1, -pp], Kp=Kp, pp=pp)


if __name__ == "__main__":
    zeta, wn, sd, zd = polo_desejado()
    print(f"Especificações: ts = {TS_ESPEC} s (2 %), Mp = {MP_ESPEC*100:.0f} %, T = {P.TS*1e3:.0f} ms")
    print(f"  ζ = {zeta:.3f}   ωn = {wn:.2f} rad/s   s = {sd.real:.2f} ± {sd.imag:.2f}j")
    print(f"  polos desejados em z: {zd.real:.4f} ± {zd.imag:.4f}j  (|z| = {abs(zd):.4f})")
    print(f"  amostras por ciclo amortecido: 2π/(ωd T) = {2*np.pi/(sd.imag*P.TS):.1f}"
          f"   amostras em ts: {TS_ESPEC/P.TS:.0f}")

    K_tab, tau_tab, _ = MF.modelo_reduzido()
    modelos = {"tabela": (K_tab, tau_tab), "bancada": (P.K, P.TAU)}
    proj = {}
    for nome, (K, tau) in modelos.items():
        d = projeto(K, tau, zd)
        proj[nome] = d
        print(f"\n=== Modelo da {nome}: K = {K:.2f} rad/s/V, τ = {tau*1e3:.2f} ms, a = e^(-T/τ) = {d['a']:.4f}")
        print("  Gω(z) = (%.4f z + %.4f) / (z (z - %.4f))" % (d['nw'][0], d['nw'][1], d['a']))
        print("  Gθ(z) = (%.5f z + %.5f) / ((z - 1)(z - %.4f))" % (d['nt'][0], d['nt'][1], d['a']))
        for malha, b, ac, ng, dg, txt in (
                ("velocidade", d['bv'], d['av'], d['nw'], d['dw'],
                 f"PI      C(z) = {d['Kv']:.5f} (z - {d['zc']:.4f})/(z - 1)"),
                ("posição", d['bp'], d['ap'], d['nt'], d['dt'],
                 f"avanço  C(z) = {d['Kp']:.5f} (z - {d['a']:.4f})/(z - {d['pp']:.4f})")):
            n, den = malha_fechada(b, ac, ng, dg)
            mp, ts, yf, _ = metricas(n, den)
            print(f"  {malha:10s} {txt}")
            print(f"             polos MF = {np.round(np.roots(den), 4)}")
            print(f"             simulação linear: Mp = {mp:.1f} %, ts(2 %) = {ts:.2f} s, y(∞) = {yf:.3f}")

    # robustez: controlador projetado com a Tabela 1 aplicado na planta real
    dt_, db = proj["tabela"], proj["bancada"]
    mv = metricas(*malha_fechada(dt_['bv'], dt_['av'], db['nw'], db['dw']))
    mpp = metricas(*malha_fechada(dt_['bp'], dt_['ap'], db['nt'], db['dt']))
    print(f"\nControlador da Tabela 1 aplicado na planta da bancada: "
          f"velocidade Mp = {mv[0]:.1f} %, ts = {mv[1]:.2f} s;  posição Mp = {mpp[0]:.1f} %, ts = {mpp[1]:.2f} s")
    print("  (a bancada tem K 39 % menor: o ganho fica baixo e a resposta, mais amortecida, quase sem sobressinal)")

    # ======================= figuras (projeto usado na bancada) =======================
    d = proj["bancada"]
    for malha in ("velocidade", "posição"):
        if malha == "velocidade":
            b, ac, ng, dg, kc = d['bv'], d['av'], d['nw'], d['dw'], d['Kv']
            titulo = "LGR - velocidade com PI"
            ctrl, ref, T, yk, ylab = P.ControladorZ(b, ac, "w"), P.quadrada(100, 250, 0.5), 2.0, "w", "ω [rad/s]"
            arq = "lgr_velocidade.png"
        else:
            b, ac, ng, dg, kc = d['bp'], d['ap'], d['nt'], d['dt'], d['Kp']
            titulo = "LGR - posição com avanço"
            ctrl, ref, T, yk, ylab = LGRPos(b, ac, "th"), P.quadrada(-np.pi / 2, np.pi / 2, 1.0), 3.0, "th", "θ [rad]"
            arq = "lgr_posicao.png"
        num_ol = np.polymul(np.asarray(b) / b[0], ng)
        den_ol = np.polymul(ac, dg)
        fig, ax = plt.subplots(1, 3, figsize=(16, 5))
        desenha_lgr(ax[0], num_ol, den_ol, 3 * kc, kc, zd, titulo)
        n, den = malha_fechada(b, ac, ng, dg)
        mp, ts, yf, y = metricas(n, den, n=30)
        tk = np.arange(len(y)) * P.TS
        ax[1].step(tk, y, where="post", lw=2, label="saída (degrau unitário)")
        ax[1].axhline(1 + MP_ESPEC, c="C3", ls=":", label="Mp = 10 %")
        ax[1].axhspan(0.98, 1.02, color="C2", alpha=.15, label="faixa de 2 %")
        ax[1].axvline(TS_ESPEC, c="gray", ls="--", label="ts = 0,2 s")
        ax[1].set_title(f"Simulação linear: Mp = {mp:.1f} %, ts = {ts:.2f} s")
        ax[1].set_xlabel("t [s]"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=8)
        sim = P.simula(ctrl, ref, T=T, comp_zm=ZM, comp_zs=ZS)
        ax[2].plot(sim["t"], sim["r"], "k--", label="referência")
        ax[2].plot(sim["t"], sim[yk], label=f"{ylab.split()[0]} simulada (não linear)")
        ax[2].set_xlabel("t [s]"); ax[2].set_ylabel(ylab); ax[2].grid(alpha=.3); ax[2].legend(fontsize=8, loc="upper left")
        ax[2].set_title("Simulação não linear (atrito, saturação, encoder)")
        ax2 = ax[2].twinx(); ax2.plot(sim["t"], sim["u"], c="C2", alpha=.5); ax2.set_ylabel("u [V] (PWM)", color="C2")
        fig.tight_layout(); fig.savefig(os.path.join(FIG, arq), dpi=120)

    dr = projeto(K_REAJUSTE, P.TAU, zd)
    print(f"\nPI reajustado para K = {K_REAJUSTE} (motor no ensaio de 2026-12-03, padrão do firmware):")
    print(f"  C(z) = {dr['Kv']:.5f} (z - {dr['zc']:.4f})/(z - 1)")

    print("\nComandos para a bancada (cole na interface ou no monitor serial):")
    print("  cv " + P.comando_cz(dr['bv'], dr['av']) + "   (PI reajustado; com K identificado: cv "
          + P.comando_cz(d['bv'], d['av']) + ")")
    print("  cp " + P.comando_cz(d['bp'], d['ap']))
    print("  zm %.2f" % ZM)
    print("  zs %.2f" % ZS)
    print("  bp %.2f" % BANDA)
    print("  zr %.1f" % ZR)

    if os.environ.get("SEM_JANELA") is None:
        plt.show()
