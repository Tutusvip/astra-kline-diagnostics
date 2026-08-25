# Melhorias Futuras (não implementadas ainda)

## Suporte a outros veículos (não só Astra G)

Boa parte do core já é genérica por natureza: `astra_kline/transport.py`,
`framing.py` e `protocol.py` não sabem nada sobre o Astra G especificamente —
são K-Line/KWP2000/KW82 puro, e já funcionariam com qualquer veículo que use
esses protocolos. O que é específico do Astra G hoje é:

- O dicionário `MODULE_ADDRESSES` (motor/alarme/imobilizador → endereço),
  hoje hardcoded em `main.py` e `gui/app.py`.
- Os placeholders de Security Access (`security_access.available_algorithms()`)
  e o ID de rotina de pareamento (`remote_pairing.LEARN_NEW_KEY_ROUTINE_ID`).

**Proposta (quando for pra frente):** introduzir um conceito de "perfil de
veículo" — um módulo `astra_kline/vehicles.py` com um dicionário de perfis
nomeados (ex.: `"astra_g"`, `"corsa_c"`, `"vectra_b"`), cada um carregando seus
próprios endereços de módulo e algoritmos candidatos. Trocar o seletor fixo
"motor/alarme/imobilizador" na GUI/CLI por "veículo + módulo".

**Por que não fazer agora:** sem um segundo veículo real pra validar contra,
perfis extras seriam só mais placeholders — valem mais como estrutura pronta
pra crescer do que como algo testável hoje. Faz mais sentido implementar isso
quando: (a) tivermos o cabo e confirmado os valores reais do Astra G primeiro
(para não generalizar em cima de suposições ainda não validadas), ou (b)
alguém trouxer dados concretos de outro veículo GM/Opel da mesma era para
popular um segundo perfil de verdade.

**Escopo estimado quando for feito:** toca `main.py`, `gui/app.py` (troca de
seletor único por veículo+módulo) e adiciona `astra_kline/vehicles.py` — não é
um arquivo isolado, é um refactor pequeno mas espalhado.

## GUI: organizar por módulo em vez de dropdown único + botões genéricos

Pesquisa de UX em ferramentas similares (ForScan, OP-COM, pyOBDA — ver
[fase3-gui.md](fase3-gui.md#pesquisa-de-ux-em-ferramentas-similares)) mostrou
um padrão recorrente: organizar a interface em torno de "selecione o módulo,
depois veja as abas daquele módulo" (ex.: árvore de módulos à esquerda, abas
de Identificação/DTC/Dados ao vivo à direita), em vez de um dropdown único de
módulo + uma barra de botões de ação genérica que atua sobre ele (o que
temos hoje).

**Por que não fazer agora:** com só 3 módulos (motor/alarme/imobilizador) e 4
ações, o ganho de uma reestruturação em árvore/abas é pequeno — o layout atual
ainda é simples de entender. Faz mais sentido reconsiderar isso junto com o
suporte a múltiplos veículos acima (quando o número de módulos e ações
crescer o suficiente para justificar a complexidade extra de uma navegação
por árvore).

**Escopo estimado quando for feito:** reestruturação de `gui/app.py` — trocar
o dropdown de módulo por uma lista/árvore lateral, e mover os botões de ação
para dentro de abas específicas do módulo selecionado.
