# Relatórios e análises

Relatórios gerados em 28/11/2026. Os arquivos HTML e JSON estão em [`relatorios/`](relatorios/).

| Relatório | O que compara | Arquivos |
|---|---|---|
| Teste sintético | Vozes do Windows: mesma voz e voz diferente | [HTML](relatorios/teste_sintetico.html) · [JSON](relatorios/teste_sintetico.json) |
| Perfil da referência | Os dois áudios de referência contra a régua feita com eles | [HTML](relatorios/perfil_referencia.html) · [JSON](relatorios/perfil_referencia.json) |
| Conferência da referência | Áudio curto de referência contra o áudio longo | [HTML](relatorios/conferencia_referencia.html) · [JSON](relatorios/conferencia_referencia.json) |
| Fish Drama3 | Pendente: ainda não há áudios gerados | – |

## 1. Teste sintético: o avaliador distingue vozes?

**Objetivo:** confirmar que o avaliador dá nota alta para a mesma voz e nota baixa para uma voz diferente.

**Montagem:** seis frases na voz "Microsoft Maria" como referência (11 trechos). Duas frases novas foram geradas na mesma voz e as mesmas duas frases na voz "Microsoft Zira".

| Áudio | Geral | Timbre | Altura | Qualidade vocal | Ritmo | Identidade | Semelhança de locutor |
|---|---|---|---|---|---|---|---|
| Mesma voz, frase 1 | 86 | 92 | 82 | 86 | 70 | 100 | 0,992 |
| Mesma voz, frase 2 | 87 | 73 | 86 | 83 | 94 | 100 | 0,991 |
| Outra voz, frase 1 | 49 | 22 | 97 | 65 | 61 | 0 | 0,586 |
| Outra voz, frase 2 | 55 | 35 | 97 | 73 | 69 | 0 | 0,545 |

A semelhança de locutor entre os trechos da própria referência é 0,990.

**Análise:**

- **O avaliador separa as vozes.** A mesma voz ficou em 86–87 e a outra em 49–55.
- **Timbre e Identidade fazem a separação.** No timbre, a outra voz ficou de 7 a 9 desvios-padrão distante da referência (MFCC e espectro médio); a mesma voz ficou entre 0 e 1,8.
- **A Altura não distingue estas duas vozes.** As duas são femininas com tom médio perto de 175 Hz, e a voz diferente tirou 97. Isso mostra por que nenhuma dimensão deve ser lida sozinha.
- **Notas entre 70 e 95 são normais para a mesma voz.** Frases curtas variam naturalmente em ritmo e entonação (a frase 1 tirou 70 em Ritmo sendo a mesma voz).
- **A Identidade ficou em 0 ou 100.** Vozes sintéticas são quase idênticas entre trechos, então a régua fica muito estreita. Com vozes humanas a variação é maior e a nota fica mais graduada.

## 2. Perfil da voz de referência

**Referência:** dois arquivos em `audios_referencia/`, com 11,8 s e 108,9 s, cortados em 16 trechos.

Valores que formam a régua atual:

| Medida | Média | Desvio-padrão |
|---|---|---|
| Altura | 160,0 Hz | 17,9 Hz |
| Entonação | 11,5 semitons | 1,5 semitons |
| Brilho | 1208 Hz | 94 Hz |
| Grave/agudo | −13,3 dB | 1,2 dB |
| Ruído | −27,7 dB | 1,4 dB |
| Harmonicidade | 10,7 dB | 0,6 dB |
| Ritmo | 4,1 sílabas/s | 0,4 sílabas/s |
| Pausas | 18,4 % | 4,8 % |
| Distância de MFCC ao centro | 2,76 | 1,77 |
| Distância do espectro médio ao centro | 2,03 dB | 1,19 dB |
| Semelhança de locutor entre trechos | 0,976 | – |

**Análise:**

- **Voz expressiva.** A entonação cobre 11,5 semitons e o tom médio varia 18 Hz entre trechos. A dimensão Altura fica tolerante: um áudio gerado com tom médio entre 124 e 196 Hz ainda está dentro de 2 desvios.
- **Timbre estável.** Brilho, equilíbrio grave/agudo, ruído e harmonicidade variam pouco entre trechos. Essas medidas vão acusar com facilidade um áudio gerado mais abafado, mais chiado ou mais rouco.
- **Ritmo de 4,1 sílabas por segundo com 18% de pausas.** É um ritmo de narração pausada. Um modelo que fale corrido, sem pausas, perde nota em Ritmo.

Notas dos dois arquivos contra essa régua:

| Áudio | Geral | Timbre | Altura | Qualidade vocal | Ritmo | Identidade |
|---|---|---|---|---|---|---|
| Arquivo curto (11,8 s) | 94 | 99 | 87 | 96 | 88 | 99 |
| Arquivo longo (108,9 s) | 100 | 100 | 99 | 100 | 100 | 100 |

Estas notas são otimistas, porque os dois arquivos fazem parte da régua. Elas servem como teto: é o máximo que um áudio gerado pode alcançar.

## 3. Conferência da referência: os dois áudios são a mesma voz?

**Objetivo:** teste independente, em que o áudio avaliado não participa da régua.

**Montagem:** régua feita só com o arquivo longo (14 trechos); o arquivo curto é avaliado.

| Geral | Timbre | Altura | Qualidade vocal | Ritmo | Identidade | Semelhança de locutor |
|---|---|---|---|---|---|---|
| 89 | 98 | 83 | 94 | 86 | 85 | 0,967 |

A semelhança de locutor entre os trechos do arquivo longo é 0,976.

**Análise:**

- **O avaliador reconhece a mesma voz.** Nota geral 89, com Timbre em 98.
- **A Altura (83) é o ponto mais baixo.** O arquivo curto tem tom médio de 144 Hz, contra 163 Hz do longo. A diferença é de cerca de 1 desvio-padrão e reflete a entonação do texto falado.
- **Identidade 85.** A semelhança (0,967) ficou pouco abaixo da média interna (0,976). O arquivo curto termina com um trecho de menos de 4 segundos, e trechos curtos dão vetores de identidade menos estáveis.
- **Meta para o Fish Drama3.** Um áudio da mesma voz, em um teste independente, tira perto de 89. Áudios gerados com nota geral acima de 80, e Timbre e Identidade acima de 70, estão no nível de "mesma voz" para este avaliador.

## 4. Observação sobre a origem da referência

Os nomes dos dois arquivos (`ElevenLabs_..._ivc_...`) indicam que foram gerados pelo ElevenLabs com um clone de voz, e não gravados diretamente. Consequências:

- A régua atual mede semelhança com o clone do ElevenLabs, incluindo as características que o clone acrescentou ou perdeu.
- Se o objetivo é o Fish Drama3 soar como o ElevenLabs, a referência está adequada.
- Se o objetivo é fidelidade à voz original, a referência deve ser trocada por gravações diretas, de preferência com alguns minutos de fala.

## 5. Próxima análise: Fish Drama3

Ainda não há áudios do Fish Drama3 para avaliar. Passos:

1. Gerar de 5 a 10 frases de 5 a 15 segundos e salvar em `audios_gerados/`.
2. Rodar:

```powershell
python avaliador_voz.py --referencia audios_referencia --gerado audios_gerados --identidade --saida docs\relatorios\fish_drama3_q4.html
```

3. Registrar aqui a tabela de notas e o que foi observado, comparando com a meta da seção 3.

Perguntas que a análise deve responder:

- A Identidade fica acima de 70?
- Qual dimensão perde mais nota: timbre, qualidade vocal ou ritmo?
- A quantização q4 piora o resultado em relação a uma quantização maior?
