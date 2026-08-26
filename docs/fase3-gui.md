# Fase 3 — GUI (CustomTkinter) + Sniffer/Logger

## O que foi implementado

- `astra_kline/logging_transport.py`: `LoggingTransport`, um decorator de `ITransport`
  que notifica um callback a cada byte TX/RX -- a base do sniffer, sem precisar mexer em
  `transport.py`, `protocol.py` ou `services.py`.
- `gui/app.py`: janela `AstraApp` com painel de conexao (modo simulado/real, porta,
  modulo), painel de acoes (Ler ECU ID, Ler DTCs, Limpar DTCs, Pareamento), uma
  tabela de DTCs (codigo + status) e painel de trafego em tempo real (ocultavel via
  checkbox "Mostrar trafego (sniffer)").
- `gui_main.py`: ponto de entrada (`python gui_main.py`).

## Pesquisa de UX em ferramentas similares

Uma pesquisa comparando a interface de ForScan, Car Scanner ELM OBD2, ScanMyOpel,
OP-COM e ferramentas Python open-source (pyOBDA, PyOBD-Dashboard, obd_gui) encontrou
3 padroes recorrentes:

1. **Log de trafego bruto oculto por padrao/opcional** — a maioria das ferramentas
   voltadas ao usuario final esconde o log hex/AT bruto atras de uma opcao avancada,
   mostrando por padrao so resultados interpretados. Aplicado: checkbox "Mostrar
   trafego (sniffer)" (o painel continua visivel por padrao aqui, ja que entender o
   trafego bruto e parte do proposito desta ferramenta -- diferente de um scanner
   comercial focado so no resultado).
2. **DTCs em lista/tabela com codigo + status, nao em texto corrido** — aplicado: os
   DTCs agora aparecem numa `ttk.Treeview` (colunas Codigo/Status) atualizada ao vivo
   pelo botao "Ler DTCs", em vez de linhas soltas no painel de Resultados.
3. **Organizacao por modulo como eixo estrutural** (arvore/abas de modulo, com
   Identificacao/DTC/Dados ao vivo dentro de cada um) em vez de um dropdown unico +
   barra de botoes generica. **Nao aplicado ainda** — documentado como melhoria
   futura em [melhorias-futuras.md](melhorias-futuras.md#gui-organizar-por-módulo-em-vez-de-dropdown-único--botões-genéricos),
   ja que com só 3 modulos o ganho nao justifica a complexidade agora.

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

## Icone e identidade no Windows

- `gui/assets/icon.ico`: icone proprio (um "K" estilizado com uma linha ondulada,
  cores do tema `#1D1E1E`/`#1F6AA5`), embutido no `.exe` via `--icon` e usado como
  icone da janela em runtime (`gui/app.py:icon_path()`), tanto rodando de
  codigo-fonte quanto no executavel empacotado.
- `gui_main.py` define um `AppUserModelID` (`SetCurrentProcessExplicitAppUserModelID`)
  antes de criar a janela -- sem isso o Windows agrupa a janela sob a identidade
  generica do processo, o que afeta o icone mostrado na barra de tarefas e o
  comportamento de "Fixar na barra de tarefas".

## Gerando um instalador (.exe com assistente)

Para distribuir como um instalador de verdade (Menu Iniciar, atalho opcional na
Area de Trabalho, desinstalador) em vez do `.exe` portatil avulso:

```powershell
winget install JRSoftware.InnoSetup   # uma vez so, se ainda nao tiver
.\build_exe.ps1                       # gera dist\AstraKLineDiagnostics.exe primeiro
.\build_installer.ps1
```

Isso gera `dist\AstraKLineDiagnostics-Setup.exe` via Inno Setup (`installer.iss`).
O assistente sai em portugues (usa `BrazilianPortuguese.isl`), instala por padrao em
`Program Files\Astra K-Line Diagnostics`, cria os atalhos e o desinstalador
automaticamente. Como instala em `Program Files`, o Windows pede confirmacao de UAC
(administrador) ao rodar o instalador -- isso e normal e esperado.

## Proximos passos

Nenhuma fase adicional foi planejada. Quando o cabo fisico chegar, os proximos passos
naturais sao: capturar o handshake real de Security Access (Fase 2) e validar/ajustar
a deteccao de protocolo (Fase 1) contra os modulos reais do Astra.
