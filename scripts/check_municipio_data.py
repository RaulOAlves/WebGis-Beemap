#!/usr/bin/env python3
"""
Script para verificar dados das tabelas de municípios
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
    
    print("=== VERIFICANDO DADOS DAS TABELAS DE MUNICÍPIOS ===\n")
    
    # Verificar tabela webgis.municipios
    print("1. Tabela webgis.municipios:")
    cur.execute("""
        SELECT COUNT(*) FROM webgis.municipios;
    """)
    count = cur.fetchone()[0]
    print(f"   Total de registros: {count}")
    
    if count > 0:
        cur.execute("""
            SELECT code_muni, name_muni, abbrev_state 
            FROM webgis.municipios 
            WHERE name_muni ILIKE '%são joão da boa vista%'
            LIMIT 5;
        """)
        rows = cur.fetchall()
        print("   Exemplo - São João da Boa Vista:")
        for code_muni, name_muni, abbrev_state in rows:
            print(f"     code_muni: {code_muni} ({type(code_muni).__name__})")
            print(f"     name_muni: {name_muni}")
            print(f"     abbrev_state: {abbrev_state}")
    
    print("\n" + "="*50)
    
    # Verificar tabela webgis.municipios_sp_geom 
    print("\n2. Tabela webgis.municipios_sp_geom:")
    cur.execute("""
        SELECT COUNT(*) FROM webgis.municipios_sp_geom;
    """)
    count = cur.fetchone()[0]
    print(f"   Total de registros: {count}")
    
    if count > 0:
        cur.execute("""
            SELECT cod_ibge, nome_municipio, uf 
            FROM webgis.municipios_sp_geom 
            WHERE nome_municipio ILIKE '%são joão da boa vista%'
            LIMIT 5;
        """)
        rows = cur.fetchall()
        print("   Exemplo - São João da Boa Vista:")
        for cod_ibge, nome_municipio, uf in rows:
            print(f"     cod_ibge: {cod_ibge} ({type(cod_ibge).__name__})")
            print(f"     nome_municipio: {nome_municipio}")
            print(f"     uf: {uf}")
    
    print("\n" + "="*50)
    
    # Verificar se tabela mapbiomas_uso_solo já existe e tem dados
    print("\n3. Tabela webgis.mapbiomas_uso_solo:")
    cur.execute("""
        SELECT COUNT(*) FROM webgis.mapbiomas_uso_solo;
    """)
    count = cur.fetchone()[0]
    print(f"   Total de registros: {count}")
    
    if count > 0:
        cur.execute("""
            SELECT code_muni, nome_muni 
            FROM webgis.mapbiomas_uso_solo 
            LIMIT 5;
        """)
        rows = cur.fetchall()
        print("   Primeiros registros:")
        for code_muni, nome_muni in rows:
            print(f"     code_muni: {code_muni} ({type(code_muni).__name__})")
            print(f"     nome_muni: {nome_muni}")
    
    conn.close()
    print("\n✅ Verificação concluída!")

except Exception as e:
    print(f"❌ Erro: {e}")
