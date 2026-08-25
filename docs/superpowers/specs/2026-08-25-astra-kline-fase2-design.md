# Astra G K-Line Diagnostics — Fase 2: Security Access + Pareamento de Telecomando

Data: 2026-08-25
Status: Aprovado para implementação (autonomia delegada pelo usuário)

## Contexto

Continuação da Fase 1 (`docs/superpowers/specs/2026-08-25-astra-kline-fase1-design.md`),
que entregou o core de protocolo (`transport`, `framing`, `protocol`, `services`) e um
transporte simulado que dispensa o cabo físico.

Esta fase adiciona:
1. **Security Access (Seed/Key)** — autenticação via KWP2000 Service 0x27, necessária
   antes de rotinas privilegiadas (ex.: aprender uma nova chave/telecomando).
2. **Pareamento de telecomando/chave** no módulo de Alarme (Pino 8) — uma rotina que só
   pode ser executada após o Security Access ser concluído com sucesso.

**Restrição importante, herdada da Fase 1:** o algoritmo real Seed→Key usado pelos
módulos GM/Opel do Astra é proprietário e não temos capturas reais do veículo ainda
(cabo não chegou). Por isso, o algoritmo de cálculo de chave é implementado como uma
interface plugável (`SeedKeyAlgorithm`), com uma implementação de exemplo (XOR simples)
claramente documentada como placeholder — a ser substituída quando tivermos uma captura
real do handshake 0x27 do módulo de alarme. O mesmo vale para a rotina de pareamento:
o ID de rotina e o formato exato dos parâmetros são placeholders documentados.

## Objetivo da Fase 2

- `security_access.py`: implementa o fluxo Request Seed → Compute Key → Send Key
  (Service 0x27), com tratamento de resposta negativa (chave inválida, excesso de
  tentativas) via exceções específicas.
- `SimulatedECU` (Fase 1) ganha suporte ao Service 0x27: gera um seed fixo (determinístico
  para testes), valida a chave recebida contra um algoritmo conhecido, e aplica um
  "lockout" simples após N tentativas inválidas — replicando um comportamento real comum
  em ECUs automotivas.
- `remote_pairing.py`: uma rotina de alto nível (`learn_new_key`) que exige autenticação
  prévia (Security Access) e, uma vez autenticado, envia o comando de aprendizado de
  chave (modelado como uma variação do Service 0x31 — Start Routine By Local Identifier,
  formato comum em diagnósticos KWP2000 estendidos da GM/Opel). Se chamado sem
  autenticação prévia, o módulo (real ou simulado) deve recusar com uma resposta negativa
  de "Security Access Denied".
- Testes cobrindo: seed/key com sucesso, chave errada, lockout após tentativas
  excessivas, pareamento bloqueado sem autenticação, pareamento com sucesso após
  autenticação.

Fora de escopo: GUI (Fase 3), e qualquer valor real de algoritmo/rotina — esses só podem
ser confirmados com o cabo físico e capturas reais do barramento.

## Estrutura de arquivos (adições sobre a Fase 1)

```
astra_kline/
  errors.py              # + SecurityAccessDeniedError, SecurityAccessLockedError
  security_access.py     # NOVO: SeedKeyAlgorithm, XorSeedKeyAlgorithm, request_seed, send_key, unlock
  remote_pairing.py       # NOVO: learn_new_key
  ecu_sim.py              # MODIFICADO: suporte a Service 0x27 e a rotina de pareamento
docs/
  fase2-security-access.md
tests/
  test_security_access.py
  test_remote_pairing.py
```

## Componentes

### `errors.py` (adições)

- `SecurityAccessDeniedError`: chave incorreta enviada (negative response code 0x35).
- `SecurityAccessLockedError`: excesso de tentativas inválidas, módulo bloqueado
  temporariamente (negative response code 0x36).

### `security_access.py`

