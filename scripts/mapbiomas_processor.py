"""
MapBiomas Processor - Versão Produção Otimizada
==============================================

Esta versão trabalha com a nova estrutura de banco otimizada:
- Tabela de hierarquia separada
- Sem campos nivel1-4 (eliminando NaN/None)
- Performance 2-3x melhor
- Código muito mais simples e limpo
- Usa geobr para municípios
- Configuração flexível via config.py
"""

import geopandas as gpd
import rasterio
from rasterio.mask import mask
from rasterio.features import shapes
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
import logging
from datetime import datetime
import tempfile
import os
import requests
from tqdm import tqdm
from typing import Dict, List, Tuple, Optional, Any
import warnings
from dotenv import load_dotenv
import geobr
import numpy as np
from pathlib import Path
import colorama
from colorama import Fore, Style, Back
from shapely.geometry import Polygon, MultiPolygon, shape
import traceback

# Carregar variáveis do .env
load_dotenv()
warnings.filterwarnings('ignore')

# Inicializar colorama para logs coloridos
colorama.init(autoreset=True)

class ColoredFormatter(logging.Formatter):
    """Formatter personalizado para logs coloridos"""
    
    COLORS = {
        'DEBUG': Fore.CYAN,
        'INFO': Fore.GREEN,
        'WARNING': Fore.YELLOW,
        'ERROR': Fore.RED,
        'CRITICAL': Fore.RED + Style.BRIGHT
    }
    
    def format(self, record):
        # Aplicar cor baseada no nível
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{Style.RESET_ALL}"
        
        # Colorir emojis e símbolos especiais
        message = super().format(record)
        
        # Colorir símbolos específicos
        message = message.replace('✅', f'{Fore.GREEN}✅{Style.RESET_ALL}')
        message = message.replace('❌', f'{Fore.RED}❌{Style.RESET_ALL}')
        message = message.replace('⚠️', f'{Fore.YELLOW}⚠️{Style.RESET_ALL}')
        message = message.replace('🚀', f'{Fore.BLUE}🚀{Style.RESET_ALL}')
        message = message.replace('📁', f'{Fore.CYAN}📁{Style.RESET_ALL}')
        message = message.replace('⬇️', f'{Fore.BLUE}⬇️{Style.RESET_ALL}')
        message = message.replace('🔍', f'{Fore.MAGENTA}🔍{Style.RESET_ALL}')
        message = message.replace('🗑️', f'{Fore.RED}🗑️{Style.RESET_ALL}')
        
        return message

# Importar configurações do arquivo externo
try:
    from config import MODO, MUNICIPIO_CONFIG, ESTADO_CONFIG, SERIE_HISTORICA_CONFIG, SERIE_HISTORICA_MUNICIPIO_CONFIG
    CONFIG = {
        "MODO": MODO,
        "MUNICIPIO": MUNICIPIO_CONFIG,
        "ESTADO_COMPLETO": ESTADO_CONFIG,
        "SERIE_HISTORICA": SERIE_HISTORICA_CONFIG,
        "SERIE_HISTORICA_MUNICIPIO": SERIE_HISTORICA_MUNICIPIO_CONFIG
    }
    print(f"✅ Configurações carregadas do config.py")
except ImportError:
    # Configuração padrão caso config.py não exista
    print("⚠️ Arquivo config.py não encontrado, usando configuração padrão")
    CONFIG = {
        "MODO": "MUNICIPIO",
        "MUNICIPIO": {
            "nome": "São João da Boa Vista",
            "estado": "SP",
            "anos": [2023]
        },
        "ESTADO_COMPLETO": {
            "estado": "SP",
            "anos": [2023],
            "limite_municipios": 5
        },
        "SERIE_HISTORICA": {
            "estado": "SP",
            "anos_inicio": 1985,
            "anos_fim": 2024,
            "limite_municipios": None
        },
        "SERIE_HISTORICA_MUNICIPIO": {
            "nome": "São João da Boa Vista",
            "estado": "SP",
            "anos_inicio": 1985,
            "anos_fim": 2024
        }
    }

