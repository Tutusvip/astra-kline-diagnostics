# Astra K-Line Fase 2: Security Access + Pareamento de Telecomando — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar Security Access (Seed/Key, Service 0x27) e uma rotina de pareamento de telecomando/chave (Service 0x31) para o módulo de Alarme, sobre o core de protocolo já entregue na Fase 1.

**Architecture:** `security_access.py` implementa o fluxo Request Seed → Compute Key → Send Key através de uma interface plugável `SeedKeyAlgorithm` (o algoritmo real é desconhecido até termos capturas do veículo — usamos um XOR simples, claramente documentado como placeholder). `SimulatedECU` (Fase 1) ganha suporte a esses dois serviços, incluindo lockout após tentativas inválidas. `remote_pairing.py` implementa `learn_new_key`, que exige autenticação prévia.

**Tech Stack:** Python 3.11+, pytest (mesmo stack da Fase 1).

**Spec:** [docs/superpowers/specs/2026-08-25-astra-kline-fase2-design.md](../specs/2026-08-25-astra-kline-fase2-design.md)

## Global Constraints

- O algoritmo Seed→Key (`XorSeedKeyAlgorithm`) e o ID de rotina de pareamento (`0xE0`) são placeholders documentados — não são os valores reais do Astra/Opel, que só podem ser confirmados com capturas reais do barramento (cabo ainda não disponível).
- Toda a funcionalidade desta fase deve ser exercitável de ponta a ponta via `SimulatedTransport`/`SimulatedECU`, sem hardware real.
- Identificadores de código em inglês; mensagens de log/print, docstrings e comentários em português — mesma convenção da Fase 1.
- `SecurityAccessDeniedError` e `SecurityAccessLockedError` seguem o mesmo padrão das exceções da Fase 1 (`astra_kline/errors.py`).
- Testes automatizados com pytest, determinísticos (sem dependência de tempo real).

---

### Task 1: Exceções de Security Access em `errors.py`

**Files:**
- Modify: `astra_kline/errors.py`
- Modify: `tests/test_errors.py`

**Interfaces:**
- Consumes: nada.
- Produces: `SecurityAccessDeniedError(code: int = 0x35)`, `SecurityAccessLockedError(code: int = 0x36)`.

- [ ] **Step 1: Escrever os testes (falhando)**

Adicionar ao final de `tests/test_errors.py`:

```python
from astra_kline.errors import SecurityAccessDeniedError, SecurityAccessLockedError


def test_security_access_denied_error_message_shows_code():
    err = SecurityAccessDeniedError(code=0x35)
    assert "35" in str(err)


def test_security_access_locked_error_message_shows_code():
    err = SecurityAccessLockedError(code=0x36)
    assert "36" in str(err)
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_errors.py -v`
Expected: FAIL com `ImportError: cannot import name 'SecurityAccessDeniedError'`

- [ ] **Step 3: Implementar (adicionar ao final de `astra_kline/errors.py`)**

```python
class SecurityAccessDeniedError(KLineError):
    """Chave incorreta enviada no Security Access (negative response 0x35)."""

    def __init__(self, code: int = 0x35):
        self.code = code
        super().__init__(f"Security Access negado (chave invalida), codigo: 0x{code:02X}")


class SecurityAccessLockedError(KLineError):
    """Modulo bloqueado por excesso de tentativas de Security Access (negative response 0x36)."""

    def __init__(self, code: int = 0x36):
        self.code = code
        super().__init__(
            f"Modulo bloqueado por excesso de tentativas de Security Access, codigo: 0x{code:02X}"
        )
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_errors.py -v`
Expected: PASS (4 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/errors.py tests/test_errors.py
git commit -m "feat: excecoes de security access (chave invalida e lockout)"
```

---

### Task 2: `security_access.py` — algoritmo Seed→Key (placeholder)

**Files:**
- Create: `astra_kline/security_access.py`
- Create: `tests/test_security_access.py`

**Interfaces:**
- Consumes: nada nesta task (classe pura, sem transporte).
- Produces: `SeedKeyAlgorithm` (ABC com `compute_key(seed: bytes) -> bytes`); `XorSeedKeyAlgorithm(xor_value: int = 0xFF)`.

- [ ] **Step 1: Escrever o teste (falhando)**

Criar `tests/test_security_access.py`:

```python
from astra_kline.security_access import XorSeedKeyAlgorithm


def test_xor_algorithm_computes_key_from_seed():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0xED, 0xCB])


