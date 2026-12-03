# Trabalho CAT183 (2026.1), Etapa 1: o que se pede, o que foi feito e como interpretar

Este documento tem quatro partes:

* **[A. O que o trabalho pede](#a-o-que-o-trabalho-pede)**: o enunciado em linguagem direta;
* **[B. O que foi feito e os resultados](#b-o-que-foi-feito-e-os-resultados)**: resumo com os números finais;
* **[C. Como foi feito](#c-como-foi-feito)**: o passo a passo de cada item (§1 a §6);
* **[D. Como interpretar os gráficos e os números](#d-como-interpretar-os-gráficos-e-os-números)**.

---

## A. O que o trabalho pede

O enunciado pede para controlar um **motor C.C. com encoder** de duas formas, em malha fechada e
com um controlador **digital** (que roda no microcontrolador a cada período T):

1. **Modelo (seção 2):** partir das equações elétrica e mecânica do motor, com os valores da
   Tabela 1, e chegar à função de transferência tensão → velocidade (e tensão → posição). Pode-se
   reduzir a ordem do modelo, desde que se explique por que a redução vale.
2. **Entender a bancada (3.1):** explicar como o código lê o encoder e o potenciômetro e como o
   motor é acionado pela ponte H com PWM.
3. **Parte 1, velocidade (3.2):** projetar e implementar um controlador de velocidade que, para um
   degrau na referência, tenha:
   * **tempo de acomodação ts ≈ 0,2 s** (o tempo até a saída ficar perto do valor final);
   * **sobressinal Mp ≤ 10 %** (o quanto a saída passa do valor pedido);
   * **erro nulo em regime** (no fim, a saída tem que chegar exatamente no valor pedido).

   Com a obrigação de: justificar o **período de amostragem T**; discretizar a planta com o
   **segurador de ordem zero (ZOH)**; projetar pelo **Lugar Geométrico das Raízes (LGR)**; e mostrar
   **simulação e bancada** em gráficos com referência, saída e sinal de controle (PWM).
4. **Parte 2, posição (3.3):** o mesmo, agora controlando o **ângulo** do eixo (servomotor), com as
   mesmas especificações.

## B. O que foi feito e os resultados

| Item | O que foi feito | Resultado |
|---|---|---|
| Modelo | Função de transferência pela Tabela 1, redução de ordem, comparação com o motor real | τ = 19,06 ms (Tabela 1) contra 19,40 ms medidos: o modelo bate |
| T | T = 20 ms, justificado pela dinâmica desejada e pelo encoder | 10 amostras dentro de ts |
| ZOH | Planta discretizada (fórmula da aula, conferida no código) | Gω(z), Gθ(z) |
| LGR velocidade | PI com zero e ganho tirados das condições de ângulo e de módulo | simulação: Mp = 9,9 %, ts = 0,18 s |
| LGR posição | Avanço com zero cancelando o polo da planta, polo e ganho pelas condições do LGR | simulação: Mp = 9,9 %, ts = 0,18 s |
| Bancada velocidade | Ensaio com degraus 100 ↔ 250 rad/s | **ts = 0,16 s, erro < 1 passo do encoder; Mp 8 a 13 %** |
| Bancada posição | Ensaio com degraus ±π/2 rad | **ts = 0,10 s, Mp médio 4,7 %, erro médio 0,04 rad** (com a rampa de atrito) |

**Em resumo:** as especificações foram atendidas em simulação nas duas partes. Na bancada:
* **velocidade:** ts e erro nulo atendidos; o sobressinal ficou em torno do limite (10,5 % em
  média com o PI reajustado ao motor de hoje, §6.1);
* **posição:** atendida, desde que o atrito estático seja compensado. Sem compensação extra, o
  eixo fica preso a até 0,3 rad do alvo em certos ângulos (§6.2).

Para refazer tudo:

```bash
cd projeto
python modelo_fisico.py     # seção 2: modelo pela Tabela 1 e redução de ordem
python identificacao.py     # modelo medido na bancada (validação do modelo da Tabela 1)
python lgr.py               # seções 3.2 e 3.3: discretização ZOH, LGR, simulações
python figuras_etapa1.py ../dados/etapa1_vel.csv ../dados/etapa1_pos_rampa.csv   # bancada x simulação
```

## C. Como foi feito

| Item do enunciado | Onde está |
|---|---|
| 2. Modelo do motor (função de transferência a partir das equações) | [§1](#1-modelo-do-motor-cc-seção-2) |
| 2. Simplificação para 1ª ordem (velocidade) e 2ª ordem (posição) | [§1.3](#13-redução-de-ordem-por-que-vale) |
| 3.1 Código-base do professor (encoder, potenciômetro, ponte H, PWM) | [06-codigo-do-professor.md](06-codigo-do-professor.md) |
| 3.1.1 Leitura do encoder e do potenciômetro (nosso firmware) | [01-hardware.md §1.2, §1.4, §1.5](01-hardware.md#12-encoder-em-quadratura-posição-e-velocidade) |
| 3.1.2 Acionamento por ponte H e PWM (nosso firmware) | [01-hardware.md §1.3](01-hardware.md#13-acionamento-do-motor-por-pwm) |
| 3.2 Período de amostragem T | [§2](#2-período-de-amostragem-t--20-ms) |
| 3.2 Discretização ZOH (velocidade) | [§3](#3-discretização-com-zoh) |
| 3.2 Projeto pelo LGR (velocidade) | [§4](#4-parte-1-controle-de-velocidade-pi-pelo-lgr) |
| 3.3 Modelo, ZOH e LGR da posição | [§5](#5-parte-2-controle-de-posição-avanço-pelo-lgr) |
| 3.2 / 3.3 Simulação e bancada, com gráficos | [§6](#6-simulação-e-implementação-na-bancada) |

## 1. Modelo do motor C.C. (seção 2)

### 1.1 Equações

Motor de excitação independente, com as grandezas da Tabela 1:

```
elétrica:   v(t) = Ra i(t) + La di/dt + Kgφ ω(t)        (Kgφ ω = força contraeletromotriz)
mecânica:   Jm dω/dt + Bm ω(t) = Ktφ i(t)               (Ktφ i = torque do motor)
posição:    dθ/dt = ω(t)
```

Com Laplace e condições iniciais nulas: `I(s) = (V − Kgφ Ω)/(La s + Ra)` e
`Ω(s) = Ktφ I(s)/(Jm s + Bm)`. Eliminando I(s):

```
 Ω(s)                    Ktφ                                  Θ(s)    1   Ω(s)
------ = -------------------------------------------- ,      ------ = --- ------
 V(s)     La Jm s² + (Ra Jm + La Bm) s + Ra Bm + Ktφ Kgφ       V(s)    s   V(s)
```

### 1.2 Valores da Tabela 1

Ra = 33 Ω, La = 14 mH, Kgφ = Ktφ = 13·10⁻³, Bm = 10⁻⁸ N·m·s/rad, Jm = 10⁻⁷ N·m·s²/rad
([`modelo_fisico.py`](../projeto/modelo_fisico.py)):

```
 Ω(s)                   0,013
------ = ---------------------------------------------
 V(s)     1,4·10⁻⁹ s² + 3,300·10⁻⁶ s + 1,693·10⁻⁴

polos:  s₁ = −52,5 rad/s  (τm = 19,06 ms, mecânico)
        s₂ = −2305 rad/s  (τe = 0,43 ms, elétrico)
ganho estático:  K = Ktφ/(Ra Bm + Ktφ Kgφ) = 76,8 rad/s/V
```

### 1.3 Redução de ordem: por que vale

O polo elétrico é **44 vezes mais rápido** que o mecânico. Ele se extingue em ~2 ms (5τe), menos
de um décimo do período de amostragem (20 ms). Para o controlador, que só "vê" o sistema a cada
20 ms, esse transitório não existe. Por isso desprezamos o polo elétrico mantendo o ganho estático:

```
Velocidade (1ª ordem):   Ω(s)/V(s) = K/(τ s + 1)        = 76,8/(0,01906 s + 1)
Posição    (2ª ordem):   Θ(s)/V(s) = K/(s (τ s + 1))    = 76,8/(s (0,01906 s + 1))
```

Fazer La = 0 direto nas equações dá praticamente o mesmo τ = Ra Jm/(Ra Bm + Ktφ Kgφ) = 19,5 ms.
O gráfico abaixo mostra que os dois modelos só diferem nos primeiros ~2 ms:

![modelo físico](figuras/modelo_fisico.png)

### 1.4 Comparação com o motor real da bancada

O motor da bancada foi identificado com degraus em malha aberta
([02-identificacao-e-lgr.md §2.1](02-identificacao-e-lgr.md#21-identificação-malha-aberta-modo-m0)):

| | Tabela 1 | Bancada (identificado) | Diferença |
|---|---|---|---|
| τ (constante de tempo mecânica) | 19,06 ms | 19,40 ms | +1,8 % |
| K (ganho) | 76,8 rad/s/V | 46,8 rad/s/V | −39 % |

A constante de tempo coincide, o que confirma o modelo. O ganho real é menor por efeitos que a
Tabela 1 não inclui: queda de tensão na ponte H e atrito seco (o motor só sai do lugar acima de
~2,9 V; ver [02 §2.6](02-identificacao-e-lgr.md#26-o-atrito-seco-e-a-compensação)).

**Consequência para o projeto:** o projeto foi feito com **os dois modelos** (§4 e §5). Os
controladores calculados com a Tabela 1, aplicados ao motor real, dão respostas sem sobressinal
(Mp ≈ 1 %), porque o ganho de malha fica 39 % menor. Para a bancada usamos o projeto feito com o
modelo identificado, que atende exatamente às especificações.

---

## 2. Período de amostragem: T = 20 ms

* **Dinâmica desejada:** ts = 0,2 s corresponde a **10 amostras** durante a acomodação e a
  **11,5 amostras por ciclo** da oscilação amortecida (2π/(ωd T)). A regra prática pede de 6 a 20
  amostras por constante de tempo ou ciclo de malha fechada, então 20 ms é adequado. Um T maior
  (ex.: 50 ms) daria só 4 amostras em ts, e o controle perderia a resposta entre amostras.
* **Limite do sensor:** a velocidade é medida contando pulsos do encoder (128 por volta) em cada
  período: ω = Δcontagem·2π/(128 T). A resolução é **2,45 rad/s com T = 20 ms**. Com 10 ms seria
  4,9 rad/s, e com 5 ms, 9,8 rad/s: a medida ficaria tão "granulada" que o ruído de quantização
  dominaria o controle de velocidade.
* **Limites práticos:** a telemetria serial (~35 caracteres a 115200 baud) leva ~3 ms. O cálculo do
  controle leva bem menos que 1 ms. 20 ms deixa folga. É também o período do firmware original.
* **Consequência:** T ≈ τ (20 ms contra 19,4 ms). Não dá para projetar em s e discretizar depois
  (emulação), porque isso pressupõe T ≪ τ. Por isso a planta é discretizada com ZOH e o projeto é
  feito direto no plano z.

## 3. Discretização com ZOH

O PWM mantém a tensão média constante durante todo o período: é exatamente um segurador de ordem
zero. Para `G(s) = K/(s(τs+1))`, a fórmula vista em sala

```
G(z) = (1 − z⁻¹) · Z{ G(s)/s }
```

dá, com `a = e^(−T/τ)`:

```
Θ(z)     K [(T − τ(1−a)) z + (τ(1−a) − aT)]
------ = ----------------------------------
U(z)              (z − 1)(z − a)
```

Na bancada (K = 46,75, τ = 19,40 ms, T = 20 ms, a = 0,3567):

```
Gθ(z) = (0,35154 z + 0,24997) / ((z − 1)(z − 0,3567))                [rad/V]
Gω(z) = (1 − z⁻¹)/T · Gθ(z) = (17,577 z + 12,499) / (z (z − 0,3567))  [rad/s/V]
```

**Por que Gω tem um polo em z = 0:** a velocidade não é medida instantaneamente, e sim como
`(θ[k] − θ[k−1])/T` (média no período). O derivador cancela o polo em z = 1 de Gθ e deixa um
polo em z = 0. Isso representa o atraso de meia amostra da medida, e o projeto leva isso em conta.

Com a Tabela 1 (K = 76,77, τ = 19,06 ms, a = 0,3501):
`Gθ(z) = (0,58468 z + 0,41324)/((z − 1)(z − 0,3501))`.

O mesmo resultado sai no MATLAB com `c2d(tf(K,[tau 1 0]), 0.02, 'zoh')`.

## 4. Parte 1: controle de velocidade, PI pelo LGR

### 4.1 Especificações → polos desejados

```
Mp = 10 %   ->  ζ = −ln(Mp)/√(π² + ln²Mp) = 0,591
ts = 0,2 s  ->  ζ ωn = 4/ts = 20      ->  ωn = 33,8 rad/s    (critério de 2 %)
s = −20 ± 27,3j    ->    z = e^(sT) = 0,5729 ± 0,3479j      (|z| = 0,670)
```

### 4.2 Estrutura: PI

A planta de velocidade é **tipo 0** (sem polo em z = 1). Para erro nulo ao degrau, o controlador
precisa de um integrador: `C(z) = Kc (z − zc)/(z − 1)`. Falta escolher zc e Kc.

### 4.3 Condição de ângulo: onde fica o zero

O LGR passa por zd se `∠C(zd)Gω(zd) = −180°`. No ponto zd = 0,5729 + 0,3479j:

```
∠Gω(zd)   = −74,24°
∠(zd − 1) = 140,83°   (polo do integrador)
∠(zd − zc) = −180° + 140,83° + 74,24° = 35,07°
zc = Re(zd) − Im(zd)/tan(35,07°) = 0,5729 − 0,4955 = 0,0774
```

### 4.4 Condição de módulo: o ganho

```
Kc = |zd − 1| / (|zd − zc| · |Gω(zd)|) = 0,01068
C(z) = 0,01068 (z − 0,0774)/(z − 1)
polos de malha fechada: 0,573 ± 0,348j  e  0,023 (rápido, desprezível)
```

![LGR velocidade](figuras/lgr_velocidade.png)

*Esquerda: LGR com os polos desejados (★) e os de malha fechada (■). Centro: degrau na malha
linear. Direita: simulação não linear (atrito, saturação, encoder) com referência, ω e u (PWM).*

**Simulação linear:** Mp = 9,9 %, ts = 0,18 s, erro em regime nulo.

**Com o modelo da Tabela 1:** `C(z) = 0,00637 (z − 0,0619)/(z − 1)` (mesmos polos, ganho menor
porque K é maior).

**No firmware:** `u[k] = u[k−1] + 0,01068 e[k] − 0,000827 e[k−1]`, com anti-windup (o valor
guardado em u[k−1] já é o saturado em ±12 V). Comando: `cv 0.010684,-0.000827,0,-1,0`.

## 5. Parte 2: controle de posição, avanço pelo LGR

### 5.1 Modelo

O modelo completo de posição é de 3ª ordem: `Θ(s)/V(s) = Ω(s)/V(s) · 1/s` (polos em 0, −52,5 e
−2305 rad/s). Pela mesma justificativa do §1.3, desprezamos o polo elétrico e ficamos com o
modelo de **2ª ordem** `K/(s(τs+1))`, discretizado por ZOH no §3 (mesmo T = 20 ms, pelas mesmas
razões do §2; aqui a resolução de θ, 0,049 rad, não depende de T).

### 5.2 Estrutura: avanço de fase

A planta de posição já é **tipo 1** (polo em z = 1): o erro ao degrau já é nulo com qualquer
controlador estável que não tenha zero em z = 1. Não precisa de integrador. O que falta é colocar
os polos no lugar certo. Usamos `C(z) = Kc (z − a)/(z − p)`:

* o zero em **z = a = 0,3567** cancela o polo lento da planta;
* o polo **p** é escolhido pela condição de ângulo.

### 5.3 Condição de ângulo e de módulo

Com o cancelamento, `L(z) = Kc (0,35154 z + 0,24997)/((z − 1)(z − p))`:

```
∠[(0,35154 zd + 0,24997)/(zd − 1)] = −125,67°
∠(zd − p) = −125,67° + 180° = 54,33°   ->   p = 0,5729 − 0,3479/tan(54,33°) = 0,3232
Kc = |zd − p| / |(0,35154 zd + 0,24997)/(zd − 1)| = 0,5045
C(z) = 0,5045 (z − 0,3567)/(z − 0,3232)
```

![LGR posição](figuras/lgr_posicao.png)

**Simulação linear:** Mp = 9,9 %, ts = 0,18 s, erro em regime nulo.

**Observação:** p ficou muito perto de a, ou seja, o compensador quase se reduz a um ganho
proporcional (≈ 0,5 V/rad). Com as especificações do trabalho, a planta de posição já tem quase a
forma certa, e o avanço só faz um ajuste fino do ângulo.

**Com o modelo da Tabela 1:** `C(z) = 0,3041 (z − 0,3501)/(z − 0,3237)`.

**No firmware:** comando `cp 0.504454,-0.179926,0,-0.323230,0`.

### 5.4 Erro nulo na prática: atrito

No modelo linear o erro é nulo. Na bancada, o **atrito estático** (2,4 a 5,7 V conforme o ângulo)
segura o eixo quando a tensão fica pequena perto do alvo: com Kc = 0,5 V/rad, um erro de 0,2 rad
gera só 0,1 V. Por isso o firmware soma uma compensação de atrito (`zm` = 3 V girando, `zs` = 4 V
parado) e desliga o controle quando |erro| < `bp` = 0,1 rad, para não ficar "caçando" o alvo. A
simulação não linear (gráfico da direita acima) já mostra esse comportamento: o eixo para dentro
da banda de ±0,1 rad. Ver [02 §2.6](02-identificacao-e-lgr.md#26-o-atrito-seco-e-a-compensação).

## 6. Simulação e implementação na bancada

Os gráficos de simulação estão no §4 e no §5. Os ensaios de 2026-12-03 foram feitos enviando os
ganhos pela serial no começo de cada ensaio, já que cada conexão reinicia a placa. Depois deles, os
valores finais (PI reajustado do §6.3, avanço do §5 e rampa `zr 10`) viraram o **padrão do
firmware**, que foi gravado na placa. A calibração do potenciômetro gravada era igual aos padrões do
código (`pc 0,2032,4064,0.03`), então nada se perdeu. Para repetir os ensaios exatamente como foram
feitos:

```bash
cd projeto
python ensaio.py "cv 0.010684,-0.000827,0,-1,0;m1;q100,250,750" 6 -o ../dados/etapa1_vel.csv
python ensaio.py "cv 0.009890,-0.000765,0,-1,0;m1;q100,250,750" 6 -o ../dados/etapa1_vel_k505.csv
python ensaio.py "cp 0.504454,-0.179926,0,-0.323230,0;z;m2;q-1.5708,1.5708,2000" 10 -o ../dados/etapa1_pos.csv
python ensaio.py "cp 0.504454,-0.179926,0,-0.323230,0;zr 10;z;m2;q-1.5708,1.5708,2000" 10 -o ../dados/etapa1_pos_rampa.csv
```

O `compara.py` simula o mesmo ensaio com a referência gravada e sobrepõe **referência, saída da
bancada, saída simulada e o sinal de controle u (PWM)** da bancada e da simulação.

A figura de cada ensaio é gerada por [`figuras_etapa1.py`](../projeto/figuras_etapa1.py), que
também mede Mp, ts e o erro em regime em cada degrau:

```bash
python figuras_etapa1.py ../dados/etapa1_vel.csv ../dados/etapa1_pos.csv ../dados/etapa1_pos_rampa.csv
python figuras_etapa1.py ../dados/etapa1_vel_k505.csv --K 50.5 --V0 2.73 --cv 0.009890,-0.000765
```

### 6.1 Velocidade (ensaio de 2026-12-03, `dados/etapa1_vel.csv`)

Ganhos enviados pela serial (`cv 0.010684,-0.000827,0,-1,0`), m1, onda quadrada 100 ↔ 250 rad/s
com 0,75 s em cada nível:

![velocidade bancada](figuras/etapa1_vel.png)

| | Mp | ts (5 %) | ts (2 %) | erro em regime |
|---|---|---|---|---|
| Especificação | ≤ 10 % | ≈ 0,2 s | ≈ 0,2 s | 0 |
| Simulação | 9,4 a 11 % | 0,16 s | 0,18 a 0,24 s | ≈ 0,1 rad/s |
| Bancada, subidas 100 → 250 | 11,7 a 13,3 % | 0,16 s | 0,16 a 0,18 s | < 0,6 rad/s |
| Bancada, descidas 250 → 100 | 14,3 a 15,9 % | 0,16 s | 0,62 a 0,72 s | < 0,15 rad/s |

*(o 1º degrau parte do repouso e fica fora da tabela)*

**Discussão:**
* **Erro em regime nulo:** atendido. O erro que sobra (< 0,6 rad/s) é menor que um passo do
  encoder (2,45 rad/s), ou seja, é a resolução da medida.
* **Tempo de acomodação:** atendido. ts(5 %) = 0,16 s em todos os degraus, igual à simulação.
* **Sobressinal:** a bancada passou um pouco do limite (13,7 % em média, contra 10 % na simulação).
  O motivo aparece no gráfico de u: em regime, a bancada precisa de **0,3 a 0,6 V a menos** que o
  modelo (4,7 V contra 5,1 V a 100 rad/s; 7,7 V contra 8,3 V a 250 rad/s). Pela inclinação, o ganho
  do motor hoje é **K ≈ 150/(7,68 − 4,71) ≈ 50,5 rad/s/V**, 8 % maior que o identificado (46,75).
  Mais ganho de planta dá mais ganho de malha e, portanto, mais sobressinal. O motor varia com a
  temperatura e o desgaste. Reidentificando K e refazendo o LGR com o valor novo, o Kc cairia ~8 %.
* **ts(2 %) nas descidas:** 2 % de 150 rad/s são 3 rad/s, pouco mais que **um passo do encoder**
  (2,45 rad/s). A medida oscila ±1 passo em torno de 100 rad/s e "sai" da faixa de 2 % de vez em
  quando, mesmo com o controle já acomodado. Por isso o critério de 5 % é o mais representativo
  nesta bancada.
* **Simulação × bancada:** as curvas praticamente coincidem, inclusive o formato do sinal de
  controle, o que valida o modelo de 1ª ordem com atrito.

### 6.2 Posição (ensaios de 2026-12-03)

Ganhos enviados pela serial (`cp 0.504454,-0.179926,0,-0.323230,0`), m2, degraus de −π/2 a +π/2 rad
com 2 s em cada nível.

**Primeiro ensaio, só com a compensação fixa de atrito** (`zm` = 3 V, `zs` = 4 V),
`dados/etapa1_pos.csv`:

![posição sem rampa](figuras/etapa1_pos.png)

Nas descidas (para −π/2) o eixo chega ao alvo (erro de 0 a 0,1 rad). **Nas subidas ele passa do
alvo e fica preso em ~1,87 rad, 0,3 rad além.** O controle manda −4,15 V para voltar
(0,15 V do avanço mais os 4 V de `zs`), mas o atrito estático naquele ângulo é maior que isso. O
atrito estático desta bancada varia de 2,4 a 5,7 V conforme o ângulo
([figura](figuras/atrito_estatico.png)).

**Segundo ensaio, com a rampa de partida** (`zr 10`: enquanto o motor está preso fora do alvo, a
compensação sobe 10 V/s, até 7 V), `dados/etapa1_pos_rampa.csv`:

![posição com rampa](figuras/etapa1_pos_rampa.png)

| | Mp | ts (5 %) | erro em regime |
|---|---|---|---|
| Especificação | ≤ 10 % | ≈ 0,2 s | 0 |
| Simulação | 4,7 a 6,8 % | 0,06 a 0,16 s | dentro da banda de ±0,1 rad |
| Bancada, só compensação fixa | até 22 % | não acomoda nas subidas | até 0,34 rad |
| **Bancada, com rampa** | **1,6 a 9,4 % (média 4,7 %)** | **0,08 a 0,10 s** | **0,00 a 0,05 rad** |

**Discussão:**
* **Erro em regime:** com a rampa, o erro fica em no máximo 0,05 rad, que é **um passo do
  encoder** (0,049 rad) e está dentro da banda morta de ±0,1 rad (`bp`). Na prática, é erro nulo.
* **Mais rápido que o projeto (0,1 s contra 0,18 s):** a compensação de atrito soma 3 a 4 V ao
  sinal do controlador, que, perto do alvo, é de só alguns décimos de volt. O motor recebe mais
  tensão do que o modelo linear previa e acelera mais. O LGR descreve a parte linear; o atrito e a
  sua compensação são não linearidades tratadas à parte.
* **A planta "não é linear" na posição:** o resultado da posição depende mais do atrito estático
  que do controlador. Esse é o ponto principal a discutir no relatório.

### 6.3 PI de velocidade reajustado ao motor de hoje

O ensaio do §6.1 mostrou K ≈ 50,5 rad/s/V. Refazendo o mesmo projeto do §4 com esse K, o zero do
PI não muda (zc = 0,0774) e o ganho cai para **Kc = 0,00989** (`cv 0.009890,-0.000765,0,-1,0`).
Ensaio `dados/etapa1_vel_k505.csv`, simulado com K = 50,5 e V0 = 2,73 V:

![velocidade reajustada](figuras/etapa1_vel_k505.png)

| | Mp | ts (5 %) | erro em regime |
|---|---|---|---|
| PI original (§6.1) | 11,7 a 15,9 % (média 13,7 %) | 0,16 s | < 0,6 rad/s |
| **PI reajustado** | **subidas 8,4 a 10 %; descidas 11 a 12,7 % (média 10,5 %)** | **0,14 a 0,18 s** | **< 0,4 rad/s** |

Nas subidas o sobressinal fica dentro dos 10 %. Nas descidas fica 1 a 3 pontos acima. Esse valor
corresponde a um ou dois passos do encoder: cada passo (2,45 rad/s) vale 1,6 % do degrau de 150 rad/s.
Nas descidas o atrito e a compensação atuam no sentido da desaceleração, e por isso a resposta não
é simétrica.

Os gráficos em [`docs/figuras/comparacao_bancada.png`](figuras/comparacao_bancada.png) e no
README que não têm "etapa1" no nome são do projeto anterior (PI com polo em z = 0,62, ts ≈ 0,14 s,
Mp ≈ 2 %; avanço com ζ = 0,7).

---

## D. Como interpretar os gráficos e os números

**Figuras do LGR** (`lgr_velocidade.png`, `lgr_posicao.png`), da esquerda para a direita:
1. **Plano z:** o círculo é o limite de estabilidade (todos os polos têm que ficar dentro dele).
   × = polos e ○ = zeros da malha aberta. Os pontos azuis são o LGR: por onde os polos de malha
   fechada andam quando o ganho Kc cresce. As linhas pontilhadas são de ζ constante. A **★ dourada**
   marca os polos que as especificações pedem, e o **■ vermelho** marca os polos obtidos com o Kc
   escolhido: eles coincidem, ou seja, o projeto acertou o alvo.
2. **Degrau na malha linear:** a resposta do modelo sem atrito. A linha vermelha pontilhada é o
   limite de 10 % de sobressinal. A faixa verde é a de ±2 % em torno do valor final, e a linha
   tracejada marca 0,2 s. A curva tem que passar abaixo da linha vermelha e entrar na faixa verde
   perto da linha tracejada.
3. **Simulação não linear:** o mesmo controlador num modelo com atrito, saturação em ±12 V e encoder.
   Mostra como deveria ficar na bancada. O eixo da direita é o sinal de controle u (a tensão média
   aplicada, ou seja, o PWM).

**Figuras da bancada** (`etapa1_*.png`):
* **Em cima:** referência (tracejado), saída medida na bancada (azul) e saída simulada com a mesma
  referência (laranja). Se azul e laranja coincidem, o modelo representa bem o motor.
* **Embaixo:** o sinal de controle u (PWM) da bancada e da simulação. Diferenças em regime mostram
  diferenças de ganho ou de atrito entre o modelo e o motor (foi assim que se descobriu, no §6.1,
  que K mudou).
* **À direita:** zoom num degrau, com a faixa de 5 %, o limite de 10 % e a linha de 0,2 s.
* **Rodapé:** médias medidas automaticamente em todos os degraus menos o primeiro, que parte do
  repouso.

**Como as métricas são medidas** (`figuras_etapa1.py`):
* **Mp:** quanto a saída passou do valor pedido, em % do tamanho do degrau.
* **ts:** o último instante em que a saída esteve fora da faixa de ±5 % (ou ±2 %) do valor pedido.
* **Erro em regime:** referência menos a média das últimas 10 amostras antes do próximo degrau.

**Cuidados na interpretação:**
* **Resolução do encoder:** a velocidade "anda" em passos de 2,45 rad/s e a posição em passos de
  0,049 rad. Diferenças menores que isso são da medida, não do controle. Por isso o ts pelo critério
  de 2 % (3 rad/s num degrau de 150) aparece longo nas descidas de velocidade: a medida oscila ±1
  passo e "sai" da faixa, mesmo com o sistema acomodado.
* **O primeiro degrau** de cada ensaio parte do motor parado. O atrito estático atrasa a partida,
  então ele fica fora das médias.
* **Atrito:** é a principal diferença entre o modelo linear usado no LGR e o motor real. O firmware
  compensa somando uma tensão fixa (`zm`, `zs`) e, na posição, a rampa (`zr`). Sem isso a posição
  não atinge erro nulo (§6.2).
