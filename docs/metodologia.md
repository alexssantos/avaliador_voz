# Metodologia

Este documento descreve o que o `avaliador_voz.py` mede e como transforma as medidas em notas.

## Ideia central

Não existe um valor "certo" universal para brilho, tom ou ritmo de uma voz. Por isso o avaliador não usa limites fixos: ele usa a própria voz de referência como régua.

1. Os áudios de referência são cortados em trechos de 8 segundos.
2. Cada medida é calculada em cada trecho.
3. A média e o desvio-padrão entre os trechos mostram o valor típico da voz e quanto ela varia naturalmente.
4. Cada áudio gerado é medido da mesma forma e comparado com essa variação.

Assim, uma diferença só conta como problema quando é maior do que as diferenças que a voz de referência tem consigo mesma.

## Preparação do áudio

- Todo áudio é convertido pelo `ffmpeg` para mono, 16 kHz.
- O volume é normalizado pelo pico.
- A análise usa quadros de 40 ms a cada 10 ms.
- Quadros de fala: energia até 35 dB abaixo do nível alto do áudio (percentil 95).
- Quadros sonoros (com vibração das pregas vocais): quadros de fala com pico de autocorrelação acima de 0,5.

## Medidas escalares

| Medida | Unidade | Como é calculada | O que indica |
|---|---|---|---|
| Altura | Hz | Mediana da frequência fundamental (autocorrelação, 60 a 400 Hz) nos quadros sonoros | Voz mais grave ou mais aguda |
| Entonação | semitons | Distância entre os percentis 10 e 90 da frequência fundamental | Fala monótona ou expressiva |
| Brilho | Hz | Mediana do centroide espectral nos quadros sonoros | Som mais abafado ou mais claro |
| Grave/agudo | dB | Energia de 1 a 7,6 kHz dividida pela energia de 50 Hz a 1 kHz | Equilíbrio entre graves e agudos |
| Ruído | dB | Planicidade espectral entre 100 Hz e 7,6 kHz | Soprosidade, chiado, artefatos |
| Harmonicidade | dB | Relação harmônico-ruído estimada pelo pico de autocorrelação | Voz limpa ou rouca |
| Ritmo | sílabas/s | Picos do envelope de energia por segundo de fala | Velocidade da fala |
| Pausas | % | Parte do tempo sem fala entre o início e o fim da fala | Quantidade de silêncio |

O ritmo é uma estimativa: cada pico de energia é contado como uma sílaba.

## Medidas vetoriais de timbre

| Medida | Como é calculada |
|---|---|
| MFCC | Média dos coeficientes 1 a 13 (40 filtros mel, 50 Hz a 7,6 kHz) nos quadros de fala. Resume o formato do envelope espectral |
| Espectro médio (LTAS) | Média do espectro mel em dB nos quadros de fala, com o nível geral removido |

Para essas duas, a comparação é uma distância: euclidiana para o MFCC e raiz do erro quadrático médio (em dB) para o espectro médio.

A régua é feita por validação deixando um de fora: para cada trecho de referência, calcula-se a distância dele até a média dos outros trechos. A média e o desvio dessas distâncias dizem quanto um trecho real costuma se afastar do centro. A distância do áudio gerado até o centro é comparada com esses valores.

## Do desvio para a nota

Para cada medida calcula-se o desvio padronizado:

```
z = (valor do áudio gerado − média da referência) / desvio-padrão da referência
```

Nas distâncias (MFCC, espectro médio e identidade), só o afastamento conta: valores melhores que a média da referência recebem z = 0.

A nota de cada medida é:

```
nota = 100 / (1 + (z / 2)²)
```

| z | Nota |
|---|---|
| 0 | 100 |
| 1 | 80 |
| 1,3 | 70 |
| 2 | 50 |
| 3 | 31 |
| 4 | 20 |

Para evitar réguas rígidas demais, o desvio-padrão tem um piso de 5% da média da referência.

## Dimensões

| Dimensão | Medidas que entram (média das notas) |
|---|---|
| Timbre | MFCC, espectro médio, brilho, grave/agudo |
| Altura | Altura, entonação |
| Qualidade vocal | Harmonicidade, ruído |
| Ritmo | Ritmo, pausas |
| Identidade (opcional) | Semelhança de locutor |
| Inteligibilidade (opcional) | Erro de transcrição |

A nota Geral é a média simples das dimensões disponíveis.

## Identidade do locutor (`--identidade`)

Usa o modelo `microsoft/wavlm-base-plus-sv`, treinado para verificação de locutor. Ele converte cada trecho de áudio em um vetor que representa a identidade da voz.

- Régua: semelhança de cosseno de cada trecho de referência com a média dos outros trechos.
- Áudio gerado: média da semelhança de cada trecho dele com o centro da referência.
- O z é a queda de semelhança em relação à régua, dividida pelo desvio (com piso de 0,01).

Esta é a medida mais forte para clonagem, porque a rede foi treinada exatamente para decidir se duas falas são da mesma pessoa.

## Inteligibilidade (`--transcrever`)

O áudio é transcrito com o `faster-whisper` (modelo `small`). O texto transcrito e o texto esperado são colocados em minúsculas e sem pontuação, e calcula-se a taxa de erro por caractere (distância de edição dividida pelo tamanho do texto esperado).

```
nota = 100 × (1 − taxa de erro)
```

## Radar

Sete eixos: altura, entonação, brilho, grave/agudo, ruído, harmonicidade e ritmo. Cada eixo mostra `0,5 + z / 8`, limitado entre 0 e 1:

- o círculo tracejado (0,5) é a média da referência;
- a faixa colorida (0,25 a 0,75) corresponde a ±2 desvios-padrão;
- pontos fora da faixa estão além da variação natural.

## Limitações

- As medidas acústicas são sensíveis a microfone, ambiente, compressão e equalização.
- Notas altas nas medidas acústicas são necessárias, mas não bastam: duas vozes diferentes podem ter tom e ritmo parecidos. Por isso existe a medida de identidade.
- A naturalidade (se a fala soa humana) não é medida diretamente. Um avaliador de naturalidade, como um preditor de nota de opinião, pode ser acrescentado.
- Com referência muito uniforme (por exemplo, voz sintética), a variação natural é pequena e as notas ficam mais severas.
- As medidas não substituem a escuta: use-as para comparar versões e apontar onde ouvir com atenção.