def test_xor_algorithm_is_its_own_inverse():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    seed = bytes([0x00, 0xAA, 0xFF])
    key = algorithm.compute_key(seed)
    assert algorithm.compute_key(key) == seed
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_security_access.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.security_access'`

- [ ] **Step 3: Implementar `astra_kline/security_access.py` (parte 1: algoritmo)**

```python
"""
Security Access (KWP2000 Service 0x27): fluxo Request Seed -> Compute Key -> Send Key.

O algoritmo real de calculo de chave usado pelos modulos GM/Opel do Astra e
proprietario e desconhecido ate termos uma captura real do handshake 0x27 do
veiculo (o cabo fisico ainda nao esta disponivel). `XorSeedKeyAlgorithm` abaixo
e um PLACEHOLDER que serve apenas para exercitar o fluxo de ponta a ponta contra
a ECU simulada -- substituir por uma implementacao real quando tivermos os dados
da captura.
"""

from abc import ABC, abstractmethod


class SeedKeyAlgorithm(ABC):
    @abstractmethod
    def compute_key(self, seed: bytes) -> bytes:
        """Calcula a chave a partir do seed recebido da ECU."""


class XorSeedKeyAlgorithm(SeedKeyAlgorithm):
    """PLACEHOLDER: XOR do seed com uma constante. Nao e o algoritmo real do Astra/Opel."""

    def __init__(self, xor_value: int = 0xFF):
        self.xor_value = xor_value

    def compute_key(self, seed: bytes) -> bytes:
        return bytes(b ^ self.xor_value for b in seed)
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_security_access.py -v`
Expected: PASS (2 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/security_access.py tests/test_security_access.py
git commit -m "feat: algoritmo seed-key placeholder (XOR) para security access"
```

---

### Task 3: `SimulatedECU` — suporte a Security Access (0x27) e rotina de pareamento (0x31)

**Files:**
- Modify: `astra_kline/ecu_sim.py`
- Modify: `tests/test_ecu_sim.py`

**Interfaces:**
- Consumes: `SeedKeyAlgorithm`, `XorSeedKeyAlgorithm` (Task 2).
- Produces: `SimulatedECU.__init__` ganha o parâmetro opcional `security_algorithm: SeedKeyAlgorithm | None = None` (padrão `XorSeedKeyAlgorithm(0xFF)`). Comportamento novo: responde a Service `0x27` (subfunction ímpar = request seed com `bytes([0x12, 0x34])`; subfunction par = valida a chave, aplica lockout após 3 tentativas inválidas) e a Service `0x31` com rotina `0xE0` (exige autenticação prévia; sucesso reseta o estado de autenticação).

- [ ] **Step 1: Escrever os testes (falhando)**

Adicionar ao final de `tests/test_ecu_sim.py`:

```python
from astra_kline.security_access import XorSeedKeyAlgorithm


def _authenticated_ecu():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    return ecu, codec


def test_request_seed_returns_fixed_seed():
    ecu, codec = _authenticated_ecu()
    request = codec.build(bytes([0x27, 0x01]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload == bytes([0x67, 0x01, 0x12, 0x34])


def test_send_correct_key_unlocks_and_allows_pairing():
    ecu, codec = _authenticated_ecu()
    ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
    algorithm = XorSeedKeyAlgorithm(0xFF)
    key = algorithm.compute_key(bytes([0x12, 0x34]))
    raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + key))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is False

    raw_pair_response = ecu.on_bytes(codec.build(bytes([0x31, 0xE0])))
    parsed_pair = codec.parse(raw_pair_response)
    assert parsed_pair.payload == bytes([0x71, 0xE0, 0x00])


def test_send_wrong_key_returns_invalid_key_negative_response():
    ecu, codec = _authenticated_ecu()
    ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
    wrong_key = bytes([0x00, 0x00])
    raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + wrong_key))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x35


