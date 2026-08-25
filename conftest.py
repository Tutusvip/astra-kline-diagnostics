# Garante que o pacote astra_kline (na raiz do projeto) seja importável pelos testes,
# independente de onde o pytest for invocado.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
