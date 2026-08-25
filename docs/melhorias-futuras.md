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