def test_three_failed_key_attempts_lock_the_module():
    ecu, codec = _authenticated_ecu()
    wrong_key = bytes([0x00, 0x00])
    for _ in range(3):
        ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
        raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + wrong_key))
    parsed = codec.parse(raw_response)
    assert parsed.negative_code == 0x36


def test_pairing_routine_without_unlock_is_denied():
    ecu, codec = _authenticated_ecu()
    raw_response = ecu.on_bytes(codec.build(bytes([0x31, 0xE0])))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x33
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_ecu_sim.py -v`
Expected: FAIL — respostas de serviço `0x27`/`0x31` caem no branch de `serviceNotSupported` (0x11) em vez do comportamento esperado, então as asserções de `parsed.payload`/`negative_code` falham.

- [ ] **Step 3: Implementar as mudanças em `astra_kline/ecu_sim.py`**

Adicionar o import no topo do arquivo:

```python
from astra_kline.security_access import SeedKeyAlgorithm, XorSeedKeyAlgorithm
```

Modificar `__init__` e adicionar os novos handlers:

```python
    def __init__(
        self,
        codec: FrameCodec,
        kb1: int,
        kb2: int,
        target_address: int,
        security_algorithm: SeedKeyAlgorithm | None = None,
    ):
        self.codec = codec
        self.kb1 = kb1
        self.kb2 = kb2
        self.target_address = target_address
        self._state = "IDLE"
        self._dtcs: list[tuple[str, int]] = [("P0300", 0x08)]
        self._security_algorithm = security_algorithm or XorSeedKeyAlgorithm(0xFF)
        self._security_unlocked = False
        self._failed_attempts = 0
        self._last_seed: bytes | None = None
```

Modificar `_handle_request` para incluir os novos serviços:

```python
    def _handle_request(self, raw: bytes) -> bytes:
        parsed = self.codec.parse(raw)
        service = parsed.payload[0]
        if service == 0x1A:
            return self.codec.build(bytes([0x5A]) + b"ASTRA-SIM-ECU")
        if service == 0x18:
            return self._handle_read_dtc()
        if service == 0x14:
            self._dtcs = []
            return self.codec.build(bytes([0x54]))
        if service == 0x21:
            block_id = parsed.payload[1]
            return self._handle_measuring_block(block_id)
        if service == 0x27:
            return self._handle_security_access(parsed.payload)
        if service == 0x31:
            return self._handle_routine_control(parsed.payload)
        return self.codec.build(bytes([0x7F, service, 0x11]))  # 0x11 = serviceNotSupported
```

Adicionar os dois novos métodos (ao final da classe):

```python
    def _handle_security_access(self, payload: bytes) -> bytes:
        subfunction = payload[1]
        if subfunction % 2 == 1:  # subfunction impar = request seed
            self._last_seed = bytes([0x12, 0x34])
            return self.codec.build(bytes([0x67, subfunction]) + self._last_seed)

        # subfunction par = send key
        if self._failed_attempts >= 3:
            return self.codec.build(bytes([0x7F, 0x27, 0x36]))  # exceedNumberOfAttempts

        received_key = payload[2:]
        expected_key = self._security_algorithm.compute_key(self._last_seed or b"")
        if received_key == expected_key:
            self._security_unlocked = True
            self._failed_attempts = 0
            return self.codec.build(bytes([0x67, subfunction]))

        self._failed_attempts += 1
        if self._failed_attempts >= 3:
            return self.codec.build(bytes([0x7F, 0x27, 0x36]))
        return self.codec.build(bytes([0x7F, 0x27, 0x35]))  # invalidKey

    def _handle_routine_control(self, payload: bytes) -> bytes:
        routine_id = payload[1]
        if routine_id == 0xE0:  # PLACEHOLDER: id real de "aprender chave" desconhecido
            if not self._security_unlocked:
                return self.codec.build(bytes([0x7F, 0x31, 0x33]))  # securityAccessDenied
            self._security_unlocked = False
            return self.codec.build(bytes([0x71, 0xE0, 0x00]))
        return self.codec.build(bytes([0x7F, 0x31, 0x31]))  # requestOutOfRange
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_ecu_sim.py -v`
Expected: PASS (11 testes: 6 da Fase 1 + 5 novos)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/ecu_sim.py tests/test_ecu_sim.py
git commit -m "feat: ecu simulada passa a suportar security access e rotina de pareamento"
```

