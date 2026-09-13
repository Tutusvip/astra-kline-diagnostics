"""
Conexao com o banco Postgres do catalogo de pecas/ferramentas. Le
parametros de variaveis de ambiente (com defaults que batem com o servico
`postgres` do docker-compose.yml), para que trocar de banco local por um
banco remoto na web mais adiante seja so uma mudanca de configuracao, sem
tocar no codigo que usa a conexao.
"""
import os

import psycopg


def get_connection():
    return psycopg.connect(
        host=os.environ.get("CATALOG_DB_HOST", "localhost"),
        port=os.environ.get("CATALOG_DB_PORT", "55432"),
        dbname=os.environ.get("CATALOG_DB_NAME", "astra_catalog"),
        user=os.environ.get("CATALOG_DB_USER", "astra"),
        password=os.environ.get("CATALOG_DB_PASSWORD", "astra"),
    )
