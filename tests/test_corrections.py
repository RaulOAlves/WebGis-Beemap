#!/usr/bin/env python3
"""
Script para testar as correções do mapbiomas_processor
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
    
    print("=== TESTANDO CORREÇÕES DO MAPBIOMAS_PROCESSOR ===\n")
    
    # 1. Verificar estrutura da tabela mapbiomas_uso_solo
    print("1. Verificando estrutura da tabela mapbiomas_uso_solo:")
    cur.execute("""
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns 
        WHERE table_schema = 'webgis' AND table_name = 'mapbiomas_uso_solo'
        ORDER BY ordinal_position;
    """)
    
    columns = cur.fetchall()
    for col_name, data_type, nullable, default in columns:
        print(f"   - {col_name}: {data_type} {'NULL' if nullable == 'YES' else 'NOT NULL'} {f'DEFAULT {default}' if default else ''}")
    
    print("\n" + "="*60)
    
    # 2. Verificar se code_muni está correto
    print("\n2. Verificando campo code_muni:")
    code_muni_exists = any(col[0] == 'code_muni' for col in columns)
    cod_mun_exists = any(col[0] == 'cod_mun' for col in columns)
    
    if code_muni_exists:
        print("   ✅ Campo 'code_muni' existe")
        # Verificar tipo
        code_muni_type = next((col[1] for col in columns if col[0] == 'code_muni'), None)
        if code_muni_type == 'double precision':
            print("   ✅ Tipo 'double precision' correto")
        else:
            print(f"   ❌ Tipo incorreto: {code_muni_type} (esperado: double precision)")
    else:
        print("   ❌ Campo 'code_muni' NÃO existe")
    
    if cod_mun_exists:
        print("   ⚠️ Campo antigo 'cod_mun' ainda existe - precisa ser removido")
    else:
        print("   ✅ Campo antigo 'cod_mun' foi removido corretamente")
    
    print("\n" + "="*60)
    
    # 3. Verificar dados existentes
    print("\n3. Verificando dados existentes:")
    cur.execute("SELECT COUNT(*) FROM webgis.mapbiomas_uso_solo;")
    count = cur.fetchone()[0]
    print(f"   Total de registros: {count}")
    
    if count > 0:
        try:
            cur.execute("""
                SELECT code_muni, nome_muni, codigo_classe, ano 
                FROM webgis.mapbiomas_uso_solo 
                LIMIT 3;
            """)
            rows = cur.fetchall()
            print("   Primeiros registros:")
            for code_muni, nome_muni, codigo_classe, ano in rows:
                print(f"     code_muni: {code_muni} ({type(code_muni).__name__})")
                print(f"     nome_muni: {nome_muni}")
                print(f"     codigo_classe: {codigo_classe}, ano: {ano}")
                print()
        except Exception as e:
            print(f"   ❌ Erro ao consultar dados: {e}")
    
    print("\n" + "="*60)
    
    # 4. Verificar compatibilidade com tabela municipios
    print("\n4. Verificando compatibilidade com tabela municipios:")
    cur.execute("""
        SELECT code_muni, name_muni 
        FROM webgis.municipios 
        WHERE name_muni ILIKE '%são joão da boa vista%'
        LIMIT 1;
    """)
    
    municipio = cur.fetchone()
    if municipio:
        code_muni_ref, name_muni_ref = municipio
        print(f"   Município referência: {name_muni_ref}")
        print(f"   code_muni: {code_muni_ref} ({type(code_muni_ref).__name__})")
        
        # Verificar se tipos são compatíveis
        if isinstance(code_muni_ref, float):
            print("   ✅ Tipo float/double precision compatível")
        else:
            print(f"   ⚠️ Tipo inesperado: {type(code_muni_ref)}")
    
    print("\n" + "="*60)
    
    # 5. Testar JOIN entre tabelas
    print("\n5. Testando JOIN entre tabelas:")
    try:
        cur.execute("""
            SELECT COUNT(*) 
            FROM webgis.mapbiomas_uso_solo mb
            JOIN webgis.municipios m ON mb.code_muni = m.code_muni;
        """)
        join_count = cur.fetchone()[0]
        print(f"   ✅ JOIN funcionando: {join_count} registros encontrados")
    except Exception as e:
        print(f"   ❌ Erro no JOIN: {e}")
    
    conn.close()
    print("\n✅ Verificação concluída!")

except Exception as e:
    print(f"❌ Erro: {e}")