---

### Task 4: `security_access.py` — fluxo completo (request_seed, send_key, unlock)

**Files:**
- Modify: `astra_kline/security_access.py`
- Modify: `tests/test_security_access.py`

**Interfaces:**
- Consumes: `protocol.send_and_receive` (Fase 1); `NegativeResponseError` (Fase 1); `SecurityAccessDeniedError`, `SecurityAccessLockedError` (Task 1); `SimulatedECU`, `SimulatedTransport`, `KWP2000Frame` (usados só nos testes).
- Produces: `request_seed(transport, codec, subfunction: int = 0x01) -> bytes`; `send_key(transport, codec, subfunction: int, key: bytes) -> None`; `unlock(transport, codec, algorithm: SeedKeyAlgorithm, request_subfunction: int = 0x01) -> None`.

- [ ] **Step 1: Escrever os testes (falhando)**

Adicionar ao final de `tests/test_security_access.py`:

```python
import pytest

from astra_kline import protocol, security_access
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import SecurityAccessDeniedError, SecurityAccessLockedError
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_request_seed_returns_seed_bytes():
    transport, codec = _connected()
    seed = security_access.request_seed(transport, codec)
    assert seed == bytes([0x12, 0x34])


def test_unlock_with_correct_algorithm_succeeds():
    transport, codec = _connected()
    security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))  # nao deve levantar


def test_unlock_with_wrong_algorithm_raises_denied():
    transport, codec = _connected()
    with pytest.raises(SecurityAccessDeniedError):
        security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0x00))


def test_three_failed_unlocks_lock_the_module():
    transport, codec = _connected()
    wrong_algorithm = XorSeedKeyAlgorithm(0x00)
    for _ in range(2):
        with pytest.raises(SecurityAccessDeniedError):
            security_access.unlock(transport, codec, wrong_algorithm)
    with pytest.raises(SecurityAccessLockedError):
        security_access.unlock(transport, codec, wrong_algorithm)
```

Adicionar também o import que falta no topo do arquivo (junto aos já existentes):

```python
from astra_kline.security_access import XorSeedKeyAlgorithm
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_security_access.py -v`
Expected: FAIL com `AttributeError: module 'astra_kline.security_access' has no attribute 'request_seed'`

- [ ] **Step 3: Implementar (adicionar ao final de `astra_kline/security_access.py`)**

```python
from astra_kline import protocol
from astra_kline.errors import NegativeResponseError, SecurityAccessDeniedError, SecurityAccessLockedError
from astra_kline.framing import FrameCodec


def request_seed(transport, codec: FrameCodec, subfunction: int = 0x01) -> bytes:
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x27, subfunction]))
    return parsed.payload[2:]


def send_key(transport, codec: FrameCodec, subfunction: int, key: bytes) -> None:
    try:
        protocol.send_and_receive(transport, codec, payload=bytes([0x27, subfunction]) + key)
    except NegativeResponseError as err:
        if err.code == 0x36:
            raise SecurityAccessLockedError(err.code) from err
        raise SecurityAccessDeniedError(err.code) from err


def unlock(
    transport,
    codec: FrameCodec,
    algorithm: SeedKeyAlgorithm,
    request_subfunction: int = 0x01,
) -> None:
    """Executa o fluxo completo: pede o seed, calcula a chave e a envia."""
    seed = request_seed(transport, codec, request_subfunction)
    key = algorithm.compute_key(seed)
    send_key(transport, codec, request_subfunction + 1, key)
```

