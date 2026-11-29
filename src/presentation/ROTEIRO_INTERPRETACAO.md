# Roteiro da interpretação

**Três réguas, nove instâncias, um pódio**

**Duração ao vivo** 04:30 · **Cenas** `InterpretacaoReguas`, `InterpretacaoPortes`, `InterpretacaoPodio`

Os números estão em `data/trace_interpretacao.json`, conferido contra os CSVs de `data/output/interpretacao_final/`. VNS/VND é a versão revista; a original não participa. Cada metaheurística tem 30 execuções; DP e ociosidade são determinísticas e têm uma. As diferenças são descritivas: não há teste de significância.

### 00:00 · `uniao`

A fábrica fica para trás; agora são os resultados da campanha. [Aponte a legenda.] Esta é a instância de seis tarefas e duas máquinas, com a primeira execução de cada método. A DP provou a fronteira. As frentes quase se sobrepõem. Somando todas as execuções, são 359 pontos distintos. A olho, ninguém decide: precisamos de réguas.

### 00:27 · `hv`

A primeira mede a área coberta até um ponto de referência, 1,1 por 1,1. [Siga a varredura.] A frente do SPEA2 cobre 0,977. Os seis valores ficam entre 0,963 e 0,982: nesta régua, quase empate.

### 00:50 · `participacao`

Segunda régua. A melhor fronteira tem 43 pontos. [Aponte as casas.] Cada casa acesa é um ponto que o método encontrou exatamente. A DP tem todos; o AGE-MOEA, 29; a ociosidade, 20. O quase empate virou distância. Só que errar por um fio e errar por muito valem o mesmo: casa apagada.

### 01:15 · `rank`

A terceira corrige isso. Separamos a união em dezessete camadas de dominância. [Aponte o triângulo.] Cada bola é a quantidade de pontos naquela camada; o triângulo é a média. Quanto mais à esquerda, maior a nota z. O VNS, atrás do AGE em participação, praticamente empata com ele aqui, em 16,2: seus erros são pequenos.

### 01:42 · `porte`

Agora, as médias nas nove instâncias. Nas pequenas, todos próximos. A DP não entrega frente a partir de quatorze tarefas. [Espere as curvas caírem.] Com cinquenta tarefas, as metaheurísticas se afastam; a ociosidade fica no topo. Com 750, as quatro marcam zero.

### 02:10 · `caixa`

Zero não é ausência de solução. [Aponte a nuvem.] Elas têm frentes, mas com custo acima do limite da caixa. Nesta instância, a ociosidade formou toda a melhor fronteira. O hipervolume deixa de distinguir as outras quatro.

### 02:32 · `colocacao`

O rank ainda distingue. Dividimos z pelo máximo da instância. O VNS lidera as metaheurísticas em 250 por 20 e em 750 por 20, com 0,77 e 0,69, mas cai a 0,15 em 750 por 10. Cuidado: essa régua não penaliza frentes pequenas.

### 02:58 · `podio`

Posição média entre os não exatos. [Percorra a linha do topo.] A ociosidade lidera nas três réguas. O AGE-MOEA vem em segundo e o SPEA2 em terceiro. Embaixo a ordem depende da régua: o MOEA/D supera o VNS no hipervolume e perde nas outras duas.

### 03:25 · `exato`

E nas duas instâncias em que a resposta é provada? A DP é primeira, por construção. [Aponte a ociosidade.] A líder geral cai para posição média entre quatro e cinco: na pequena escala, AGE e SPEA2 chegam mais perto. São só duas instâncias, portanto é indicação, não regra.

### 03:52 · `sementes`

Última pergunta. Em seis tarefas, uma execução do AGE ou do SPEA2 acha em média sete de cada dez pontos. Juntando as trinta, os dois alcançam a fronteira completa; o MOEA/D, 0,98; o VNS, 0,84. Isso usa trinta vezes o orçamento e não entra no ranking. A ociosidade fica em 0,47. Em resumo: exato onde cabe, AGE e SPEA2 fortes na pequena escala, ociosidade à frente quando cresce.
