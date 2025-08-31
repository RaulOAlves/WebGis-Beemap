#!/usr/bin/env python3
"""
Teste final para verificar se todas as conversões de geometria estão funcionando
"""

import sys
import logging
from pathlib import Path
from shapely.geometry import Polygon, MultiPolygon
import geopandas as gpd

# Configurar logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_geometry_conversion():
    """Testa todas as funções de conversão de geometria"""
    
    # Função de conversão da vetorização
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
            logger.warning(f"Geometria de tipo não suportado: {type(geom)}")
            return None
    
    # Função de conversão após dissolve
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
            logger.warning(f"Geometria de tipo não suportado após dissolve: {type(geom)}")
            return None
    
    # Função de conversão na inserção
    def ensure_multipolygon_for_insert(geom):
        if isinstance(geom, Polygon):
            geom = MultiPolygon([geom])
            logger.debug(f"Convertido Polygon para MultiPolygon na inserção")
            return geom
        elif isinstance(geom, MultiPolygon):
            return geom
        else:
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
                    return MultiPolygon(all_polygons)
                else:
                    logger.warning(f"Tipo de geometria não suportado: {type(geom)}")
                    return None
            else:
                logger.warning(f"Tipo de geometria não suportado: {type(geom)}")
                return None
    
    # Criar geometrias de teste
    test_polygon = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    test_multipolygon = MultiPolygon([test_polygon])
    
    logger.info("=== TESTANDO CONVERSÕES ===")
    
    # Teste 1: Conversão na vetorização
    logger.info("1. Teste conversão na vetorização:")
    result1 = ensure_multipolygon(test_polygon)
    logger.info(f"   Polygon -> {type(result1)} ✓")
    
    result1b = ensure_multipolygon(test_multipolygon)
    logger.info(f"   MultiPolygon -> {type(result1b)} ✓")
    
    # Teste 2: Conversão após dissolve
    logger.info("2. Teste conversão após dissolve:")
    result2 = ensure_multipolygon_after_dissolve(test_polygon)
    logger.info(f"   Polygon -> {type(result2)} ✓")
    
    result2b = ensure_multipolygon_after_dissolve(test_multipolygon)
    logger.info(f"   MultiPolygon -> {type(result2b)} ✓")
    
    # Teste 3: Conversão na inserção
    logger.info("3. Teste conversão na inserção:")
    result3 = ensure_multipolygon_for_insert(test_polygon)
    logger.info(f"   Polygon -> {type(result3)} ✓")
    
    result3b = ensure_multipolygon_for_insert(test_multipolygon)
    logger.info(f"   MultiPolygon -> {type(result3b)} ✓")
    
    # Verificar se todas as conversões resultaram em MultiPolygon
    all_results = [result1, result1b, result2, result2b, result3, result3b]
    
    success = True
    for i, result in enumerate(all_results):
        if not isinstance(result, MultiPolygon):
            logger.error(f"ERRO: Resultado {i+1} não é MultiPolygon: {type(result)}")
            success = False
    
    if success:
        logger.info("✅ TODOS OS TESTES PASSARAM - Conversões funcionando corretamente!")
    else:
        logger.error("❌ ALGUNS TESTES FALHARAM")
    
    return success

def simulate_dissolve_test():
    """Simula operação dissolve que pode gerar Polygon"""
    
    logger.info("=== TESTANDO SIMULAÇÃO DISSOLVE ===")
    
    # Criar dados de teste
    from shapely.geometry import box
    
    # Criar alguns polígonos pequenos
    geoms = [
        MultiPolygon([box(0, 0, 1, 1)]),
        MultiPolygon([box(1, 0, 2, 1)]),
        MultiPolygon([box(0, 1, 1, 2)])
    ]
    
    # Criar GeoDataFrame
    gdf = gpd.GeoDataFrame({
        'codigo_classe': [1, 1, 2],
        'area_ha': [1.0, 1.0, 1.0]
    }, geometry=geoms, crs='EPSG:4674')
    
    logger.info(f"Antes do dissolve: {len(gdf)} geometrias")
    for i, geom in enumerate(gdf.geometry):
        logger.info(f"  Geometria {i}: {type(geom)}")
    
    # Fazer dissolve
    gdf_dissolved = gdf.dissolve(by='codigo_classe', aggfunc={'area_ha': 'sum'}).reset_index()
    
    logger.info(f"Após dissolve: {len(gdf_dissolved)} geometrias")
    for i, geom in enumerate(gdf_dissolved.geometry):
        logger.info(f"  Geometria {i}: {type(geom)}")
    
    # Aplicar conversão
    def ensure_multipolygon_after_dissolve(geom):
        if isinstance(geom, Polygon):
            return MultiPolygon([geom])
        elif isinstance(geom, MultiPolygon):
            return geom
        else:
            return None
    
    gdf_dissolved['geometry'] = gdf_dissolved['geometry'].apply(ensure_multipolygon_after_dissolve)
    
    logger.info(f"Após conversão: {len(gdf_dissolved)} geometrias")
    for i, geom in enumerate(gdf_dissolved.geometry):
        logger.info(f"  Geometria {i}: {type(geom)}")
    
    # Verificar se todas são MultiPolygon
    all_multipolygon = all(isinstance(geom, MultiPolygon) for geom in gdf_dissolved.geometry)
    
    if all_multipolygon:
        logger.info("✅ DISSOLVE TEST PASSOU - Todas as geometrias são MultiPolygon!")
    else:
        logger.error("❌ DISSOLVE TEST FALHOU")
    
    return all_multipolygon

if __name__ == "__main__":
    logger.info("Iniciando testes de conversão de geometria...")
    
    success1 = test_geometry_conversion()
    success2 = simulate_dissolve_test()
    
    if success1 and success2:
        logger.info("🎉 TODOS OS TESTES PASSARAM!")
        sys.exit(0)
    else:
        logger.error("❌ ALGUNS TESTES FALHARAM")
        sys.exit(1)