Mover o import `from abc import ABC, abstractmethod` (já existente no topo do arquivo) para
continuar no topo — os novos imports acima (`protocol`, `errors`, `framing`) devem ser
adicionados junto aos imports já existentes no início do arquivo, não repetidos no meio.

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_security_access.py -v`
Expected: PASS (6 testes: 2 da Task 2 + 4 novos)

- [ ] **Step 5: Rodar a suite completa para garantir que nada quebrou**

Run: `pytest -v`
Expected: PASS (todos os testes das Fases 1 e 2 até aqui)

- [ ] **Step 6: Commit**

```bash
git add astra_kline/security_access.py tests/test_security_access.py
git commit -m "feat: fluxo completo de security access (request seed, send key, unlock)"
```

---

### Task 5: `remote_pairing.py` — aprendizado de nova chave/telecomando

**Files:**
- Create: `astra_kline/remote_pairing.py`
- Create: `tests/test_remote_pairing.py`

**Interfaces:**
- Consumes: `protocol.send_and_receive` (Fase 1); `NegativeResponseError` (Fase 1); `SecurityAccessDeniedError` (Task 1); `security_access.unlock`, `XorSeedKeyAlgorithm` (Task 4, usado só nos testes); `SimulatedECU`, `SimulatedTransport`, `KWP2000Frame` (usados só nos testes).
- Produces: `LEARN_NEW_KEY_ROUTINE_ID = 0xE0` (constante, placeholder); `learn_new_key(transport, codec) -> None`.

- [ ] **Step 1: Escrever os testes (falhando)**

Criar `tests/test_remote_pairing.py`:

```python
import pytest

from astra_kline import protocol, remote_pairing, security_access
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import SecurityAccessDeniedError
from astra_kline.framing import KWP2000Frame
from astra_kline.security_access import XorSeedKeyAlgorithm
from astra_kline.transport import SimulatedTransport


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_learn_new_key_without_authentication_raises_denied():
    transport, codec = _connected()
    with pytest.raises(SecurityAccessDeniedError):
        remote_pairing.learn_new_key(transport, codec)


def test_learn_new_key_after_authentication_succeeds():
    transport, codec = _connected()
    security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))
    remote_pairing.learn_new_key(transport, codec)  # nao deve levantar
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_remote_pairing.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.remote_pairing'`

- [ ] **Step 3: Implementar `astra_kline/remote_pairing.py`**

```python
"""
Pareamento de telecomando/chave no módulo de Alarme (Pino 8).

O ID de rotina usado abaixo (0xE0) e o formato exato dos parametros sao
PLACEHOLDERS -- o comando real de "aprender nova chave" usado pelo modulo de
alarme do Astra e desconhecido ate termos uma captura real do barramento
(cabo fisico ainda nao disponivel). Requer Security Access previo
(astra_kline.security_access.unlock).
"""

from astra_kline import protocol
from astra_kline.errors import NegativeResponseError, SecurityAccessDeniedError
from astra_kline.framing import FrameCodec

LEARN_NEW_KEY_ROUTINE_ID = 0xE0  # PLACEHOLDER: id real desconhecido, pendente de captura


def learn_new_key(transport, codec: FrameCodec) -> None:
    try:
        protocol.send_and_receive(
            transport, codec, payload=bytes([0x31, LEARN_NEW_KEY_ROUTINE_ID])
        )
    except NegativeResponseError as err:
        if err.code == 0x33:
            raise SecurityAccessDeniedError(err.code) from err
        raise
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_remote_pairing.py -v`
Expected: PASS (2 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/remote_pairing.py tests/test_remote_pairing.py
git commit -m "feat: rotina de pareamento de telecomando/chave (requer security access)"
```

---

### Task 6: CLI (`main.py`) e documentação da Fase 2

**Files:**
- Modify: `main.py`
- Create: `docs/fase2-security-access.md`

**Interfaces:**
- Consumes: `security_access.unlock`, `XorSeedKeyAlgorithm` (Task 4); `remote_pairing.learn_new_key` (Task 5).
- Produces: nova flag `--pair` na CLI, que executa `unlock` seguido de `learn_new_key` sobre o módulo de alarme.

- [ ] **Step 1: Rodar a suite completa antes de mexer na CLI**

Run: `pytest -v`
Expected: PASS (todos os testes das Fases 1 e 2)

- [ ] **Step 2: Modificar `main.py`**

Adicionar os imports no topo (junto aos já existentes):

```python
from astra_kline import remote_pairing, security_access
from astra_kline.security_access import XorSeedKeyAlgorithm
```

Adicionar o argumento `--pair` ao parser (logo após a definição de `--module`):

```python
    parser.add_argument(
        "--pair",
        action="store_true",
        help="Executa Security Access + pareamento de nova chave/telecomando (modulo 'alarme')",
    )
```

Adicionar, logo antes de `transport.close()` no final de `main()`:

```python
    if args.pair:
        print("[*] Executando Security Access (algoritmo placeholder, XOR)...")
        try:
            security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))
            print("[+] Security Access concluido com sucesso.")
            remote_pairing.learn_new_key(transport, codec)
            print("[+] Rotina de pareamento executada com sucesso.")
        except Exception as err:
            print(f"[-] Falha no pareamento: {err}")
