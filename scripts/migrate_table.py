#!/usr/bin/env python3
"""
Script para migrar a tabela mapbiomas_uso_solo para a nova estrutura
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
    
    print("=== MIGRANDO TABELA MAPBIOMAS_USO_SOLO ===\n")
    
    # 1. Verificar estrutura atual
    print("1. Verificando estrutura atual:")
    cur.execute("""
        SELECT column_name, data_type 
        FROM information_schema.columns 
        WHERE table_schema = 'webgis' AND table_name = 'mapbiomas_uso_solo'
        ORDER BY ordinal_position;
    """)
    
    columns = cur.fetchall()
    print("   Colunas atuais:")
    for col_name, data_type in columns:
        print(f"     - {col_name}: {data_type}")
    
    print("\n" + "="*50)
    
    # 2. Verificar se precisa fazer backup dos dados
    cur.execute("SELECT COUNT(*) FROM webgis.mapbiomas_uso_solo;")
    count = cur.fetchone()[0]
    print(f"\n2. Dados existentes: {count} registros")
    
    if count > 0:
        print("   Criando backup dos dados...")
        
        # Criar tabela de backup
        cur.execute("""
            CREATE TABLE IF NOT EXISTS webgis.mapbiomas_uso_solo_backup AS 
            SELECT * FROM webgis.mapbiomas_uso_solo;
        """)
        
        print("   ✅ Backup criado em 'mapbiomas_uso_solo_backup'")
    
    print("\n" + "="*50)
    
    # 3. Alterar estrutura da tabela
    print("\n3. Alterando estrutura da tabela:")
    
    # Verificar se coluna code_muni já existe
    code_muni_exists = any(col[0] == 'code_muni' for col in columns)
    cod_mun_exists = any(col[0] == 'cod_mun' for col in columns)
    
    if not code_muni_exists and cod_mun_exists:
        print("   Renomeando coluna cod_mun para code_muni...")
        cur.execute("""
            ALTER TABLE webgis.mapbiomas_uso_solo 
            RENAME COLUMN cod_mun TO code_muni;
        """)
        print("   ✅ Coluna renomeada")
        
        # Alterar tipo da coluna
        print("   Alterando tipo de TEXT para DOUBLE PRECISION...")
        cur.execute("""
            ALTER TABLE webgis.mapbiomas_uso_solo 
            ALTER COLUMN code_muni TYPE DOUBLE PRECISION USING code_muni::DOUBLE PRECISION;
        """)
        print("   ✅ Tipo alterado")
        
    elif code_muni_exists:
        print("   ✅ Coluna code_muni já existe")
        
        # Verificar se precisa alterar o tipo
        code_muni_type = next((col[1] for col in columns if col[0] == 'code_muni'), None)
        if code_muni_type != 'double precision':
            print(f"   Alterando tipo de {code_muni_type} para DOUBLE PRECISION...")
            cur.execute("""
                ALTER TABLE webgis.mapbiomas_uso_solo 
                ALTER COLUMN code_muni TYPE DOUBLE PRECISION USING code_muni::DOUBLE PRECISION;
            """)
            print("   ✅ Tipo alterado")
    
    # 4. Recriar índices com nomes corretos
    print("\n4. Recriando índices:")
    
    # Remover índices antigos se existirem
    indices_antigos = [
        "idx_mapbiomas_new_cod_mun",
        "idx_mapbiomas_new_cod_mun_ano"
    ]
    
    for indice in indices_antigos:
        try:
            cur.execute(f"DROP INDEX IF EXISTS webgis.{indice};")
            print(f"   Removido índice antigo: {indice}")
        except:
            pass
    
    # Criar novos índices
    indices_novos = [
        "CREATE INDEX IF NOT EXISTS idx_mapbiomas_code_muni ON webgis.mapbiomas_uso_solo (code_muni);",
        "CREATE INDEX IF NOT EXISTS idx_mapbiomas_classe ON webgis.mapbiomas_uso_solo (codigo_classe);",
        "CREATE INDEX IF NOT EXISTS idx_mapbiomas_ano ON webgis.mapbiomas_uso_solo (ano);",
        "CREATE INDEX IF NOT EXISTS idx_mapbiomas_code_muni_ano ON webgis.mapbiomas_uso_solo (code_muni, ano);",
        "CREATE INDEX IF NOT EXISTS idx_mapbiomas_geom ON webgis.mapbiomas_uso_solo USING GIST (geometry);"
    ]
    
    for sql in indices_novos:
        try:
            cur.execute(sql)
            print(f"   ✅ Índice criado")
        except Exception as e:
            print(f"   ⚠️ Erro ao criar índice: {e}")
    
    # 5. Recriar constraint UNIQUE
    print("\n5. Recriando constraint UNIQUE:")
    
    # Remover constraint antiga se existir
    try:
        cur.execute("""
            ALTER TABLE webgis.mapbiomas_uso_solo 
            DROP CONSTRAINT IF EXISTS unique_municipio_classe_ano;
        """)
        cur.execute("""
            ALTER TABLE webgis.mapbiomas_uso_solo 
            DROP CONSTRAINT IF EXISTS mapbiomas_uso_solo_cod_mun_codigo_classe_ano_key;
        """)
    except:
        pass
    
    # Criar nova constraint
    try:
        cur.execute("""
            ALTER TABLE webgis.mapbiomas_uso_solo 
            ADD CONSTRAINT unique_municipio_classe_ano 
            UNIQUE (code_muni, codigo_classe, ano);
        """)
        print("   ✅ Constraint UNIQUE criada")
    except Exception as e:
        if "already exists" in str(e):
            print("   ✅ Constraint UNIQUE já existe")
        else:
            print(f"   ⚠️ Erro ao criar constraint: {e}")
    
    # 6. Verificar estrutura final
    print("\n6. Verificando estrutura final:")
    cur.execute("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns 
        WHERE table_schema = 'webgis' AND table_name = 'mapbiomas_uso_solo'
        ORDER BY ordinal_position;
    """)
    
    columns_final = cur.fetchall()
    for col_name, data_type, nullable in columns_final:
        status = "✅" if col_name == 'code_muni' and data_type == 'double precision' else ""
        print(f"   {status} {col_name}: {data_type} {'NULL' if nullable == 'YES' else 'NOT NULL'}")
    
    conn.commit()
    print("\n✅ Migração concluída com sucesso!")
    
    # 7. Teste final
    print("\n7. Teste final - JOIN com tabela municipios:")
    try:
        cur.execute("""
            SELECT COUNT(*) 
            FROM webgis.mapbiomas_uso_solo mb
            JOIN webgis.municipios m ON mb.code_muni = m.code_muni;
        """)
        join_count = cur.fetchone()[0]
        print(f"   ✅ JOIN funcionando: {join_count} registros compatíveis")
    except Exception as e:
        print(f"   ❌ Erro no JOIN: {e}")
    
    conn.close()

except Exception as e:
    print(f"❌ Erro: {e}")
    import traceback
    print(traceback.format_exc())
