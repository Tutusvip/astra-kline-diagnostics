"""
Conteudo de referencia explicando os protocolos, servicos KWP2000 e codigos
usados pela ferramenta -- para ajudar a entender o que esta acontecendo
durante o diagnostico, sem precisar consultar a norma.
"""

import customtkinter as ctk

REFERENCE_TEXT = """
PINAGEM DO CONECTOR OBD2 (ASTRA G)

- Pino 7: Motor / Injecao Eletronica (ECU)
- Pino 8: Alarme / Travamento Central / Telecomando
- Pino 12: Imobilizador (Immo 1 / Immo 2)

PROTOCOLOS

- KW82: formato simples de frame (payload + 1 byte de checksum), sem cabecalho
  de tamanho -- a leitura da resposta usa um timeout entre bytes para saber
  quando o frame terminou.
- KWP2000 (ISO 14230): cabecalho com formato/tamanho + enderecos de origem e
  destino + checksum -- a leitura da resposta usa o tamanho informado no
  cabecalho.
- 5-baud init (ISO 9141-2): sequencia de "acordar" o modulo, enviando o
  endereco alvo a 5 bits por segundo. O modulo responde com um Sync Byte
  (0x55) seguido de 2 KeyBytes, que indicam o protocolo suportado.

SERVICOS KWP2000 USADOS NESTA FERRAMENTA

- 0x1A ReadEcuIdentification: le a identificacao do modulo.
- 0x18 ReadDiagnosticTroubleCodesByStatus: le os DTCs (codigos de falha)
  armazenados no modulo.
- 0x14 ClearDiagnosticInformation: apaga os DTCs armazenados.
- 0x21 ReadDataByLocalIdentifier: le "Measuring Blocks" (blocos de
  parametros, ex.: RPM, temperatura do motor).
- 0x27 SecurityAccess: fluxo de autenticacao Seed/Key (pede um "seed",
  calcula uma "key" a partir dele e a envia de volta), necessario antes de
  operacoes privilegiadas como o pareamento de chave.
- 0x31 StartRoutineByLocalIdentifier: dispara rotinas do modulo. Usamos para
  o pareamento de telecomando/chave (ID de rotina 0xE0 -- ver aviso abaixo).

CODIGOS DE RESPOSTA NEGATIVA (formato: 0x7F + servico + codigo)

- 0x11 serviceNotSupported: o modulo nao reconhece o servico pedido.
- 0x21 busyRepeatRequest: o modulo esta ocupado -- NAO e uma falha real, a
  ferramenta reenvia a mensagem automaticamente (ate 3 vezes).
- 0x31 requestOutOfRange: parametro invalido (ex.: numero de bloco de
  medicao que nao existe).
- 0x33 securityAccessDenied: a operacao exige Security Access, que ainda
  nao foi feito (ou falhou).
- 0x35 invalidKey: a chave enviada no Security Access esta errada.
- 0x36 exceedNumberOfAttempts: excesso de tentativas invalidas de Security
  Access -- o modulo fica temporariamente bloqueado.
- 0x78 responsePending: o modulo avisou que ainda esta processando --
  tambem NAO e uma falha real, a ferramenta so espera mais um pouco (sem
  reenviar nada) e le a resposta de novo (ate 5 vezes).

Nota: 0x21 tambem e o ID do servico ReadDataByLocalIdentifier (acima) --
o mesmo byte tem significados diferentes dependendo do contexto (pedido de
servico vs. codigo de resposta negativa).

FORMATO DOS CODIGOS DE FALHA (DTC)

Cada DTC e formado por uma letra de categoria + 4 digitos:

- P = Powertrain (motor / cambio)
- C = Chassis (freios / suspensao)
- B = Body (carroceria / conforto)
- U = Network (rede / comunicacao entre modulos)

Exemplo: P0300 = falha generica de ignicao/combustao (o DTC que a ECU
simulada sempre devolve, para testar o fluxo sem o cabo).

SOBRE OS PLACEHOLDERS (IMPORTANTE)

O algoritmo de Security Access (Seed/Key) e o ID da rotina de pareamento de
chave (0xE0) sao PLACEHOLDERS: funcionam contra o modulo simulado, mas nao
sao confirmados como os valores reais usados pelos modulos do Astra G. So
da para confirmar isso com uma captura real do barramento, quando o cabo
fisico estiver disponivel -- o painel de trafego (sniffer) desta janela
mostra exatamente os bytes trocados, o que ajuda nessa captura.

`security_access.available_algorithms()` traz 6 candidatos prontos para
testar contra um seed/key real quando o cabo chegar. O mais promissor e o
`gm_algorithm_b_corsa_c`: um algoritmo GM real e especifico, documentado
publicamente como usado por uma ECU Corsa C/Barina XC (GM-Europa, mesma
geracao de plataforma do Astra G) -- comece por ele antes dos outros.
""".strip()


def open_reference_window(parent) -> ctk.CTkToplevel:
    window = ctk.CTkToplevel(parent)
    window.title("Referencia - Protocolos e Codigos")
    window.geometry("700x600")

    window.textbox = ctk.CTkTextbox(window, wrap="word")
    window.textbox.pack(fill="both", expand=True, padx=10, pady=10)
    window.textbox.insert("1.0", REFERENCE_TEXT)
    window.textbox.configure(state="disabled")

    return window