class MapBiomasProcessorProduction:
    """
    Processador MapBiomas otimizado para produção
    
    Características:sim
    - Usa geobr para municípios automaticamente
    - Sem tratamento de NaN/None em campos hierárquicos
    - Performance 2-3x melhor
    - Código muito mais simples
    - Logs detalhados
    """
    
    def __init__(self, temp_dir: str = None):
        """
        Inicializa o processador carregando credenciais do .env
        
        Args:
            temp_dir: Diretório para arquivos temporários
        """
        # Carregar credenciais do .env
        self.db_params = {
            'host': os.getenv('DB_HOST'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME'),
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASSWORD')
        }
        
        # Validar credenciais
        required_params = ['host', 'database', 'user', 'password']
        missing_params = [param for param in required_params if not self.db_params[param]]
        
        if missing_params:
            raise ValueError(f"Credenciais faltando no .env: {missing_params}")
        
        # Configurar diretório temporário no projeto
        if temp_dir:
            self.temp_dir = Path(temp_dir)
        else:
            # Usar pasta temp dentro do projeto
            project_root = Path(__file__).parent
            self.temp_dir = project_root / 'temp'
        
        self.temp_dir.mkdir(exist_ok=True)
        
        # Criar subpastas organizadas
        self.rasters_dir = self.temp_dir / 'rasters'
        self.clips_dir = self.temp_dir / 'clips'
        self.rasters_dir.mkdir(exist_ok=True)
        self.clips_dir.mkdir(exist_ok=True)
        
        self.logger = self._setup_logger()
        
        # URLs MapBiomas
        self.mapbiomas_base_url = "https://storage.googleapis.com/mapbiomas-public/initiatives/brasil/collection_10/lulc/coverage/"
        
        # Log das configurações de diretórios
        self.logger.info(f"✅ MapBiomasProcessor inicializado com sucesso")
        self.logger.info(f"📁 Diretório temp: {self.temp_dir}")
        self.logger.info(f"📁 Pasta rasters: {self.rasters_dir}")
        self.logger.info(f"📁 Pasta clips: {self.clips_dir}")
        self.logger.info(f"🌐 URL base MapBiomas: {self.mapbiomas_base_url}")
    
    def _setup_logger(self) -> logging.Logger:
        """Configura logging com cores"""
        logger = logging.getLogger('mapbiomas_processor_production')
        logger.setLevel(logging.INFO)
        
        # Limpar handlers existentes
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = Path(__file__).parent / 'logs' / f'mapbiomas_processing_{timestamp}.log'
        log_file.parent.mkdir(exist_ok=True)
        
        # Handler para arquivo (sem cores)
        file_handler = logging.FileHandler(log_file)
        file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
        # Handler para console (com cores)
        console_handler = logging.StreamHandler()
        console_formatter = ColoredFormatter('%(asctime)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
        
        return logger
    
    def get_connection(self):
        """Cria conexão com o banco"""
        return psycopg2.connect(**self.db_params)
    
    def ensure_hierarchy_exists(self):
        """
        Garante que a tabela de hierarquia existe e está populada
        Esta função deve ser chamada antes de processar dados
        """
        self.logger.info("Verificando tabela de hierarquia...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Verificar se existe
                cur.execute("""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_name = 'mapbiomas_hierarquia';
                """)
                
                if cur.fetchone()[0] == 0:
                    self.logger.error("❌ Tabela mapbiomas_hierarquia não existe!")
                    self.logger.error("Execute o script de migração primeiro: python mapbiomas_migration.py")
                    raise Exception("Tabela de hierarquia não encontrada")
                
                # Verificar se está populada
                cur.execute("SELECT COUNT(*) FROM mapbiomas_hierarquia;")
                count = cur.fetchone()[0]
                
                if count == 0:
                    self.logger.error("❌ Tabela mapbiomas_hierarquia está vazia!")
                    self.logger.error("Execute o script de migração primeiro: python mapbiomas_migration.py")
                    raise Exception("Tabela de hierarquia vazia")
                
                self.logger.info(f"✅ Hierarquia OK - {count} classes encontradas")
    
    def create_main_table(self):
        """Cria a tabela principal otimizada"""
        self.logger.info("Criando tabela principal otimizada...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS mapbiomas_uso_solo (
                        id SERIAL PRIMARY KEY,
                        code_muni DOUBLE PRECISION NOT NULL,
                        nome_muni TEXT NOT NULL,
                        codigo_classe INTEGER NOT NULL REFERENCES mapbiomas_hierarquia(codigo_classe),
                        ano INTEGER NOT NULL,
                        area_ha DECIMAL(12,2) NOT NULL,
                        geometry GEOMETRY(MULTIPOLYGON, 4674) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(code_muni, codigo_classe, ano)
                    );
                """)
                
                # Criar índices otimizados
                indices = [
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_code_muni ON mapbiomas_uso_solo (code_muni);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_classe ON mapbiomas_uso_solo (codigo_classe);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_ano ON mapbiomas_uso_solo (ano);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_code_muni_ano ON mapbiomas_uso_solo (code_muni, ano);",
                    "CREATE INDEX IF NOT EXISTS idx_mapbiomas_new_geom ON mapbiomas_uso_solo USING GIST (geometry);"
                ]
                
                for sql in indices:
                    try:
                        cur.execute(sql)
                    except Exception as e:
                        self.logger.warning(f"Índice já existe ou erro: {e}")
                
                # Adicionar constraint UNIQUE se não existir
                try:
                    cur.execute("""
                        ALTER TABLE mapbiomas_uso_solo 
                        ADD CONSTRAINT unique_municipio_classe_ano 
                        UNIQUE (code_muni, codigo_classe, ano);
                    """)
                    self.logger.info("✅ Constraint única adicionada")
                except Exception as e:
                    if "already exists" in str(e) or "duplicate key" in str(e):
                        self.logger.info("✅ Constraint única já existe")
                    else:
                        self.logger.warning(f"Erro ao adicionar constraint: {e}")
                
                conn.commit()
                self.logger.info("✅ Tabela principal criada com sucesso!")
    
    def get_municipio_by_name(self, nome_municipio: str, estado: str = "SP") -> gpd.GeoDataFrame:
        """
        Busca município por nome usando geobr
        
        Args:
            nome_municipio: Nome do município (ex: "São João da Boa Vista")
            estado: Sigla do estado (ex: "SP")
        
        Returns:
            GeoDataFrame com o município encontrado
        """
        self.logger.info(f"Buscando município: {nome_municipio} - {estado}")
        
        try:
            # Baixar municípios usando a sigla do estado (conforme documentação do geobr)
            self.logger.info(f"Baixando municípios do estado {estado}...")
            
            # Usar sigla do estado diretamente (ex: "SP", "RJ")
            municipios = geobr.read_municipality(code_muni=estado, year=2020)
            
            # Buscar município por nome
            mask = municipios['name_muni'].str.contains(nome_municipio, case=False, na=False)
            municipio_encontrado = municipios[mask]
            
            if len(municipio_encontrado) == 0:
                raise ValueError(f"Município '{nome_municipio}' não encontrado em {estado}")
            
            if len(municipio_encontrado) > 1:
                self.logger.warning(f"Múltiplos municípios encontrados para '{nome_municipio}':")
                for _, row in municipio_encontrado.iterrows():
                    self.logger.warning(f"  - {row['name_muni']} (código: {row['code_muni']})")
                # Usar o primeiro encontrado
                municipio_encontrado = municipio_encontrado.iloc[:1]
            
            municipio_info = municipio_encontrado.iloc[0]
            self.logger.info(f"✅ Município encontrado: {municipio_info['name_muni']} (código: {municipio_info['code_muni']})")
            
            # Garantir que está no CRS correto (SIRGAS 2000)
            if municipio_encontrado.crs != 'EPSG:4674':
                municipio_encontrado = municipio_encontrado.to_crs('EPSG:4674')
            
            return municipio_encontrado
            
        except Exception as e:
            self.logger.error(f"Erro ao buscar município: {e}")
            raise
    
    def download_mapbiomas_year(self, year: int) -> Optional[Path]:
        """
        Baixar dados MapBiomas para um ano específico
        
        Args:
            year: Ano a baixar
            
        Returns:
            Caminho para o arquivo baixado ou None se erro
        """
        try:
            filename = f"brazil_coverage_{year}.tif"
            url = f"{self.mapbiomas_base_url}{filename}"
            
            # Salvar na pasta rasters organizada
            local_file = self.rasters_dir / filename
            
            self.logger.info(f"🔍 Verificando arquivo: {local_file}")
            
            # Verificar se arquivo já existe
            if local_file.exists():
                file_size_gb = local_file.stat().st_size / (1024*1024*1024)
                
                # Verificar se arquivo é válido
                try:
                    with rasterio.open(local_file) as test_src:
                        self.logger.info(f"Arquivo {filename} já existe e é válido ({file_size_gb:.2f} GB)")
                        return local_file
                except Exception as e:
                    self.logger.warning(f"Arquivo existente está corrompido, removendo: {e}")
                    local_file.unlink()
                    # Continuar para fazer novo download
            
            self.logger.info(f"Baixando dados MapBiomas para o ano {year}...")
            
            # Fazer requisição com stream
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            # Obter tamanho do arquivo
            total_size = int(response.headers.get('content-length', 0))
            
            # Barra de progresso para download
            with tqdm(total=total_size, unit='iB', unit_scale=True, desc=f"Download {year}") as pbar:
                with open(local_file, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
            
            file_size_gb = local_file.stat().st_size / (1024*1024*1024)
            self.logger.info(f"Download concluído: {local_file} ({file_size_gb:.2f} GB)")
            
            # Verificar se arquivo está íntegro
            try:
                with rasterio.open(local_file) as test_src:
                    self.logger.debug(f"Arquivo válido: CRS={test_src.crs}, Shape={test_src.shape}")
            except Exception as e:
                self.logger.error(f"Arquivo baixado está corrompido: {e}")
                if local_file.exists():
                    local_file.unlink()
                return None
            
            return local_file
            
        except Exception as e:
            self.logger.error(f"Erro ao baixar dados para {year}: {e}")
            return None
    
    def process_municipio_year(self, nome_municipio: str, year: int, estado: str = "SP"):
        """
        Processa um município específico para um ano
        
        Args:
            nome_municipio: Nome do município (ex: "São João da Boa Vista")
            year: Ano a processar
            estado: Sigla do estado
        """
        self.logger.info(f"🚀 Processando {nome_municipio} - {estado} para o ano {year}")
        
        try:
            # 1. Garantir que hierarquia existe
            self.ensure_hierarchy_exists()
            
            # 2. Buscar município
            municipio_gdf = self.get_municipio_by_name(nome_municipio, estado)
            municipio_info = municipio_gdf.iloc[0]
            
            code_muni = float(municipio_info['code_muni'])  # Manter como float para compatibilidade
            nome_muni = municipio_info['name_muni']
            
            self.logger.info(f"Município: {nome_muni} (código: {code_muni})")
            
            # 3. Verificar se já foi processado
            if self._check_already_processed(code_muni, year):
                self.logger.info(f"Município {nome_muni} já processado para {year}")
                return
            
            # 4. Baixar dados MapBiomas
            raster_file = self.download_mapbiomas_year(year)
            if not raster_file:
                raise Exception(f"Falha ao baixar dados para {year}")
            
            # 5. Processar município
            self._process_municipio_raster(raster_file, municipio_gdf, code_muni, nome_muni, year)
            
            self.logger.info(f"✅ {nome_muni} processado com sucesso para {year}")
            
        except Exception as e:
            self.logger.error(f"Erro ao processar {nome_municipio}: {e}")
            raise
    
    def process_estado_completo(self, estado: str, anos: List[int], limite_municipios: Optional[int] = None):
        """
        Processa todos os municípios de um estado para os anos especificados
        
        Args:
            estado: Sigla do estado (ex: "SP")
            anos: Lista de anos para processar
            limite_municipios: Limite de municípios para teste (None = todos)
        """
        self.logger.info(f"🚀 Processando estado completo: {estado}")
        self.logger.info(f"Anos: {anos}")
        
        if limite_municipios:
            self.logger.info(f"Limitando a {limite_municipios} municípios para teste")
        
        try:
            # Garantir que hierarquia existe
            self.ensure_hierarchy_exists()
            
            # Buscar todos os municípios do estado usando geobr
            self.logger.info(f"Carregando todos os municípios de {estado}...")
            
            # Usar sigla do estado diretamente
            municipios = geobr.read_municipality(code_muni=estado, year=2020)
            
            # Aplicar limite se especificado
            if limite_municipios and limite_municipios > 0:
                municipios = municipios.head(limite_municipios)
                self.logger.info(f"Processando {len(municipios)} municípios (limitado)")
            else:
                self.logger.info(f"Processando {len(municipios)} municípios do estado")
            
            # Processar cada município para cada ano
            total_processamentos = len(municipios) * len(anos)
            processamentos_concluidos = 0
            
            for ano in anos:
                self.logger.info(f"\n=== PROCESSANDO ANO {ano} ===")
                
                # Baixar dados MapBiomas para o ano
                raster_file = self.download_mapbiomas_year(ano)
                if not raster_file:
                    self.logger.error(f"Falha ao baixar dados para {ano} - pulando ano")
                    continue
                
                # Processar cada município
                for idx, (_, municipio) in enumerate(municipios.iterrows()):
                    try:
                        code_muni = float(municipio['code_muni'])
                        nome_muni = municipio['name_muni']
                        
                        processamentos_concluidos += 1
                        progresso = (processamentos_concluidos / total_processamentos) * 100
                        
                        self.logger.info(f"[{progresso:.1f}%] Processando {nome_muni} ({code_muni}) - {ano}")
                        
                        # Verificar se já foi processado
                        if self._check_already_processed(code_muni, ano):
                            self.logger.info(f"  ↳ Já processado - pulando")
                            continue
                        
                        # Criar GeoDataFrame com o município
                        municipio_gdf = gpd.GeoDataFrame(
                            [municipio], 
                            geometry=[municipio.geometry], 
                            crs=municipios.crs
                        )
                        
                        # Garantir CRS correto
                        if municipio_gdf.crs != 'EPSG:4674':
                            municipio_gdf = municipio_gdf.to_crs('EPSG:4674')
                        
                        # Processar município
                        self._process_municipio_raster(raster_file, municipio_gdf, code_muni, nome_muni, ano)
                        
                        self.logger.info(f"  ↳ ✅ Concluído")
                        
                    except Exception as e:
                        self.logger.error(f"  ↳ ❌ Erro no município {municipio['name_muni']}: {e}")
                        continue
                
                # LIMPEZA AUTOMÁTICA: Remover raster após processar todos os municípios do ano
                self.logger.info(f"🗑️ Limpando raster do ano {ano} para economizar espaço...")
                self.cleanup_raster_file(raster_file, keep_file=False)
            
            self.logger.info(f"✅ Estado {estado} processado com sucesso!")
            self.logger.info(f"Total de processamentos: {processamentos_concluidos}")
            
        except Exception as e:
            self.logger.error(f"Erro ao processar estado {estado}: {e}")
            raise
    
    def process_serie_historica_completa(self, estado: str, limite_municipios: Optional[int] = None):
        """
        Processa série histórica completa (1985-2024) para um estado
        
        Args:
            estado: Sigla do estado (ex: "SP")
            limite_municipios: Limite de municípios para teste (None = todos)
        """
        anos_completos = self.get_total_years_range()
        
        self.logger.info(f"🚀 PROCESSANDO SÉRIE HISTÓRICA COMPLETA: {estado}")
        self.logger.info(f"📅 Anos: {anos_completos[0]}-{anos_completos[-1]} ({len(anos_completos)} anos)")
        
        if limite_municipios:
            self.logger.info(f"🔢 Limitando a {limite_municipios} municípios para teste")
        else:
            self.logger.info(f"🌍 Processando TODOS os municípios do estado")
        
        # Calcular estimativa de tempo
        total_anos = len(anos_completos)
        self.logger.info(f"⏱️ Estimativa: {total_anos} downloads de rasters (~{total_anos * 0.8:.1f} GB temporários)")
        self.logger.info(f"🗑️ Rasters serão automaticamente removidos após cada ano")
        
        # Confirmar processamento
        print(f"\n{Fore.YELLOW}⚠️ ATENÇÃO: Este processo irá baixar e processar {total_anos} anos de dados!")
        print(f"Cada raster tem ~800MB e será removido automaticamente após o processamento.")
        print(f"Deseja continuar? (Digite 'sim' para confirmar){Style.RESET_ALL}")
        
        confirmacao = input().lower().strip()
        if confirmacao != 'sim':
            self.logger.info("❌ Processamento cancelado pelo usuário")
            return
        
        try:
            # Processar usando o método existente
            self.process_estado_completo(
                estado=estado,
                anos=anos_completos,
                limite_municipios=limite_municipios
            )
            
            self.logger.info(f"🎉 SÉRIE HISTÓRICA COMPLETA FINALIZADA!")
            self.logger.info(f"📊 {len(anos_completos)} anos processados para {estado}")
            
        except Exception as e:
            self.logger.error(f"❌ Erro na série histórica: {e}")
            raise
    
    def process_serie_historica_personalizada(self, estado: str, anos_inicio: int = 1985, anos_fim: int = 2024, limite_municipios: Optional[int] = None):
        """
        Processa série histórica personalizada para um estado
        
        Args:
            estado: Sigla do estado (ex: "SP")
            anos_inicio: Ano inicial da série (padrão: 1985)
            anos_fim: Ano final da série (padrão: 2024)
            limite_municipios: Limite de municípios para teste (None = todos)
        """
        anos_completos = list(range(anos_inicio, anos_fim + 1))
        
        self.logger.info(f"🚀 PROCESSANDO SÉRIE HISTÓRICA PERSONALIZADA: {estado}")
        self.logger.info(f"📅 Anos: {anos_inicio}-{anos_fim} ({len(anos_completos)} anos)")
        
        if limite_municipios:
            self.logger.info(f"🔢 Limitando a {limite_municipios} municípios para teste")
        else:
            self.logger.info(f"🌍 Processando TODOS os municípios do estado")
        
        # Calcular estimativa de tempo
        total_anos = len(anos_completos)
        self.logger.info(f"⏱️ Estimativa: {total_anos} downloads de rasters (~{total_anos * 0.8:.1f} GB temporários)")
        self.logger.info(f"🗑️ Rasters serão automaticamente removidos após cada ano")
        
        # Confirmar processamento
        print(f"\n{Fore.YELLOW}⚠️ ATENÇÃO: Este processo irá baixar e processar {total_anos} anos de dados!")
        print(f"Cada raster tem ~800MB e será removido automaticamente após o processamento.")
        print(f"Deseja continuar? (Digite 'sim' para confirmar){Style.RESET_ALL}")
        
        confirmacao = input().lower().strip()
        if confirmacao != 'sim':
            self.logger.info("❌ Processamento cancelado pelo usuário")
            return
        
        try:
            # Processar usando o método existente
            self.process_estado_completo(
                estado=estado,
                anos=anos_completos,
                limite_municipios=limite_municipios
            )
            
            self.logger.info(f"🎉 SÉRIE HISTÓRICA PERSONALIZADA FINALIZADA!")
            self.logger.info(f"📊 {len(anos_completos)} anos processados para {estado}")
            
        except Exception as e:
            self.logger.error(f"❌ Erro na série histórica: {e}")
            raise
    
    def process_serie_historica_municipio(self, nome_municipio: str, estado: str, anos_inicio: int = 1985, anos_fim: int = 2024):
        """
        Processa série histórica completa para um município específico
        
        Args:
            nome_municipio: Nome do município (ex: "São João da Boa Vista")
            estado: Sigla do estado (ex: "SP")
            anos_inicio: Ano inicial da série (padrão: 1985)
            anos_fim: Ano final da série (padrão: 2024)
        """
        anos_completos = list(range(anos_inicio, anos_fim + 1))
        
        self.logger.info(f"🚀 PROCESSANDO SÉRIE HISTÓRICA COMPLETA PARA MUNICÍPIO")
        self.logger.info(f"🏛️ Município: {nome_municipio} - {estado}")
        self.logger.info(f"📅 Anos: {anos_inicio}-{anos_fim} ({len(anos_completos)} anos)")
        
        # Calcular estimativa de tempo
        total_anos = len(anos_completos)
        self.logger.info(f"⏱️ Estimativa: {total_anos} downloads de rasters (~{total_anos * 0.8:.1f} GB temporários)")
        self.logger.info(f"🗑️ Rasters serão automaticamente removidos após cada ano")
        
        # Confirmar processamento
        print(f"\n{Fore.YELLOW}⚠️ ATENÇÃO: Este processo irá baixar e processar {total_anos} anos de dados!")
        print(f"Cada raster tem ~800MB e será removido automaticamente após o processamento.")
        print(f"Município: {nome_municipio} - {estado}")
        print(f"Período: {anos_inicio}-{anos_fim}")
        print(f"Deseja continuar? (Digite 'sim' para confirmar){Style.RESET_ALL}")
        
        confirmacao = input().lower().strip()
        if confirmacao != 'sim':
            self.logger.info("❌ Processamento cancelado pelo usuário")
            return
        
        try:
            # Garantir que hierarquia existe
            self.ensure_hierarchy_exists()
            
            # Buscar município uma vez só
            municipio_gdf = self.get_municipio_by_name(nome_municipio, estado)
            municipio_info = municipio_gdf.iloc[0]
            code_muni = float(municipio_info['code_muni'])
            nome_muni = municipio_info['name_muni']
            
            self.logger.info(f"✅ Município encontrado: {nome_muni} (código: {code_muni})")
            
            # Processar cada ano
            anos_processados = 0
            anos_ja_existentes = 0
            anos_com_erro = 0
            
            for ano in anos_completos:
                try:
                    progresso = ((anos_processados + anos_ja_existentes + anos_com_erro + 1) / total_anos) * 100
                    self.logger.info(f"\n=== [{progresso:.1f}%] PROCESSANDO ANO {ano} ===")
                    
                    # Verificar se já foi processado
                    if self._check_already_processed(code_muni, ano):
                        self.logger.info(f"✅ Ano {ano} já processado - pulando")
                        anos_ja_existentes += 1
                        continue
                    
                    # Baixar dados MapBiomas para o ano
                    raster_file = self.download_mapbiomas_year(ano)
                    if not raster_file:
                        self.logger.error(f"❌ Falha ao baixar dados para {ano} - pulando ano")
                        anos_com_erro += 1
                        continue
                    
                    # Processar município para este ano
                    self._process_municipio_raster(raster_file, municipio_gdf, code_muni, nome_muni, ano)
                    
                    # LIMPEZA AUTOMÁTICA: Remover raster após processar o ano
                    self.cleanup_raster_file(raster_file, keep_file=False)
                    
                    anos_processados += 1
                    self.logger.info(f"✅ Ano {ano} processado com sucesso!")
                    
                except Exception as e:
                    self.logger.error(f"❌ Erro no ano {ano}: {e}")
                    anos_com_erro += 1
                    continue
            
            # Relatório final
            self.logger.info(f"\n🎉 SÉRIE HISTÓRICA DO MUNICÍPIO FINALIZADA!")
            self.logger.info(f"📊 Estatísticas finais:")
            self.logger.info(f"  • Anos processados: {anos_processados}")
            self.logger.info(f"  • Anos já existentes: {anos_ja_existentes}")
            self.logger.info(f"  • Anos com erro: {anos_com_erro}")
            self.logger.info(f"  • Total: {total_anos} anos")
            
            # Gerar estatísticas do município
            if anos_processados > 0 or anos_ja_existentes > 0:
                stats = self.get_municipio_stats(code_muni)
                if not stats.empty:
                    self.logger.info(f"\n📈 Dados disponíveis no banco:")
                    anos_disponiveis = sorted(stats['ano'].unique())
                    self.logger.info(f"  • Anos: {min(anos_disponiveis)}-{max(anos_disponiveis)} ({len(anos_disponiveis)} anos)")
                    self.logger.info(f"  • Total de registros: {len(stats)}")
                    self.logger.info(f"  • Classes diferentes: {len(stats['codigo_classe'].unique())}")
            
        except Exception as e:
            self.logger.error(f"❌ Erro na série histórica do município: {e}")
            raise

    def _check_already_processed(self, code_muni: float, year: int) -> bool:
        """Verifica se município já foi processado para o ano"""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT COUNT(*) FROM mapbiomas_uso_solo 
                        WHERE code_muni = %s AND ano = %s;
                    """, (code_muni, year))
                    
                    count = cur.fetchone()[0]
                    return count > 0
        except:
            return False
    
    def _process_municipio_raster(self, raster_file: Path, municipio_gdf: gpd.GeoDataFrame, 
                                 code_muni: float, nome_muni: str, year: int):
        """Processa raster para um município específico"""
        
        self.logger.info(f"Processando raster para {nome_muni}...")
        
        # 1. Recortar raster
        clipped_file = self._clip_raster_to_municipio(raster_file, municipio_gdf, code_muni, year)
        
        if not clipped_file:
            self.logger.warning(f"Sem dados para {nome_muni}")
            return
        
        try:
            # 2. Vetorizar
            gdf_vectorized = self._vectorize_raster(clipped_file)
            
            if gdf_vectorized.empty:
                self.logger.warning(f"Nenhum polígono gerado para {nome_muni}")
                return
            
            # 3. Adicionar informações do município
            gdf_vectorized['code_muni'] = code_muni
            gdf_vectorized['nome_muni'] = nome_muni
            gdf_vectorized['ano'] = year
            
            self.logger.info(f"Gerados {len(gdf_vectorized)} polígonos para {nome_muni}")
            
            # 4. Inserir no banco
            self._insert_to_database_new(gdf_vectorized)
            
            self.logger.info(f"✅ Dados inseridos para {nome_muni}")
            
        finally:
            # Limpar arquivo temporário
            if clipped_file and clipped_file.exists():
                clipped_file.unlink()
    
    def _clip_raster_to_municipio(self, raster_file: Path, municipio_gdf: gpd.GeoDataFrame, 
                                 code_muni: float, year: int) -> Optional[Path]:
        """Recorta raster para um município específico"""
        try:
            self.logger.debug(f"Abrindo raster: {raster_file}")
             # Verificar se arquivo existe e é legível
            if not raster_file.exists():
                self.logger.error(f"Arquivo raster não encontrado: {raster_file}")
                return None
            
            # Verificar tamanho do arquivo
            file_size = raster_file.stat().st_size
            if file_size == 0:
                self.logger.error(f"Arquivo raster vazio: {raster_file}")
                return None
            
            self.logger.debug(f"Arquivo raster: {raster_file} ({file_size} bytes)")
            
            try:
                with rasterio.open(raster_file) as src:
                    self.logger.debug(f"Raster aberto: CRS={src.crs}, Shape={src.shape}")
            except Exception as e:
                self.logger.error(f"Erro ao abrir raster para verificação: {e}")
                return None

            with rasterio.open(raster_file) as src:
                self.logger.debug(f"Raster aberto: CRS={src.crs}, Shape={src.shape}")
                
                # Reprojetar se necessário
                if municipio_gdf.crs != src.crs:
                    self.logger.debug(f"Reprojetando de {municipio_gdf.crs} para {src.crs}")
                    municipio_gdf_reproj = municipio_gdf.to_crs(src.crs)
                else:
                    municipio_gdf_reproj = municipio_gdf
                
                # Verificar se geometria está válida
                geom_bounds = municipio_gdf_reproj.bounds
                src_bounds = src.bounds
                
                self.logger.debug(f"Bounds município: {geom_bounds}")
                self.logger.debug(f"Bounds raster: {src_bounds}")
                
                # Verificar se há interseção
                if (geom_bounds.maxx.iloc[0] < src_bounds.left or 
                    geom_bounds.minx.iloc[0] > src_bounds.right or
                    geom_bounds.maxy.iloc[0] < src_bounds.bottom or 
                    geom_bounds.miny.iloc[0] > src_bounds.top):
                    self.logger.warning(f"Município {code_muni} não intersecta com raster")
                    return None
                
                # Preparar geometrias para recorte
                geometries = []
                for geom in municipio_gdf_reproj.geometry:
                    if geom.is_valid:
                        geometries.append(geom.__geo_interface__)
                    else:
                        # Tentar corrigir geometria inválida usando make_valid
                        try:
                            from shapely.validation import make_valid
                            geom_fixed = make_valid(geom)
                            if geom_fixed.is_valid:
                                geometries.append(geom_fixed.__geo_interface__)
                        except Exception as e:
                            self.logger.warning(f"Erro ao corrigir geometria: {e}")
                            # Fallback para buffer(0) se make_valid falhar
                            try:
                                geom_fixed = geom.buffer(0)
                                if geom_fixed.is_valid:
                                    geometries.append(geom_fixed.__geo_interface__)
                            except:
                                continue
                
                if not geometries:
                    self.logger.error(f"Nenhuma geometria válida para recortar")
                    return None
                
                # Recortar raster
                self.logger.debug(f"Recortando raster com {len(geometries)} geometrias")
                
                try:
                    out_image, out_transform = mask(
                        src, 
                        geometries, 
                        crop=True,
                        nodata=src.nodata,
                        filled=True
                    )
                except Exception as e:
                    self.logger.error(f"Erro no recorte: {e}")
                    # Tentar com parâmetros mais simples
                    try:
                        out_image, out_transform = mask(src, geometries, crop=True)
                    except Exception as e2:
                        self.logger.error(f"Erro no recorte simplificado: {e2}")
                        return None
                
                # Verificar se há dados válidos
                if out_image.size == 0:
                    self.logger.warning(f"Recorte resultou em imagem vazia")
                    return None
                
                valid_pixels = out_image[out_image != src.nodata]
                if len(valid_pixels) == 0:
                    self.logger.warning(f"Sem dados válidos no raster para município {code_muni}")
                    return None
                
                self.logger.debug(f"Recorte concluído: shape={out_image.shape}, pixels válidos={len(valid_pixels)}")
                
                # Salvar arquivo temporário na pasta clips
                output_file = self.clips_dir / f"clip_{code_muni}_{year}.tif"
                
                # Preparar metadados
                out_meta = src.meta.copy()
                out_meta.update({
                    "driver": "GTiff",
                    "height": out_image.shape[1],
                    "width": out_image.shape[2],
                    "transform": out_transform,
                    "compress": "lzw",
                    "nodata": src.nodata
                })
                
                # Salvar arquivo
                with rasterio.open(output_file, "w", **out_meta) as dest:
                    dest.write(out_image)
                
                # Verificar se arquivo foi salvo corretamente
                if output_file.exists() and output_file.stat().st_size > 0:
                    self.logger.debug(f"Raster recortado salvo: {output_file}")
                    return output_file
                else:
                    self.logger.error(f"Erro ao salvar arquivo recortado")
                    return None
                
        except Exception as e:
            self.logger.error(f"Erro ao recortar raster para {code_muni}: {str(e)}")
            import traceback
            self.logger.error(f"Traceback: {traceback.format_exc()}")
            return None
    
    def _vectorize_raster(self, raster_file: Path) -> gpd.GeoDataFrame:
        """Vetoriza raster recortado"""
        try:
            self.logger.debug(f"Vetorizando raster: {raster_file}")
            
            with rasterio.open(raster_file) as src:
                image = src.read(1)
                mask_array = image != src.nodata
                
                # Verificar se há pixels válidos
                if not mask_array.any():
                    self.logger.warning("Nenhum pixel válido encontrado no raster")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Extrair polígonos
                results = list(shapes(image, mask=mask_array, transform=src.transform))
                
                if not results:
                    self.logger.warning("Nenhum polígono extraído do raster")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Criar listas para dados
                geometries = []
                values = []
                
                for geom, value in results:
                    if value is not None and value > 0:  # Filtrar valores válidos
                        try:
                            from shapely.geometry import shape, Polygon, MultiPolygon
                            geometry = shape(geom)
                            
                            if geometry is not None and geometry.is_valid and not geometry.is_empty:
                                # Converter Polygon para MultiPolygon se necessário
                                if isinstance(geometry, Polygon):
                                    geometry = MultiPolygon([geometry])
                                elif not isinstance(geometry, MultiPolygon):
                                    # Se não for nem Polygon nem MultiPolygon, tentar converter
                                    if hasattr(geometry, 'geoms'):
                                        # Se for uma coleção de geometrias
                                        polygons = [g for g in geometry.geoms if isinstance(g, Polygon)]
                                        if polygons:
                                            geometry = MultiPolygon(polygons)
                                        else:
                                            continue
                                    else:
                                        continue
                                
                                geometries.append(geometry)
                                values.append(int(value))
                        except Exception as e:
                            self.logger.warning(f"Erro ao processar geometria: {e}")
                            continue
                
                if not geometries:
                    self.logger.warning("Nenhuma geometria válida encontrada")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Verificar se temos o mesmo número de geometrias e valores
                if len(geometries) != len(values):
                    self.logger.error(f"Inconsistência: {len(geometries)} geometrias vs {len(values)} valores")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Criar GeoDataFrame
                try:
                    from shapely.geometry import Polygon, MultiPolygon
                    
                    gdf = gpd.GeoDataFrame({
                        'codigo_classe': values
                    }, geometry=geometries, crs=src.crs)
                    
                    # Verificar se GeoDataFrame foi criado corretamente
                    if gdf.empty or 'geometry' not in gdf.columns or gdf.geometry.empty:
                        self.logger.warning("GeoDataFrame vazio ou sem geometrias")
                        return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                    
                    # GARANTIA ADICIONAL: Converter todas as geometrias para MultiPolygon
                    def ensure_multipolygon(geom):
                        if isinstance(geom, Polygon):
                            return MultiPolygon([geom])
                        elif isinstance(geom, MultiPolygon):
                            return geom
                        else:
                            # Tentar converter outros tipos
                            if hasattr(geom, 'geoms'):
                                polygons = [g for g in geom.geoms if isinstance(g, Polygon)]
                                if polygons:
                                    return MultiPolygon(polygons)
                            # Se não conseguir converter, criar um MultiPolygon vazio válido
                            self.logger.warning(f"Geometria de tipo não suportado: {type(geom)}")
                            return None
                    
                    # Aplicar conversão e filtrar geometrias inválidas
                    gdf['geometry'] = gdf['geometry'].apply(ensure_multipolygon)
                    gdf = gdf.dropna(subset=['geometry']).reset_index(drop=True)
                        
                except Exception as e:
                    self.logger.error(f"Erro ao criar GeoDataFrame: {e}")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Converter para EPSG:4674 se necessário
                if gdf.crs and gdf.crs.to_epsg() != 4674:
                    gdf = gdf.to_crs('EPSG:4674')
                elif not gdf.crs:
                    gdf.set_crs('EPSG:4674', inplace=True)
                
                # Calcular área em hectares
                # Usar projeção adequada para cálculo de área
                gdf_area = gdf.to_crs('EPSG:5880')  # Albers equal area para Brasil
                gdf['area_ha'] = gdf_area.geometry.area / 10000
                
                # Filtrar áreas muito pequenas (< 0.01 ha = 100 m²)
                gdf = gdf[gdf['area_ha'] >= 0.01].copy()
                
                if gdf.empty:
                    self.logger.warning("Todas as geometrias foram filtradas por área muito pequena")
                    return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
                
                # Agrupar por classe para otimizar
                try:
                    # Agrupar geometrias por classe usando dissolve
                    gdf = gdf.dissolve(by='codigo_classe', aggfunc={'area_ha': 'sum'}).reset_index()
                    
                    # CONVERSÃO CRÍTICA: Dissolve pode resultar em Polygon, converter para MultiPolygon
                    from shapely.geometry import Polygon, MultiPolygon
                    
                    def ensure_multipolygon_after_dissolve(geom):
                        if isinstance(geom, Polygon):
                            return MultiPolygon([geom])
                        elif isinstance(geom, MultiPolygon):
                            return geom
                        else:
                            # Tentar converter outros tipos
                            if hasattr(geom, 'geoms'):
                                polygons = [g for g in geom.geoms if isinstance(g, Polygon)]
                                if polygons:
                                    return MultiPolygon(polygons)
                            # Se não conseguir converter, retornar None para filtrar
                            self.logger.warning(f"Geometria de tipo não suportado após dissolve: {type(geom)}")
                            return None
                    
                    # Aplicar conversão após dissolve
                    gdf['geometry'] = gdf['geometry'].apply(ensure_multipolygon_after_dissolve)
                    gdf = gdf.dropna(subset=['geometry']).reset_index(drop=True)
                    
                    self.logger.debug(f"Após dissolve e conversão: {len(gdf)} polígonos MultiPolygon")
                    
                except Exception as e:
                    self.logger.warning(f"Erro no dissolve, mantendo geometrias individuais: {e}")
                
                self.logger.debug(f"Vetorização concluída: {len(gdf)} polígonos")
                return gdf
                
        except Exception as e:
            self.logger.error(f"Erro na vetorização: {str(e)}")
            return gpd.GeoDataFrame(columns=['codigo_classe', 'area_ha', 'geometry'])
    
    def _insert_to_database_new(self, gdf: gpd.GeoDataFrame):
        """
        NOVA FUNÇÃO DE INSERÇÃO - MUITO MAIS SIMPLES!
        
        Sem tratamento de NaN/None em campos hierárquicos
        Sem conversões complexas de tipos
        Apenas validação básica
        """
        if gdf.empty:
            self.logger.warning("GeoDataFrame vazio - nada para inserir")
            return
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    # Preparar dados - MUITO MAIS SIMPLES!
                    data_to_insert = []
                    
                    for _, row in gdf.iterrows():
                        try:
                            # Validações básicas apenas
                            codigo_classe = int(row['codigo_classe'])
                            code_muni = float(row['code_muni'])
                            nome_muni = str(row['nome_muni'])
                            ano = int(row['ano'])
                            area_ha = float(row['area_ha'])
                            
                            # Verificar valores válidos
                            if area_ha <= 0:
                                self.logger.warning(f"Área inválida para classe {codigo_classe}: {area_ha}")
                                continue
                            
                            # Verificar se classe existe na hierarquia
                            cur.execute(
                                "SELECT 1 FROM mapbiomas_hierarquia WHERE codigo_classe = %s;",
                                (codigo_classe,)
                            )
                            
                            if not cur.fetchone():
                                self.logger.warning(f"Classe {codigo_classe} não existe na hierarquia - ignorando")
                                continue
                            
                            # GARANTIA FINAL: Converter geometria para MultiPolygon antes da inserção
                            geom = row['geometry']
                            
                            # LOG DETALHADO: Verificar tipo inicial da geometria
                            self.logger.debug(f"Geometria recebida (classe {codigo_classe}): {type(geom)}")
                            
                            if hasattr(geom, 'wkt'):
                                # Verificar se é Polygon e converter para MultiPolygon
                                if isinstance(geom, Polygon):
                                    geom = MultiPolygon([geom])
                                    self.logger.info(f"🔄 Convertido Polygon para MultiPolygon na inserção (classe {codigo_classe})")
                                elif not isinstance(geom, MultiPolygon):
                                    # Se não for nem Polygon nem MultiPolygon, tentar converter
                                    if hasattr(geom, 'geoms'):
                                        polygons = [g for g in geom.geoms if isinstance(g, (Polygon, MultiPolygon))]
                                        if polygons:
                                            all_polygons = []
                                            for p in polygons:
                                                if isinstance(p, Polygon):
                                                    all_polygons.append(p)
                                                elif isinstance(p, MultiPolygon):
                                                    all_polygons.extend(list(p.geoms))
                                            geom = MultiPolygon(all_polygons)
                                            self.logger.info(f"🔄 Convertido geometria complexa para MultiPolygon (classe {codigo_classe})")
                                        else:
                                            self.logger.warning(f"Tipo de geometria não suportado: {type(geom)}")
                                            continue
                                    else:
                                        self.logger.warning(f"Tipo de geometria não suportado: {type(geom)}")
                                        continue
                                
                                # Validar geometria final
                                if not geom.is_valid:
                                    try:
                                        from shapely.validation import make_valid
                                        geom = make_valid(geom)
                                        if isinstance(geom, Polygon):
                                            geom = MultiPolygon([geom])
                                            self.logger.debug(f"Geometria corrigida e convertida para MultiPolygon (classe {codigo_classe})")
                                    except Exception:
                                        geom = geom.buffer(0)
                                        if isinstance(geom, Polygon):
                                            geom = MultiPolygon([geom])
                                            self.logger.debug(f"Geometria corrigida com buffer e convertida para MultiPolygon (classe {codigo_classe})")
                                
                                # VERIFICAÇÃO FINAL: Garantir que é MultiPolygon
                                if not isinstance(geom, MultiPolygon):
                                    self.logger.error(f"❌ ERRO CRÍTICO: Geometria não é MultiPolygon após todas as conversões (classe {codigo_classe}): {type(geom)}")
                                    continue
                                
                                # LOG DETALHADO: Confirmar tipo final
                                self.logger.debug(f"Geometria final (classe {codigo_classe}): {type(geom)} ✓")
                                
                                geometry_wkt = geom.wkt
                            else:
                                self.logger.warning(f"Geometria inválida para classe {codigo_classe}")
                                continue
                            
                            data_to_insert.append((
                                code_muni,
                                nome_muni,
                                codigo_classe,
                                ano,
                                area_ha,
                                geometry_wkt
                            ))
                            
                        except Exception as e:
                            self.logger.warning(f"Erro ao processar linha: {e}")
                            continue
                    
                    if not data_to_insert:
                        self.logger.warning("Nenhum dado válido para inserir após validações")
                        return
                    
                    # Inserção em lote - MUITO MAIS RÁPIDA!
                    execute_values(
                        cur,
                        """
                        INSERT INTO mapbiomas_uso_solo 
                        (code_muni, nome_muni, codigo_classe, ano, area_ha, geometry)
                        VALUES %s
                        ON CONFLICT (code_muni, codigo_classe, ano) DO UPDATE SET
                            area_ha = EXCLUDED.area_ha,
                            geometry = EXCLUDED.geometry,
                            created_at = CURRENT_TIMESTAMP
                        """,
                        data_to_insert,
                        template="(%s, %s, %s, %s, %s, ST_GeomFromText(%s, 4674))",
                        page_size=1000
                    )
                    
                    conn.commit()
                    self.logger.info(f"✅ {len(data_to_insert)} registros inseridos/atualizados")
                    
        except Exception as e:
            self.logger.error(f"Erro na inserção: {str(e)}")
            import traceback
            self.logger.error(f"Traceback: {traceback.format_exc()}")
            raise
    
    def get_municipio_stats(self, code_muni: float, ano: int = None) -> pd.DataFrame:
        """
        Obtém estatísticas de um município com hierarquia completa
        """
        self.logger.info(f"Gerando estatísticas para município {code_muni}...")
        
        with self.get_connection() as conn:
            query = """
                SELECT 
                    uso.code_muni,
                    uso.nome_muni,
                    uso.ano,
                    uso.codigo_classe,
                    h.nome_classe,
                    h.nivel,
                    h.classe_raiz,
                    h.caminho_completo,
                    uso.area_ha,
                    ST_Area(ST_Transform(uso.geometry, 5880)) / 10000 as area_calculada_ha
                FROM mapbiomas_uso_solo uso
                JOIN mapbiomas_hierarquia h ON uso.codigo_classe = h.codigo_classe
                WHERE uso.code_muni = %s
            """
            
            params = [code_muni]
            
            if ano:
                query += " AND uso.ano = %s"
                params.append(ano)
            
            query += " ORDER BY uso.ano, h.classe_raiz, h.codigo_classe;"
            
            df = pd.read_sql(query, conn, params=params)
            
            self.logger.info(f"✅ Estatísticas geradas: {len(df)} registros")
            return df

    def cleanup_raster_file(self, raster_file: Path, keep_file: bool = False):
        """
        Limpa arquivo raster após uso para economizar espaço
        
        Args:
            raster_file: Caminho para o arquivo raster
            keep_file: Se True, mantém o arquivo (padrão: False)
        """
        if not keep_file and raster_file and raster_file.exists():
            try:
                file_size_mb = raster_file.stat().st_size / (1024*1024)
                raster_file.unlink()
                self.logger.info(f"🗑️ Raster limpo: {raster_file.name} ({file_size_mb:.1f} MB liberados)")
            except Exception as e:
                self.logger.warning(f"⚠️ Erro ao limpar raster {raster_file.name}: {e}")
    
    def get_total_years_range(self) -> List[int]:
        """Retorna lista completa de anos disponíveis no MapBiomas (1985-2024)"""
        return list(range(1985, 2025))  # 1985-2024

def main():
    """Função principal que executa baseado na configuração"""
    print("🚀 MapBiomas Processor - Versão Produção")
    print("📋 Credenciais carregadas do arquivo .env")
    print("🌍 Usando geobr para municípios")
    print(f"🔧 Modo configurado: {CONFIG['MODO']}")
    
    try:
        # Inicializar processador
        processor = MapBiomasProcessorProduction()
        
        # Criar tabela principal (se não existir)
        processor.create_main_table()
        
        if CONFIG["MODO"] == "MUNICIPIO":
            # Processar município específico
            municipio_config = CONFIG["MUNICIPIO"]
            
            print(f"\n🏛️ PROCESSANDO MUNICÍPIO ESPECÍFICO")
            print(f"Município: {municipio_config['nome']}")
            print(f"Estado: {municipio_config['estado']}")
            print(f"Anos: {municipio_config['anos']}")
            
            for ano in municipio_config["anos"]:
                print(f"\n--- Processando ano {ano} ---")
                processor.process_municipio_year(
                    nome_municipio=municipio_config["nome"],
                    year=ano,
                    estado=municipio_config["estado"]
                )
            
            # Obter estatísticas do último ano processado
            municipio_gdf = processor.get_municipio_by_name(
                municipio_config["nome"], 
                municipio_config["estado"]
            )
            code_muni = float(municipio_gdf.iloc[0]['code_muni'])
            ultimo_ano = max(municipio_config["anos"])
            
            stats = processor.get_municipio_stats(code_muni, ultimo_ano)
            
            if not stats.empty:
                print(f"\n📊 Estatísticas para {municipio_config['nome']} ({ultimo_ano}):")
                print(f"Total de classes: {len(stats)}")
                print(f"Área total: {stats['area_ha'].sum():.2f} ha")
                print("\nPrincipais classes:")
                top_classes = stats.nlargest(5, 'area_ha')[['nome_classe', 'area_ha']]
                for _, row in top_classes.iterrows():
                    print(f"  • {row['nome_classe']}: {row['area_ha']:.2f} ha")
            else:
                print("⚠️ Nenhum dado encontrado")
        
        elif CONFIG["MODO"] == "ESTADO_COMPLETO":
            # Processar estado completo
            estado_config = CONFIG["ESTADO_COMPLETO"]
            
            print(f"\n🗺️ PROCESSANDO ESTADO COMPLETO")
            print(f"Estado: {estado_config['estado']}")
            print(f"Anos: {estado_config['anos']}")
            if estado_config.get('limite_municipios'):
                print(f"Limite: {estado_config['limite_municipios']} municípios")
            else:
                print("Processando TODOS os municípios do estado")
            
            processor.process_estado_completo(
                estado=estado_config["estado"],
                anos=estado_config["anos"],
                limite_municipios=estado_config.get("limite_municipios")
            )
            
            print(f"\n✅ Estado {estado_config['estado']} processado com sucesso!")
        
        elif CONFIG["MODO"] == "SERIE_HISTORICA":
            # Processar série histórica completa
            serie_config = CONFIG["SERIE_HISTORICA"]
            
            print(f"\n📈 PROCESSANDO SÉRIE HISTÓRICA COMPLETA")
            print(f"Estado: {serie_config['estado']}")
            print(f"Período: {serie_config['anos_inicio']}-{serie_config['anos_fim']}")
            if serie_config.get('limite_municipios'):
                print(f"Limite: {serie_config['limite_municipios']} municípios")
            else:
                print("Processando TODOS os municípios do estado")
            
            # Atualizar método para usar configuração personalizada
            processor.process_serie_historica_personalizada(
                estado=serie_config["estado"],
                anos_inicio=serie_config["anos_inicio"],
                anos_fim=serie_config["anos_fim"],
                limite_municipios=serie_config.get("limite_municipios")
            )
            
            print(f"\n🎉 Série histórica {serie_config['estado']} processada com sucesso!")
        
        elif CONFIG["MODO"] == "SERIE_HISTORICA_MUNICIPIO":
            # Processar série histórica para município específico
            municipio_serie_config = CONFIG["SERIE_HISTORICA_MUNICIPIO"]
            
            print(f"\n📈 PROCESSANDO SÉRIE HISTÓRICA DO MUNICÍPIO")
            print(f"Município: {municipio_serie_config['nome']}")
            print(f"Estado: {municipio_serie_config['estado']}")
            print(f"Período: {municipio_serie_config['anos_inicio']}-{municipio_serie_config['anos_fim']}")
            
            processor.process_serie_historica_municipio(
                nome_municipio=municipio_serie_config["nome"],
                estado=municipio_serie_config["estado"],
                anos_inicio=municipio_serie_config["anos_inicio"],
                anos_fim=municipio_serie_config["anos_fim"]
            )
            
            print(f"\n🎉 Série histórica do município {municipio_serie_config['nome']} processada com sucesso!")
        
        else:
            raise ValueError(f"Modo '{CONFIG['MODO']}' não reconhecido. Use 'MUNICIPIO', 'ESTADO_COMPLETO', 'SERIE_HISTORICA' ou 'SERIE_HISTORICA_MUNICIPIO'")
        
    except ValueError as e:
        print(f"❌ Erro de configuração: {e}")
        print("\nVerifique:")
        print("1. Arquivo .env com credenciais do banco")
        print("2. Configuração CONFIG no início do arquivo")
        print("3. Nomes de municípios e estados corretos")
    except Exception as e:
        print(f"❌ Erro na execução: {e}")
        raise

# Exemplo de uso
if __name__ == "__main__":
    main()