```
class SeedKeyAlgorithm(ABC):
    def compute_key(self, seed: bytes) -> bytes: ...

class XorSeedKeyAlgorithm(SeedKeyAlgorithm):
    """
    PLACEHOLDER: XOR do seed com uma constante configurável. NÃO é o algoritmo real
    do Astra/Opel — serve apenas para exercitar o fluxo de Security Access de ponta a
    ponta enquanto não temos uma captura real do handshake 0x27.
    """

def request_seed(transport, codec, access_level: int = 0x01) -> bytes
def send_key(transport, codec, access_level: int, key: bytes) -> None
def unlock(transport, codec, algorithm: SeedKeyAlgorithm, access_level: int = 0x01) -> None
```

`unlock` orquestra: pede o seed, calcula a chave com o algoritmo fornecido, envia a
chave. Propaga `SecurityAccessDeniedError` ou `SecurityAccessLockedError` conforme o
código de erro na resposta negativa.

### `SimulatedECU` (extensão)

- Novo estado interno: `_security_unlocked: bool`, `_failed_attempts: int`,
  `_expected_key_algorithm: SeedKeyAlgorithm` (injetado no construtor, com
  `XorSeedKeyAlgorithm` como padrão).
- Service 0x27, subfunction ímpar (`0x01`): gera e guarda um seed fixo
  (`bytes([0x12, 0x34])`, determinístico para testes) e responde
  `[0x67, subfunction, seed...]`.
- Service 0x27, subfunction par (`0x02`): compara a chave recebida com
  `self._expected_key_algorithm.compute_key(seed_guardado)`.
  - Se bater: marca `_security_unlocked = True`, zera tentativas, responde
    `[0x67, subfunction]` (positivo, sem dados extras).
  - Se não bater: incrementa `_failed_attempts`; se `_failed_attempts >= 3`, responde
    negativo com código `0x36` (exceedNumberOfAttempts) a partir daí, independente da
    chave enviada; caso contrário, responde negativo com código `0x35` (invalidKey).
- Nova rotina de pareamento (Service 0x31, sub-rotina fixa `0xE0` = "LearnNewKey" —
  placeholder): se `_security_unlocked` for `False`, responde negativo com código
  `0x33` (securityAccessDenied); caso contrário, responde positivo
  `[0x71, 0xE0, 0x00]` (sucesso) e reseta `_security_unlocked` para `False` (nova
  operação sensível exige nova autenticação, comportamento comum em ECUs reais).

### `remote_pairing.py`

```
def learn_new_key(transport, codec) -> None
```

Envia `[0x31, 0xE0]` via `protocol.send_and_receive`. Se a resposta for negativa com
código `0x33`, propaga como `SecurityAccessDeniedError` (reaproveitando a mesma exceção
de `security_access.py`, já que semanticamente é o mesmo problema: operação privilegiada
sem autenticação).

## Fluxo de dados (exemplo: pareamento completo)

```
main.py / futura GUI
   -> security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))
        -> request_seed(...)  -> Service 0x27/0x01 -> seed
        -> algorithm.compute_key(seed) -> key
        -> send_key(...)      -> Service 0x27/0x02 -> confirma unlock
   -> remote_pairing.learn_new_key(transport, codec)
        -> Service 0x31/0xE0 -> confirma aprendizado
```

Com `SimulatedTransport` + `SimulatedECU` (Fase 1, estendida), esse fluxo completo roda
sem hardware, incluindo os casos de erro (chave errada, lockout, pareamento sem
autenticação).

## Testes

- `test_security_access.py`: seed determinístico, unlock com sucesso, chave errada
  levanta `SecurityAccessDeniedError`, 3 tentativas erradas levam a
  `SecurityAccessLockedError` na próxima tentativa (mesmo com a chave certa).
- `test_remote_pairing.py`: `learn_new_key` sem autenticação prévia levanta
  `SecurityAccessDeniedError`; com autenticação prévia (via `security_access.unlock`),
  `learn_new_key` completa sem erro.

## Documentação

`docs/fase2-security-access.md` explica o fluxo Seed/Key, deixa explícito que o
algoritmo e o ID de rotina de pareamento são placeholders pendentes de captura real, e
documenta como rodar os testes/CLI (mesma convenção da Fase 1: local, Docker, real).

## Fora de escopo (fases futuras)

- Interface gráfica (Fase 3).
- Algoritmo real de Seed/Key e ID real da rotina de pareamento — dependem de captura do
  barramento com o cabo físico.
