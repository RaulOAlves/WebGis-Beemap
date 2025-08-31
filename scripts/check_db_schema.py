#!/usr/bin/env python3
"""
Script para verificar estrutura do banco webgis
"""

import psycopg2
import os
from dotenv import load_dotenv

# Carregar variáveis do .env
load_dotenv('../.env')

try:
    # Conectar ao banco
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST'),
        port=int(os.getenv('DB_PORT', 5432)),
        database=os.getenv('DB_NAME'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )
    
    cur = conn.cursor()
    
    print("=== VERIFICANDO BANCO WEBGIS ===\n")
    
    # Listar schemas
    print("Schemas disponíveis:")
    cur.execute("""
        SELECT schema_name 
        FROM information_schema.schemata 
        WHERE schema_name NOT IN ('information_schema', 'pg_catalog', 'pg_toast')
        ORDER BY schema_name;
    """)
    
    schemas = cur.fetchall()
    for schema in schemas:
        print(f"  - {schema[0]}")
    
    print("\n" + "="*50)
    
    # Listar tabelas no schema webgis
    print("\nTabelas no schema webgis:")
    cur.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'webgis' 
        ORDER BY table_name;
    """)
    
    tables = cur.fetchall()
    for table in tables:
        print(f"  - {table[0]}")
    
    print("\n" + "="*50)
    
    # Procurar tabelas que contenham 'municipio' no nome
    print("\nTabelas que contêm 'municipio' no nome:")
    cur.execute("""
        SELECT table_schema, table_name 
        FROM information_schema.tables 
        WHERE table_name ILIKE '%municipio%'
        ORDER BY table_schema, table_name;
    """)
    
    municipio_tables = cur.fetchall()
    for schema, table in municipio_tables:
        print(f"  - {schema}.{table}")
    
    # Se encontrar tabela de municípios, mostrar estrutura
    if municipio_tables:
        print("\n" + "="*50)
        for schema, table in municipio_tables:
            print(f"\nEstrutura da tabela {schema}.{table}:")
            cur.execute(f"""
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_schema = '{schema}' AND table_name = '{table}'
                ORDER BY ordinal_position;
            """)
            
            columns = cur.fetchall()
            for col_name, data_type, nullable, default in columns:
                print(f"  - {col_name}: {data_type} {'NULL' if nullable == 'YES' else 'NOT NULL'} {f'DEFAULT {default}' if default else ''}")
    
    conn.close()
    print("\n✅ Verificação concluída!")

except Exception as e:
    print(f"❌ Erro: {e}")
