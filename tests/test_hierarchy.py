#!/usr/bin/env python3
"""
Script para testar e recriar a tabela de hierarquia com a estrutura correta
"""

import os
import sys
from pathlib import Path

# Adicionar o diretório production ao path
sys.path.append(str(Path(__file__).parent))

from mapbiomas_migration import MapBiomasMigration
from dotenv import load_dotenv

load_dotenv()

def test_hierarchy():
    """Testa e recria a hierarquia"""
    print("🧪 Testando nova hierarquia MapBiomas...")
    
    try:
        # Inicializar migrador
        migrator = MapBiomasMigration()
        
        print("📋 Estrutura da nova hierarquia:")
        print("=" * 50)
        
        # Mostrar hierarquia organizada
        for codigo, info in sorted(migrator.hierarquia_mapbiomas.items()):
            indent = "  " * (info["nivel"] - 1)
            pai_info = f" (pai: {info['pai']})" if info["pai"] else ""
            print(f"{indent}{codigo}. {info['nome']} - Nível {info['nivel']}{pai_info}")
        
        print("=" * 50)
        print(f"Total de classes: {len(migrator.hierarquia_mapbiomas)}")
        
        # Verificar se não há códigos duplicados
        codigos = list(migrator.hierarquia_mapbiomas.keys())
        duplicados = set([x for x in codigos if codigos.count(x) > 1])
        
        if duplicados:
            print(f"❌ Códigos duplicados encontrados: {duplicados}")
        else:
            print("✅ Nenhum código duplicado encontrado")
        
        # Testar criação das tabelas
        print("\n🔄 Recriando tabelas com nova hierarquia...")
        
        # Criar tabelas
        migrator.create_new_schema()
        
        # Popular hierarquia
        migrator.populate_hierarchy_table()
        
        print("✅ Hierarquia atualizada com sucesso!")
        
        # Verificar estatísticas
        with migrator.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM mapbiomas_hierarquia;")
                total_hierarquia = cur.fetchone()[0]
                print(f"📊 Total de classes na hierarquia: {total_hierarquia}")
                
                # Mostrar classes por nível
                cur.execute("""
                    SELECT nivel, COUNT(*) as total 
                    FROM mapbiomas_hierarquia 
                    GROUP BY nivel 
                    ORDER BY nivel;
                """)
                
                print("📈 Classes por nível:")
                for nivel, total in cur.fetchall():
                    cur.execute("""
                        SELECT codigo_classe, nome_classe 
                        FROM mapbiomas_hierarquia 
                        WHERE nivel = %s 
                        ORDER BY codigo_classe;
                    """, (nivel,))
                    
                    classes = cur.fetchall()
                    print(f"  Nível {nivel}: {total} classes")
                    
                    if nivel == 1:  # Mostrar classes principais
                        for codigo, nome in classes:
                            print(f"    {codigo}. {nome}")
        
    except Exception as e:
        print(f"❌ Erro no teste: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_hierarchy()
