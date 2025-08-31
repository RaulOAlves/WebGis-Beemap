"""
MapBiomas Migration Script - Versão Produção
===========================================

Este script cria a nova estrutura otimizada de banco de dados.
Deve ser executado ANTES do processamento dos dados.
"""

import psycopg2
import json
from typing import Dict, List, Tuple, Optional
import logging
from datetime import datetime
import os
from dotenv import load_dotenv

# Carregar variáveis do .env
load_dotenv()

class MapBiomasMigration:
    def __init__(self):
        """
        Inicializa a migração carregando credenciais do .env
        """
        # Carregar credenciais do .env
        self.connection_params = {
            'host': os.getenv('DB_HOST'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME'),
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASSWORD')
        }
        
        # Validar credenciais
        required_params = ['host', 'database', 'user', 'password']
        missing_params = [param for param in required_params if not self.connection_params[param]]
        
        if missing_params:
            raise ValueError(f"Credenciais faltando no .env: {missing_params}")
        
        self.logger = self._setup_logger()
        
        # Hierarquia CORRETA MapBiomas Coleção 10 
        # Baseada na documentação oficial e sem conflitos de códigos
        self.hierarquia_mapbiomas = {
            # NÍVEL 1 - Classes virtuais para organização hierárquica
            # Estes códigos não aparecem no raster, servem apenas para organização
            100: {"nome": "Floresta", "pai": None, "nivel": 1},
            200: {"nome": "Vegetação Herbácea e Arbustiva", "pai": None, "nivel": 1}, 
            300: {"nome": "Agropecuária", "pai": None, "nivel": 1},
            400: {"nome": "Área não Vegetada", "pai": None, "nivel": 1},
            500: {"nome": "Corpo D'água", "pai": None, "nivel": 1},
            600: {"nome": "Não Observado", "pai": None, "nivel": 1},
            
            # NÍVEL 2 - Floresta (1.x) - CÓDIGOS REAIS DO RASTER
            3: {"nome": "Formação Florestal", "pai": 100, "nivel": 2},
            4: {"nome": "Formação Savânica", "pai": 100, "nivel": 2},
            5: {"nome": "Mangue", "pai": 100, "nivel": 2},
            6: {"nome": "Floresta Alagável", "pai": 100, "nivel": 2},
            49: {"nome": "Restinga Arbórea", "pai": 100, "nivel": 2},
            
            # NÍVEL 2 - Vegetação Herbácea e Arbustiva (2.x)
            11: {"nome": "Campo Alagado e Área Pantanosa", "pai": 200, "nivel": 2},
            12: {"nome": "Formação Campestre", "pai": 200, "nivel": 2},
            32: {"nome": "Apicum", "pai": 200, "nivel": 2},
            29: {"nome": "Afloramento Rochoso", "pai": 200, "nivel": 2},
            50: {"nome": "Restinga Herbácea", "pai": 200, "nivel": 2},
            
            # NÍVEL 2 - Agropecuária (3.x)
            15: {"nome": "Pastagem", "pai": 300, "nivel": 2},
            18: {"nome": "Agricultura", "pai": 300, "nivel": 2},
            9: {"nome": "Silvicultura", "pai": 300, "nivel": 2},
            21: {"nome": "Mosaico de Usos", "pai": 300, "nivel": 2},
            
            # NÍVEL 3 - Agricultura (3.2.x)
            19: {"nome": "Lavoura Temporária", "pai": 18, "nivel": 3},
            36: {"nome": "Lavoura Perene", "pai": 18, "nivel": 3},
            
            # NÍVEL 4 - Lavoura Temporária (3.2.1.x)
            39: {"nome": "Soja", "pai": 19, "nivel": 4},
            20: {"nome": "Cana", "pai": 19, "nivel": 4},
            40: {"nome": "Arroz", "pai": 19, "nivel": 4},
            62: {"nome": "Algodão (beta)", "pai": 19, "nivel": 4},
            41: {"nome": "Outras Lavouras Temporárias", "pai": 19, "nivel": 4},
            
            # NÍVEL 4 - Lavoura Perene (3.2.2.x)
            46: {"nome": "Café", "pai": 36, "nivel": 4},
            47: {"nome": "Citrus", "pai": 36, "nivel": 4},
            35: {"nome": "Dendê", "pai": 36, "nivel": 4},
            48: {"nome": "Outras Lavouras Perenes", "pai": 36, "nivel": 4},
            
            # NÍVEL 2 - Área não Vegetada (4.x)
            23: {"nome": "Praia, Duna e Areal", "pai": 400, "nivel": 2},
            24: {"nome": "Área Urbanizada", "pai": 400, "nivel": 2},
            30: {"nome": "Mineração", "pai": 400, "nivel": 2},
            75: {"nome": "Usina Fotovoltaica (beta)", "pai": 400, "nivel": 2},
            25: {"nome": "Outras Áreas não Vegetadas", "pai": 400, "nivel": 2},
            
            # NÍVEL 2 - Corpo D'água (5.x)
            33: {"nome": "Rio, Lago e Oceano", "pai": 500, "nivel": 2},
            31: {"nome": "Aquicultura", "pai": 500, "nivel": 2},
            
            # NÍVEL 1 - Não Observado (6.x) - código real do raster
            27: {"nome": "Não Observado", "pai": 600, "nivel": 2},
        }
    
    def _setup_logger(self) -> logging.Logger:
        """Configura logging para a migração"""
        logger = logging.getLogger('mapbiomas_migration')
        logger.setLevel(logging.INFO)
        
        # Limpar handlers existentes
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        # Handler para arquivo
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(os.path.dirname(__file__), 'logs', f'migration_{timestamp}.log')
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        
        handler = logging.FileHandler(log_file)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Handler para console
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        return logger
    
    def get_connection(self):
        """Cria conexão com o banco"""
        return psycopg2.connect(**self.connection_params)
    
    def create_new_schema(self):
        """Cria a nova estrutura de tabelas"""
        self.logger.info("Criando nova estrutura de tabelas...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # 1. Criar extensão PostGIS se não existir
                cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
                
                # 2. Criar tabela de hierarquia
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS mapbiomas_hierarquia (
                        codigo_classe INTEGER PRIMARY KEY,
                        nome_classe TEXT NOT NULL,
                        nivel INTEGER NOT NULL,
                        pai_codigo INTEGER REFERENCES mapbiomas_hierarquia(codigo_classe),
                        classe_raiz INTEGER NOT NULL,
                        caminho_completo JSONB,
                        is_folha BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # 3. Criar nova tabela principal
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS mapbiomas_uso_solo (
                        id SERIAL PRIMARY KEY,
                        cod_mun TEXT NOT NULL,
                        nome_muni TEXT NOT NULL,
                        codigo_classe INTEGER NOT NULL REFERENCES mapbiomas_hierarquia(codigo_classe),
                        ano INTEGER NOT NULL,
                        area_ha DECIMAL(12,2) NOT NULL,
                        geometry GEOMETRY(MULTIPOLYGON, 4674) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(cod_mun, codigo_classe, ano)
                    );
                """)
                
                # 4. Criar índices otimizados
                indices = [
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_cod_mun ON mapbiomas_uso_solo (cod_mun);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_classe ON mapbiomas_uso_solo (codigo_classe);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_ano ON mapbiomas_uso_solo (ano);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_cod_mun_ano ON mapbiomas_uso_solo (cod_mun, ano);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_geom ON mapbiomas_uso_solo USING GIST (geometry);",
                    "CREATE INDEX IF NOT EXISTS idx_hierarquia_pai ON mapbiomas_hierarquia (pai_codigo);",
                    "CREATE INDEX IF NOT EXISTS idx_hierarquia_raiz ON mapbiomas_hierarquia (classe_raiz);",
                    "CREATE INDEX IF NOT EXISTS idx_hierarquia_nivel ON mapbiomas_hierarquia (nivel);"
                ]
                
                for sql in indices:
                    try:
                        cur.execute(sql)
                    except Exception as e:
                        self.logger.warning(f"Índice já existe: {e}")
                
                conn.commit()
                self.logger.info("✅ Nova estrutura criada com sucesso!")
    
    def populate_hierarchy_table(self):
        """Popula a tabela de hierarquia"""
        self.logger.info("Populando tabela de hierarquia...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Limpar tabela se existir
                cur.execute("DELETE FROM mapbiomas_hierarquia;")
                
                for codigo, info in self.hierarquia_mapbiomas.items():
                    # Calcular classe raiz
                    classe_raiz = self._get_classe_raiz(codigo)
                    
                    # Criar caminho completo
                    caminho = self._build_caminho_completo(codigo)
                    
                    # Verificar se é folha (não tem filhos)
                    is_folha = not self._has_children(codigo)
                    
                    cur.execute("""
                        INSERT INTO mapbiomas_hierarquia 
                        (codigo_classe, nome_classe, nivel, pai_codigo, classe_raiz, caminho_completo, is_folha)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (codigo_classe) DO UPDATE SET
                            nome_classe = EXCLUDED.nome_classe,
                            nivel = EXCLUDED.nivel,
                            pai_codigo = EXCLUDED.pai_codigo,
                            classe_raiz = EXCLUDED.classe_raiz,
                            caminho_completo = EXCLUDED.caminho_completo,
                            is_folha = EXCLUDED.is_folha;
                    """, (
                        codigo,
                        info['nome'],
                        info['nivel'],
                        info['pai'],
                        classe_raiz,
                        json.dumps(caminho),
                        is_folha
                    ))
                
                conn.commit()
                
                # Verificar resultado
                cur.execute("SELECT COUNT(*) FROM mapbiomas_hierarquia;")
                total = cur.fetchone()[0]
                
                self.logger.info(f"✅ Hierarquia populada com {total} classes!")
                
                # Mostrar resumo por nível
                cur.execute("""
                    SELECT nivel, COUNT(*) as total 
                    FROM mapbiomas_hierarquia 
                    GROUP BY nivel 
                    ORDER BY nivel;
                """)
                
                for nivel, count in cur.fetchall():
                    self.logger.info(f"   Nível {nivel}: {count} classes")
    
    def _get_classe_raiz(self, codigo: int) -> int:
        """Encontra a classe raiz para um código"""
        info = self.hierarquia_mapbiomas[codigo]
        if info['pai'] is None:
            return codigo
        return self._get_classe_raiz(info['pai'])
    
    def _build_caminho_completo(self, codigo: int) -> Dict[str, str]:
        """Constrói o caminho completo da hierarquia"""
        caminho = {}
        current = codigo
        
        while current is not None:
            info = self.hierarquia_mapbiomas[current]
            caminho[str(current)] = info['nome']
            current = info['pai']
        
        return caminho
    
    def _has_children(self, codigo: int) -> bool:
        """Verifica se um código tem filhos"""
        for child_codigo, child_info in self.hierarquia_mapbiomas.items():
            if child_info['pai'] == codigo:
                return True
        return False
    
    def create_views_and_functions(self):
        """Cria views e funções úteis para trabalhar com a nova estrutura"""
        self.logger.info("Criando views e funções auxiliares...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # View para facilitar consultas com hierarquia completa
                cur.execute("""
                    CREATE OR REPLACE VIEW v_mapbiomas_completo AS
                    SELECT 
                        uso.*,
                        h.nome_classe,
                        h.nivel,
                        h.classe_raiz,
                        h.caminho_completo,
                        h.is_folha,
                        (h_raiz.nome_classe) as nome_classe_raiz
                    FROM mapbiomas_uso_solo uso
                    JOIN mapbiomas_hierarquia h ON uso.codigo_classe = h.codigo_classe
                    JOIN mapbiomas_hierarquia h_raiz ON h.classe_raiz = h_raiz.codigo_classe;
                """)
                
                # Função para buscar classes por raiz
                cur.execute("""
                    CREATE OR REPLACE FUNCTION get_classes_por_raiz(raiz_codigo INTEGER)
                    RETURNS TABLE(codigo INTEGER, nome TEXT, nivel INTEGER) AS $$
                    BEGIN
                        RETURN QUERY
                        SELECT codigo_classe, nome_classe, mapbiomas_hierarquia.nivel
                        FROM mapbiomas_hierarquia 
                        WHERE classe_raiz = raiz_codigo
                        ORDER BY nivel, codigo_classe;
                    END;
                    $$ LANGUAGE plpgsql;
                """)
                
                conn.commit()
                self.logger.info("✅ Views e funções criadas com sucesso!")
    
    def validate_migration(self):
        """Valida se a migração foi bem-sucedida"""
        self.logger.info("Validando migração...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Verificar se tabelas existem
                cur.execute("""
                    SELECT table_name FROM information_schema.tables 
                    WHERE table_name IN ('mapbiomas_hierarquia', 'mapbiomas_uso_solo')
                    ORDER BY table_name;
                """)
                
                tables = [row[0] for row in cur.fetchall()]
                expected_tables = ['mapbiomas_hierarquia', 'mapbiomas_uso_solo']
                
                missing_tables = set(expected_tables) - set(tables)
                if missing_tables:
                    self.logger.error(f"❌ Tabelas faltando: {missing_tables}")
                    return False
                
                # Verificar hierarquia
                cur.execute("SELECT COUNT(*) FROM mapbiomas_hierarquia;")
                hierarchy_count = cur.fetchone()[0]
                
                if hierarchy_count == 0:
                    self.logger.error("❌ Tabela de hierarquia vazia!")
                    return False
                
                # Verificar integridade referencial
                cur.execute("""
                    SELECT COUNT(*) FROM mapbiomas_hierarquia h1
                    LEFT JOIN mapbiomas_hierarquia h2 ON h1.pai_codigo = h2.codigo_classe
                    WHERE h1.pai_codigo IS NOT NULL AND h2.codigo_classe IS NULL;
                """)
                
                invalid_refs = cur.fetchone()[0]
                if invalid_refs > 0:
                    self.logger.error(f"❌ {invalid_refs} referências inválidas na hierarquia!")
                    return False
                
                self.logger.info("✅ Migração validada com sucesso!")
                self.logger.info(f"   - {hierarchy_count} classes na hierarquia")
                self.logger.info(f"   - Integridade referencial OK")
                
                return True
    
    def run_full_migration(self):
        """Executa a migração completa"""
        try:
            self.logger.info("🚀 Iniciando migração completa do MapBiomas...")
            
            # 1. Criar nova estrutura
            self.create_new_schema()
            
            # 2. Popular hierarquia
            self.populate_hierarchy_table()
            
            # 3. Criar views e funções
            self.create_views_and_functions()
            
            # 4. Validar migração
            if not self.validate_migration():
                raise Exception("Migração falhou na validação!")
            
            self.logger.info("✅ Migração concluída com sucesso!")
            self.logger.info("📋 Próximos passos:")
            self.logger.info("   1. Execute: python mapbiomas_processor.py")
            self.logger.info("   2. Verifique os dados inseridos")
            
        except Exception as e:
            self.logger.error(f"❌ Erro na migração: {str(e)}")
            raise

# Execução principal
if __name__ == "__main__":
    print("🚀 MapBiomas Migration - Versão Produção")
    print("📋 Credenciais carregadas do arquivo .env")
    
    try:
        # Executar migração (credenciais vêm do .env automaticamente)
        migration = MapBiomasMigration()
        migration.run_full_migration()
        
        print("\n🎉 MIGRAÇÃO CONCLUÍDA!")
        print("✅ Sistema pronto para processar dados MapBiomas")
        
    except ValueError as e:
        print(f"❌ Erro de configuração: {e}")
        print("Verifique se o arquivo .env contém:")
        print("DB_HOST=seu_host")
        print("DB_PORT=5432")
        print("DB_NAME=seu_banco")
        print("DB_USER=seu_usuario")
        print("DB_PASSWORD=sua_senha")
    except Exception as e:
        print(f"❌ Erro na migração: {e}")
        raise
