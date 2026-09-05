"""
Constantes de tempo das normas ISO 9141-2 e ISO 14230-2 (KWP2000).
Todos os valores em segundos.
"""

# ISO 14230-2 (KWP2000)
P1_MIN = 0.000   # tempo mínimo entre bytes de uma mensagem da ECU
P1_MAX = 0.020   # tempo máximo entre bytes de uma mensagem da ECU
P2_MIN = 0.025   # tempo mínimo antes da ECU responder ao tester
P2_MAX = 0.050   # tempo máximo antes da ECU responder ao tester
P3_MIN = 0.055   # tempo mínimo entre o fim de uma resposta e a próxima mensagem do tester
P3_MAX = 5.000   # tempo máximo antes da ECU voltar ao modo não-diagnóstico
P4_MIN = 0.005   # tempo mínimo entre bytes de uma mensagem do tester
P4_MAX = 0.020   # tempo máximo entre bytes de uma mensagem do tester

# ISO 9141-2 (sequência de 5-baud init)
W1_MAX = 0.300   # tempo máximo entre o fim do wake-up e o Sync Byte (0x55)
W4_MAX = 0.050   # tempo máximo entre o último KeyByte e a confirmação do tester
W5_MIN = 0.300   # tempo mínimo de espera antes de tentar um novo wake-up

# Timeout usado para "fechar" a leitura de uma resposta KW82 por ausência de novos bytes
# (KW82 não tem um campo de tamanho explícito no cabeçalho).
KW82_INTERBYTE_TIMEOUT = 0.020

# Timeout para ler de volta o eco half-duplex do que acabamos de escrever.
# NAO e um valor de norma ISO -- P4_MAX (usado aqui antes) e sobre o
# espacamento ENTRE BYTES que o TESTER envia, nao sobre quanto tempo esperar
# a volta do proprio eco via USB. Captura real (05/09/2026) mostrou
# `fast_init()` falhando systematicamente com EchoMismatchError enquanto um
# script manual com timeout de 0.5s lia o eco correto sem falha nenhuma --
# 0.020s e curto demais pra latencia tipica de adaptadores FTDI USB-serial.
ECHO_READ_TIMEOUT = 0.200

# ISO 14230-4 (Fast Init) -- confirmado em campo (04/09/2026) que a ECU do
# motor do Astra G acorda com esse padrão em vez do 5-baud init.
FAST_INIT_LOW_SECONDS = 0.025   # pulso baixo (Tidle -> Twup low)
FAST_INIT_HIGH_SECONDS = 0.025  # volta ao alto antes de comecar a transmitir
# Espera entre o fim do pulso e o primeiro byte do StartCommunication. O
# valor exato da janela permitida pela ISO 14230-4 nao foi verificado com
# uma fonte primaria. Aumentado de 0.025 para 0.100 em 05/09/2026: captura
# real (logs/2026-09-05_fast_init_capture.txt) mostrou a ECU do motor
# respondendo de forma consistente e deterministica com um generalReject
# fixo (7F F0 10) citando um servico (0xF0) que nunca enviamos -- suspeita de
# que o settle de 25ms era curto demais para a linha estabilizar antes do
# primeiro byte real, fazendo a ECU sincronizar com bits errados.
FAST_INIT_SETTLE_SECONDS = 0.100
