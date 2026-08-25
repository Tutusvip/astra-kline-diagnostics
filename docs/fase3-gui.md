# Fase 3 — GUI (CustomTkinter) + Sniffer/Logger

## O que foi implementado

- `astra_kline/logging_transport.py`: `LoggingTransport`, um decorator de `ITransport`
  que notifica um callback a cada byte TX/RX -- a base do sniffer, sem precisar mexer em
  `transport.py`, `protocol.py` ou `services.py`.
- `gui/app.py`: janela `AstraApp` com painel de conexao (modo simulado/real, porta,
  modulo), painel de acoes (Ler ECU ID, Ler DTCs, Limpar DTCs, Pareamento) e painel de
  trafego em tempo real.
- `gui_main.py`: ponto de entrada (`python gui_main.py`).

## Como rodar

```bash
pip install -r requirements.txt
python gui_main.py
```

Marque "Modo simulado" (ja vem marcado por padrao), escolha o modulo e clique em
Conectar. Os botoes de acao sao liberados apos a conexao. O painel da direita mostra
cada byte TX/RX em hexadecimal, em tempo real.

Para usar com o cabo real, desmarque "Modo simulado", informe a porta (ex.: COM3) e
lembre de posicionar a chave seletora do cabo no pino correspondente ao modulo
escolhido.

## Testes automatizados x verificacao manual

Os testes em `tests/test_gui_app.py` chamam a logica por tras dos botoes diretamente
(sem thread real, sem `mainloop()`) para verificar que conectar, ler/limpar DTCs e
parear funcionam. **Isso nao substitui abrir a janela de verdade** -- rode
`python gui_main.py` e confira visualmente o layout, os cliques nos botoes de verdade
(com threads reais) e a atualizacao do painel de trafego antes de considerar a fase
pronta para uso no dia a dia.

Durante o desenvolvimento, os testes tambem pegaram um vazamento real: o timer
recorrente `after(100, _poll_queues)` nao era cancelado ao fechar a janela, o que
causava instabilidade ao abrir/fechar a janela varias vezes no mesmo processo. Isso foi
corrigido em `AstraApp.destroy()`.

## Gerando um executavel portatil (.exe)

Para usar em outro computador Windows sem instalar Python nem dependencias:

```powershell
pip install -r requirements-dev.txt
.\build_exe.ps1
```

Isso gera `dist\AstraKLineDiagnostics.exe` (~14MB, arquivo unico). Basta copiar esse
arquivo para outro computador Windows e dar duplo-clique -- nao precisa de Python,
pip, nem nenhuma das dependencias instaladas na maquina de destino.

**Limitacoes do executavel:**

- E especifico para Windows (nao roda em Linux/Mac sem gerar um build separado la).
- O modo `--sim` funciona sem nenhum requisito extra. O modo com cabo real precisa
  que o driver do FTDI FT232RL (VCP) esteja instalado na maquina de destino -- o
  Windows normalmente instala isso sozinho ao conectar o cabo pela primeira vez.
- Cada vez que o codigo da GUI mudar, e preciso rodar `build_exe.ps1` de novo para
  gerar um `.exe` atualizado -- ele nao se atualiza sozinho.

## Proximos passos

Nenhuma fase adicional foi planejada. Quando o cabo fisico chegar, os proximos passos
naturais sao: capturar o handshake real de Security Access (Fase 2) e validar/ajustar
a deteccao de protocolo (Fase 1) contra os modulos reais do Astra.
