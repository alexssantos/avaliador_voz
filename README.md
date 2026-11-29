# Avaliador de voz

Mede o quanto um áudio gerado por um modelo de clonagem de voz se parece com gravações de referência da mesma pessoa. Foi criado para avaliar as falas geradas pelo modelo Fish Drama3 (quantizado em q4), mas funciona com qualquer modelo, porque só analisa os arquivos de áudio.

O resultado é uma nota de 0 a 100 por dimensão da voz (timbre, altura, qualidade vocal, ritmo, identidade e inteligibilidade) e um relatório HTML com um gráfico de radar por áudio.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `avaliador_voz.py` | O avaliador (script único) |
| `audios_referencia/` | Áudios da voz de referência, usados como régua |
| `audios_gerados/` | Onde colocar os áudios gerados pelo modelo |
| `docs/metodologia.md` | Como cada medida e cada nota são calculadas |
| `docs/analises.md` | Análise dos relatórios já gerados |
| `docs/relatorios/` | Relatórios HTML e JSON |
| `requirements.txt` | Dependências do Python |

## Instalação

Requisitos: Python 3.10 ou mais novo e o `ffmpeg` disponível no PATH.

```powershell
python -m pip install -r requirements.txt
```

`numpy` e `scipy` bastam para as medidas acústicas. `torch` e `transformers` só são necessários para a opção `--identidade`, e `faster-whisper` só para a opção `--transcrever`. Na primeira execução com `--identidade`, o modelo `microsoft/wavlm-base-plus-sv` (cerca de 400 MB) é baixado para o cache do Hugging Face.

## Uso

1. Gere algumas frases com o modelo e salve os áudios em `audios_gerados/`.
2. Rode o avaliador:

```powershell
python avaliador_voz.py --referencia audios_referencia --gerado audios_gerados --identidade
```

3. Abra o `relatorio_voz.html` criado na pasta.

### Opções

| Opção | O que faz |
|---|---|
| `--referencia` | Uma ou mais pastas ou arquivos com a voz de referência |
| `--gerado` | Uma ou mais pastas ou arquivos com os áudios a avaliar |
| `--saida` | Nome do relatório HTML (padrão: `relatorio_voz.html`). Um `.json` com o mesmo nome é criado junto |
| `--identidade` | Acrescenta a semelhança de locutor, medida por uma rede de verificação de voz |
| `--transcrever` | Acrescenta a inteligibilidade: transcreve o áudio com Whisper e compara com o texto esperado |
| `--idioma` | Idioma da transcrição (padrão: `pt`) |

Para usar `--transcrever`, salve o texto esperado em um `.txt` com o mesmo nome do áudio, na mesma pasta. Exemplo: `frase1.wav` e `frase1.txt`.

Formatos aceitos: wav, mp3, flac, ogg, m4a, opus, aac e wma.

### Comparar quantizações

Para saber quanto a quantização q4 perde, gere as mesmas frases com outra quantização e avalie cada pasta em um relatório separado:

```powershell
python avaliador_voz.py --referencia audios_referencia --gerado audios_gerados\q4 --identidade --saida docs\relatorios\fish_q4.html
```

```powershell
python avaliador_voz.py --referencia audios_referencia --gerado audios_gerados\q8 --identidade --saida docs\relatorios\fish_q8.html
```

## Como ler as notas

A referência é cortada em trechos de 8 segundos. O avaliador mede quanto a voz de referência varia de um trecho para outro e usa essa variação como régua.

| Nota | Significado |
|---|---|
| 100 | Igual à média da voz de referência |
| 70 ou mais | Dentro da variação normal da voz de referência |
| 50 | No limite da variação natural (2 desvios-padrão) |
| Abaixo de 45 | Diferente da voz de referência |

A nota **Geral** é a média simples das dimensões. Uma voz diferente com tom parecido ainda pode tirar 50 ou 60 no geral, então olhe as dimensões separadas. Timbre e Identidade são as que mais pesam para clonagem.

No radar, o círculo tracejado é a média da referência e a faixa colorida é a variação natural. O polígono é o áudio gerado: para fora significa mais que a referência, para dentro significa menos.

## Cuidados

- **Quantidade de referência:** são necessários pelo menos 4 trechos de fala, cerca de 30 segundos. Alguns minutos dão uma régua mais estável.
- **Condições de gravação:** microfone, ambiente e compressão diferentes alteram o timbre medido. O ideal é comparar áudios com qualidade parecida.
- **Origem da referência atual:** os dois arquivos em `audios_referencia/` foram gerados pelo ElevenLabs com um clone de voz. A régua atual mede semelhança com esse clone. Para medir fidelidade à voz original, substitua-os por gravações diretas.
- **Duração dos áudios gerados:** frases de 5 a 15 segundos dão medidas mais estáveis. Áudios com menos de 2 segundos de fala são ignorados.
- **Áudios de voz no git:** os áudios de referência estão versionados. Se o repositório for publicado, as amostras de voz vão junto.

## Estado atual

- Medidas acústicas e identidade: testadas com vozes sintéticas e com os áudios de referência (ver `docs/analises.md`).
- Inteligibilidade (`--transcrever`): implementada, ainda sem teste.
- Avaliação do Fish Drama3: pendente, ainda não há áudios gerados em `audios_gerados/`.