```

- [ ] **Step 3: Testar manualmente**

Run: `python main.py --sim --module alarme --pair`
Expected: saída mostrando Security Access e pareamento concluídos com sucesso (o `XorSeedKeyAlgorithm(0xFF)` da CLI bate com o algoritmo padrão do `SimulatedECU`).

- [ ] **Step 4: Escrever `docs/fase2-security-access.md`**

```markdown
# Fase 2 — Security Access + Pareamento de Telecomando

## O que foi implementado

- `astra_kline/errors.py`: `SecurityAccessDeniedError` e `SecurityAccessLockedError`.
- `astra_kline/security_access.py`: fluxo Request Seed -> Compute Key -> Send Key
  (KWP2000 Service 0x27), com `SeedKeyAlgorithm` como interface plugável.
- `astra_kline/remote_pairing.py`: `learn_new_key`, que exige Security Access prévio.
- `SimulatedECU` (Fase 1) ganhou suporte a Service 0x27 (com lockout após 3 tentativas
  invalidas) e a rotina de pareamento (Service 0x31), permitindo testar todo o fluxo
  sem o cabo físico.

## Sobre os placeholders (IMPORTANTE)

**O algoritmo `XorSeedKeyAlgorithm` e o ID de rotina `0xE0` NÃO são os valores reais
usados pelos módulos do Astra G.** São placeholders que existem apenas para exercitar
o fluxo de ponta a ponta contra a ECU simulada. Quando o cabo físico chegar:

1. Capturar o handshake real de Security Access do módulo de alarme (Pino 8) com um
   sniffer (o próprio `SimulatedTransport`/`RealSerialTransport` já loga TX/RX em hex).
2. Implementar uma nova classe `SeedKeyAlgorithm` com o algoritmo real observado.
3. Descobrir o ID real da rotina de pareamento (ou o serviço correto, se não for
   `0x31`) a partir de capturas com uma ferramenta original (ex.: OP-COM) ou por
   engenharia reversa do firmware.

## Como rodar os testes

```bash
pip install -r requirements.txt
pytest -v
```

## Como rodar a CLI manualmente

```bash
python main.py --sim --module alarme --pair
```

Com Docker:

```bash
docker compose run --rm astra python main.py --sim --module alarme --pair
```

## Próximos passos

- Fase 3: GUI em CustomTkinter/Tkinter com sniffer/logger em tempo real.
```

- [ ] **Step 5: Rodar a suite completa novamente**

Run: `pytest -v`
Expected: PASS (todos os testes das Fases 1 e 2, inalterados)

- [ ] **Step 6: Commit**

```bash
git add main.py docs/fase2-security-access.md
git commit -m "feat: CLI de pareamento e documentacao da fase 2"
```
