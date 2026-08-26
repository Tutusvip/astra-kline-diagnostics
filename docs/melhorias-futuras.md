# Melhorias Futuras (não implementadas ainda)

## ~~Suporte a outros veículos (não só Astra G)~~ — IMPLEMENTADO

Feito em `astra_kline/vehicles.py`: `VehicleProfile` + `VEHICLE_PROFILES`
com 3 perfis (`astra_g`, `corsa_c`, `vectra_b`), cada um com seus próprios
`module_addresses` e `default_security_algorithm`. GUI e CLI (`--vehicle`)
já usam isso — trocar o veículo na GUI atualiza a lista de módulos e o
algoritmo de pareamento sugerido automaticamente.

**Importante:** só o perfil `astra_g` tem qualquer pesquisa dedicada por
trás. `corsa_c` e `vectra_b` são **placeholders estruturais** — reaproveitam
os endereços de módulo do Astra G (não pesquisados especificamente para
esses carros) só para a arquitetura de múltiplos veículos existir e ser
testável. A exceção é o algoritmo padrão do `corsa_c`
(`gm_algorithm_b_corsa_c`), que é o único dado realmente específico daquele
veículo que temos (ver [pesquisa-e-evolucao-do-projeto.md](pesquisa-e-evolucao-do-projeto.md)).
Ver `astra_kline/vehicles.py` para o texto completo de cada ressalva.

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
