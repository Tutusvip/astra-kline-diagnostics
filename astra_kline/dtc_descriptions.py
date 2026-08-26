"""
Tabela de descricoes dos codigos DTC genericos (padrao SAE J2012 /
ISO 15031-6) mais comuns -- validos para QUALQUER veiculo, nao sao
especificos do Astra G.

IMPORTANTE: codigos "P" (Powertrain) sao os mais padronizados entre
fabricantes. Codigos "B" (Body), "C" (Chassis) e "U" (Network) genericos
existem, mas sao usados de forma bem menos consistente -- muitos
fabricantes usam faixas proprietarias mesmo dentro do range "generico".
Os poucos B/C/U listados aqui sao os mais citados como genericos em
referencias publicas, nao uma garantia de que valem para o Astra G
especificamente.
"""

DTC_DESCRIPTIONS: dict[str, str] = {
    # Powertrain -- sensores e circuitos de admissao/temperatura
    "P0100": "Circuito do sensor de fluxo de ar (MAF) com defeito",
    "P0101": "Circuito do sensor de fluxo de ar (MAF) fora da faixa esperada",
    "P0102": "Circuito do sensor de fluxo de ar (MAF) com sinal baixo",
    "P0103": "Circuito do sensor de fluxo de ar (MAF) com sinal alto",
    "P0110": "Circuito do sensor de temperatura do ar admitido com defeito",
    "P0115": "Circuito do sensor de temperatura do liquido de arrefecimento com defeito",
    "P0116": "Sensor de temperatura do liquido de arrefecimento fora da faixa esperada",
    "P0117": "Circuito do sensor de temperatura do liquido de arrefecimento com sinal baixo",
    "P0118": "Circuito do sensor de temperatura do liquido de arrefecimento com sinal alto",
    "P0120": "Circuito do sensor/interruptor de posicao do acelerador (A) com defeito",
    "P0125": "Temperatura insuficiente do motor para entrar em malha fechada",
    # Sondas lambda (sensores de oxigenio)
    "P0130": "Circuito da sonda lambda com defeito (Banco 1, Sensor 1)",
    "P0131": "Sinal da sonda lambda baixo (Banco 1, Sensor 1)",
    "P0132": "Sinal da sonda lambda alto (Banco 1, Sensor 1)",
    "P0133": "Resposta lenta da sonda lambda (Banco 1, Sensor 1)",
    "P0134": "Sonda lambda sem atividade detectada (Banco 1, Sensor 1)",
    "P0135": "Circuito do aquecedor da sonda lambda com defeito (Banco 1, Sensor 1)",
    "P0140": "Sonda lambda sem atividade detectada (Banco 1, Sensor 2)",
    "P0141": "Circuito do aquecedor da sonda lambda com defeito (Banco 1, Sensor 2)",
    "P0150": "Circuito da sonda lambda com defeito (Banco 2, Sensor 1)",
    "P0155": "Circuito do aquecedor da sonda lambda com defeito (Banco 2, Sensor 1)",
    "P0160": "Sonda lambda sem atividade detectada (Banco 2, Sensor 2)",
    "P0161": "Circuito do aquecedor da sonda lambda com defeito (Banco 2, Sensor 2)",
    # Mistura ar/combustivel
    "P0170": "Correcao de combustivel fora da faixa (Banco 1)",
    "P0171": "Mistura pobre demais (Banco 1)",
    "P0172": "Mistura rica demais (Banco 1)",
    "P0173": "Correcao de combustivel fora da faixa (Banco 2)",
    "P0174": "Mistura pobre demais (Banco 2)",
    "P0175": "Mistura rica demais (Banco 2)",
    # Injecao
    "P0200": "Circuito dos injetores com defeito",
    "P0201": "Circuito do injetor com defeito -- Cilindro 1",
    "P0202": "Circuito do injetor com defeito -- Cilindro 2",
    "P0203": "Circuito do injetor com defeito -- Cilindro 3",
    "P0204": "Circuito do injetor com defeito -- Cilindro 4",
    "P0217": "Motor em condicao de superaquecimento",
    "P0219": "Motor em condicao de sobre-rotacao",
    "P0220": "Circuito do sensor/interruptor de posicao do acelerador (B) com defeito",
    "P0230": "Circuito primario da bomba de combustivel com defeito",
    # Ignicao / falha de combustao
    "P0300": "Falha de ignicao detectada (multiplos cilindros ou aleatoria)",
    "P0301": "Falha de ignicao detectada -- Cilindro 1",
    "P0302": "Falha de ignicao detectada -- Cilindro 2",
    "P0303": "Falha de ignicao detectada -- Cilindro 3",
    "P0304": "Falha de ignicao detectada -- Cilindro 4",
    "P0325": "Circuito do sensor de detonacao (knock) com defeito",
    "P0335": "Circuito do sensor de posicao do virabrequim com defeito",
    "P0340": "Circuito do sensor de posicao do comando de valvulas com defeito",
    "P0350": "Circuito primario/secundario da bobina de ignicao com defeito",
    # Emissoes
    "P0400": "Fluxo do sistema de recirculacao de gases (EGR) com defeito",
    "P0401": "Fluxo de recirculacao de gases (EGR) insuficiente",
    "P0402": "Fluxo de recirculacao de gases (EGR) excessivo",
    "P0420": "Eficiencia do catalisador abaixo do esperado (Banco 1)",
    "P0430": "Eficiencia do catalisador abaixo do esperado (Banco 2)",
    "P0440": "Sistema de controle de emissoes evaporativas com defeito",
    "P0442": "Vazamento pequeno detectado no sistema de emissoes evaporativas",
    "P0446": "Circuito de controle da valvula de ventilacao (EVAP) com defeito",
    "P0455": "Vazamento grande detectado no sistema de emissoes evaporativas",
    # Diversos powertrain
    "P0500": "Sensor de velocidade do veiculo com defeito",
    "P0505": "Sistema de controle de marcha lenta com defeito",
    "P0510": "Interruptor de posicao de acelerador fechado com defeito",
    "P0560": "Tensao do sistema eletrico fora da faixa esperada",
    "P0600": "Falha na comunicacao serial interna do modulo",
    "P0601": "Erro de checksum na memoria interna do modulo de controle",
    "P0605": "Erro na memoria somente leitura (ROM) do modulo de controle",
    # Transmissao
    "P0700": "Sistema de controle da transmissao com defeito (ver DTCs da TCM)",
    "P0703": "Circuito do interruptor do pedal de freio com defeito",
    "P0705": "Circuito do sensor de posicao da alavanca de cambio com defeito",
    "P0715": "Circuito do sensor de velocidade de entrada/turbina com defeito",
    "P0720": "Circuito do sensor de velocidade de saida com defeito",
    "P0730": "Relacao de marcha incorreta detectada",
    "P0740": "Circuito do embreagem do conversor de torque com defeito",
    # Network (U) -- comunicacao entre modulos
    "U0001": "Falha na rede de comunicacao CAN de alta velocidade",
    "U0100": "Perda de comunicacao com a ECU do motor (ECM/PCM)",
    "U0101": "Perda de comunicacao com o modulo de transmissao (TCM)",
    "U0121": "Perda de comunicacao com o modulo de ABS",
    # Chassis (C) -- exemplos genericos mais citados (ABS/rodas)
    "C0035": "Circuito do sensor de velocidade da roda dianteira esquerda com defeito",
    "C0040": "Circuito do sensor de velocidade da roda dianteira direita com defeito",
    "C0045": "Circuito do sensor de velocidade da roda traseira esquerda com defeito",
    "C0050": "Circuito do sensor de velocidade da roda traseira direita com defeito",
    # Body (B) -- exemplo generico mais citado (airbag)
    "B0001": "Circuito de acionamento do airbag frontal do motorista com defeito",
}


def describe_dtc(code: str) -> str:
    return DTC_DESCRIPTIONS.get(code, "Codigo nao catalogado")
