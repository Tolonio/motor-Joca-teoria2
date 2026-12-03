# 6. Código-base do professor (`motor.ino`) e material do Drive da disciplina

O item 3.1 do trabalho pede para explicar **o código fornecido pelo professor** e o módulo didático.
O [01-hardware.md](01-hardware.md) explica o **nosso** firmware (`src/main.cpp`), que foi escrito
antes de termos o fonte original. Este documento faz a explicação sobre o código do professor,
[`backup/codigo_professor/motor.ino`](../backup/codigo_professor/motor.ino), e compara os dois.
Os números entre parênteses (ex.: L136) são linhas do `motor.ino`.

**Origem:** Drive da disciplina, pasta *1_COMPARTILHADOS → Trabalho Final → motor*. O link está no
Moodle, em "Drive com o material". O código é o mesmo que estava gravado na bancada; veja a
[§6.4](#64-o-que-o-binário-da-bancada-confirma).

---

## 6.1 Estrutura geral

```
setup():  Serial 115200 · PWM no Timer1 a 3 kHz · encoder em INT0 (D2, RISING)
loop():
  a cada 30 ms     -> leSerial()      comandos r, s, S, t, p, a, f, l, d
  a cada dt_ref ms -> ajustaRef()     referência constante / onda quadrada / rampa
  a cada Ts=20 ms  -> r  = potenciômetro ou referência digital
                      y1 = leVelocidade()
                      u  = r (malha aberta) ou controlador(r, y1) (malha fechada)
                      Aciona_PWM(u) ; enviaSerial()  ->  "r,u,y1"
```

A temporização **não usa timer nem interrupção**: as macros `runEvery(t)` e `runEveryus(t)`
(L15–L20) comparam `millis()`/`micros()` com o último instante em que o bloco rodou e somam `t` a esse
instante. Somar `t` (e não fazer `_lasttime = agora`) evita que o atraso de uma iteração se acumule
na seguinte. Como a variável é `uint16_t`, o intervalo máximo é 65 535 µs; Ts = 20 000 µs cabe.
O período só é respeitado se o `loop()` inteiro levar menos que Ts. A linha comentada em
`enviaSerial()` (L160–L163) serve justamente para medir o período real.

## 6.2 Leitura e tratamento dos sensores (3.1, item 1)

### Encoder

| O quê | Como o código faz |
|---|---|
| Periférico | **Interrupção externa INT0** no pino D2 (canal A), `attachInterrupt(..., RISING)` (L300) |
| Sentido | Na ISR `lidaInterrupcaoEncoder_2sentidos` (L275), lê o canal B (D3) com `digitalRead`: B alto → `pulsosEncoder--`, B baixo → `pulsosEncoder++` |
| Pull-up | `INPUT_PULLUP` em D2 e D3 (saídas do encoder em coletor aberto) |
| Contagem | `volatile long pulsosEncoder` (L38) acumula **32 pulsos por volta** (`ENC_RES`, L37): só uma borda de um canal (decodificação 1x) |
| Posição | `lePosicao()` (L147): θ = pulsos · 2π/32 → resolução de 0,196 rad (11,25°) |
| Velocidade | `leVelocidade()` (L136): ω = 2π · Δpulsos · 10⁶ /(Ts · 32), com Δpulsos = pulsos que chegaram nos últimos 20 ms |

A velocidade é **a média no período de amostragem**, obtida por diferença de posição (derivada
discreta, "backward difference"). Com 32 pulsos por volta, um pulso a mais ou a menos em 20 ms vale
2π/32/0,02 = **9,82 rad/s**. Essa é a quantização da velocidade medida, visível como degraus
nos gráficos do SerialPlot.

Observações sobre o código:

* A ISR é pequena (só incrementa ou decrementa), como deve ser. Mas `digitalRead` gasta alguns µs.
* `pulsosEncoder` tem 4 bytes e é lido no `loop()` sem desligar as interrupções. Num AVR de 8 bits,
  a ISR pode mudar o valor no meio da leitura. É raro, mas pode gerar um pico isolado de velocidade.
* Existe uma segunda ISR, `lidaInterrupcaoEncoder_1sentido` (L271), que só conta pulsos sem ver o
  sentido. Ela não é usada.
* A posição `y2` (L60) é declarada, mas não é calculada nem enviada. Para a Parte 2 (servomotor), é
  preciso chamar `lePosicao()` e usá-la como variável controlada.

### Potenciômetro e referência

| O quê | Como o código faz |
|---|---|
| Periférico | **Conversor A/D** do microcontrolador, pino A6, `analogRead(PIN_POT)` (L125/L129) |
| Resolução | ATmega328P: 10 bits (0…1023). LGT8F328P: 12 bits (0…4095), como lembra o comentário em L117 |
| Tratamento | `map_long_float` (L111): mapeamento linear do valor lido para a faixa útil |
| Malha aberta (`MA = true`) | 0…1023 → −12…+12 V: o potenciômetro define a tensão do motor |
| Malha fechada (`MA = false`) | 0…1023 → −600…+600 rad/s: o potenciômetro define a referência de velocidade |
| Referência digital | Comandos seriais `r<valor>` (constante), `s`/`S` (patamares da onda quadrada), `t` (período), `p` (volta ao potenciômetro). `ajustaRef()` (L182) gera onda quadrada ou rampa |

Não há filtro na leitura do potenciômetro: o valor de cada amostra é usado diretamente. O código tem
duas linhas para cada caso. A ativa é a do Arduino (1023). A da LGT8F (4095, com sinal trocado)
está comentada. **Atenção:** no core da LGT8F o `analogRead` devolve 10 bits por padrão, então usar
a linha de 4095 sem chamar `analogReadResolution(12)` faz a faixa encolher para um quarto. É o "bug"
descrito no [01-hardware.md §1.4](01-hardware.md#14-potenciômetro), e ele está no firmware da
bancada (§6.4).

## 6.3 Acionamento do motor (3.1, item 2)

| O quê | Como o código faz |
|---|---|
| Driver | Ponte H com o **L293** (o comentário do código diz "chopper de 4 quadrantes com LM293"; LM293 é um comparador, o CI de ponte H é o L293/L293D) |
| Periférico | **Timer1**, pela biblioteca **TimerOne**, que gera PWM por hardware nos pinos D9 (OC1A) e D10 (OC1B) |
| Frequência | `Timer1.initialize(1e6/3000)` (L100): período de 333 µs, **3 kHz**. O comentário L33 diz que foi limitado pelo L293 |
| Resolução | O ciclo de trabalho vai de 0 a 1024 (`setPwmDuty`) |
| Sentido | `Aciona_PWM(u)` (L168): u ≥ 0 → D10 recebe o PWM e D9 = 0; u < 0 → D9 recebe o PWM e D10 = 0. Trocar qual entrada da ponte recebe o PWM inverte a corrente na armadura |
| Tensão média | duty = |u| · 1024/12 (`map_float_long`, L106), então V_médio ≈ (duty/1024) · 12 V |
| Saturação | Feita dentro de `controlador()` (L85–L88): u limitado a ±12 V. Em malha aberta, o próprio potenciômetro já fica entre ±12 V |
| Liga/desliga | `MOTORLIGADO` (comandos `l`/`d`): com o motor desligado, `Aciona_PWM(0)` |

**Como o PWM vira tensão média:** a ponte H liga a armadura em 12 V durante a parte alta do PWM e a
deixa sem tensão (ou em roda livre) na parte baixa. Como a constante elétrica do motor
(La/Ra = 14 mH/33 Ω ≈ 0,42 ms) é maior que o período do PWM (0,33 ms), a corrente quase não ondula
dentro de um período. Por isso o motor "enxerga" a média, D · 12 V. A constante mecânica (~19 ms) é
ainda maior, então a velocidade não sente o chaveamento.

Repare que o mapeamento começa em 1 e não em 0 (`map_float_long(saida, 0, VMAX, 1, 1024)`), e que, para
u = 0, a ponte recebe um duty de 1/1024 em D10. Na prática é zero.

## 6.4 O que o binário da bancada confirma

O firmware lido da placa ([backup/README.md](../backup/README.md)) foi comparado com o `motor.ino`:

* A rotina do potenciômetro faz `−(leitura · 24/4095 − 12)` (constantes 24,0 · 4095,0 · 12,0 e
  inversão do sinal no `.asm`, endereços 0x1170–0x11BC). Ou seja, **a placa foi gravada com a linha
  da LGT8F** (`-map_long_float(analogRead(PIN_POT), 0, 4095, -VMAX, VMAX)`), e com o ADC em 10 bits.
  Isso explica a referência presa entre ~+6 V e +12 V observada antes da correção.
* O cálculo da velocidade usa 10⁶ (constante 0x49742400) e Ts, como em `leVelocidade()`.
* Os comandos seriais deduzidos por engenharia reversa têm, no fonte, este significado: `p` =
  referência pelo **potenciômetro** (e não "parar"), `a`/`f` = malha **aberta/fechada**, `l`/`d` =
  motor **ligado/desligado**, `t` = período da referência.
* As três colunas da serial são `r, u, y1`: referência, sinal de controle e velocidade.

## 6.5 Código do professor × nosso firmware

| Aspecto | `motor.ino` (professor) | `src/main.cpp` (nosso) | Por que mudou |
|---|---|---|---|
| Encoder | 1x: INT0 só na subida de A, `digitalRead(B)` | 4x: INT0 e INT1 em `CHANGE`, leitura de `PIND` e tabela de transições | 128 contagens/volta: resolução de ω cai de 9,8 para 2,45 rad/s |
| Leitura da contagem | sem proteção | `noInterrupts()` | evita ler um `long` pela metade |
| ADC | 10 bits (ou 4095 sem configurar o ADC) | `analogReadResolution(12)`, média de 4, calibração em 3 pontos | conserta a faixa do potenciômetro |
| Faixa de referência (malha fechada) | ±600 rad/s | ±350 rad/s (velocidade), ±π (posição) | o motor chega a ~420 rad/s com 12 V |
| Temporização | `runEveryus` com `micros()` | igual (Ts = 20 ms) | mantém o T do código-base |
| PWM | TimerOne, 3 kHz, D10 = +, D9 = − | igual | |
| Controlador | `u = 0,02·e`, só velocidade | m1–m4 (PI, avanço, espaço de estados), anti-windup, compensação de atrito | requisitos do trabalho |
| Serial | `r,u,y1` | `t,modo,ref,u,ω,θ` + comandos `#ok` | posição e modo no painel |

Para o relatório, a recomendação é explicar o 3.1 **pelo código do professor** (é o que o enunciado
pede) e apresentar as mudanças da tabela acima como melhorias justificadas.

## 6.6 O que há no Drive da disciplina e se foi (ou deveria ser) usado

Pasta *1_COMPARTILHADOS* (dono: jcvilela@ufop.edu.br):

| Item | O que é | Situação no projeto |
|---|---|---|
| `Trabalho Final/motor/motor.ino` | código-base | **Deveria ter sido usado no 3.1.** Agora está em `backup/codigo_professor/` e explicado aqui |
| `Trabalho Final/motor/TimerOne.h/.cpp` | biblioteca do PWM | Usada: a mesma biblioteca entra pelo `platformio.ini` (`paulstoffregen/TimerOne`) |
| `Trabalho Final/motor/motor.json`, `config/` | configuração (provavelmente do SerialPlot ou da IDE) | Não lido. Vale abrir para conferir |
| `Trabalho Final/LGT`, `LGT.zip` | suporte à placa LGT8F328P para a IDE do Arduino | Equivalente ao core `darkautism/lgt8f` do PlatformIO. Só é necessário para quem compila pela IDE do Arduino |
| `Trabalho Final/SerialPlot` | programa para plotar os dados da serial | Substituído pelo `interface/painel.py`. Vale citar no relatório: o SerialPlot lê o formato `r,u,y1` do código-base |
| `Trabalho Final/ATENCAO_Polaridade_alimentacao_dos_modulos.jpg` | aviso sobre a polaridade da fonte dos módulos | **Deveria estar no 01-hardware.md** (segurança da bancada). Ainda não lido |
| `Trabalho Final/LEIAME.md` | instruções do professor | **Ler e conferir** se pede algo a mais. Ainda não lido |
| `1a Parte/Modulo04 - Disc_Sist_ZOH_FT_pulsada.pdf` | ZOH e função de transferência pulsada | É a "abordagem vista em sala" que o enunciado exige para discretizar. `projeto/planta.py` faz ZOH exato; cite o módulo no relatório |
| `1a Parte/Modulo05 - Especificacoes ... plano z.pdf` | z = e^{sT}, ts(2 %) = 4/(ζωn), Mp, erro em regime e tipo do sistema | Usado: `projeto/lgr.py` segue as mesmas fórmulas. O erro nulo ao degrau se justifica pelo polo em z = 1 (sistema tipo 1, slides 29 e 33) |
| `1a Parte/Scripts`, `Scripts_outros_periodos` | scripts de aula (provavelmente MATLAB) | Não lidos. Podem servir de referência para o LGR discreto |
| `2a Parte - Espaço de Estados` | material da Etapa 2 | Base para os modos m3 e m4 |
