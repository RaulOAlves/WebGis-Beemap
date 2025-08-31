#!/usr/bin/env python3
"""
Script para testar a correção de geometrias MultiPolygon
"""

from shapely.geometry import Polygon, MultiPolygon, shape
import geopandas as gpd

def test_geometry_conversion():
    """Testa a função de conversão de geometrias"""
    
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
            # Se não conseguir converter, retornar None
            print(f"Geometria de tipo não suportado: {type(geom)}")
            return None
    
    print("=== TESTANDO CONVERSÃO DE GEOMETRIAS ===\n")
    
    # Teste 1: Polygon simples
    print("1. Testando Polygon simples:")
    simple_polygon = Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])
    converted = ensure_multipolygon(simple_polygon)
    print(f"   Tipo original: {type(simple_polygon)}")
    print(f"   Tipo convertido: {type(converted)}")
    print(f"   É MultiPolygon? {isinstance(converted, MultiPolygon)}")
    print(f"   Número de polígonos: {len(converted.geoms) if converted else 0}")
    print()
    
    # Teste 2: MultiPolygon já existente
    print("2. Testando MultiPolygon existente:")
    poly1 = Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])
    poly2 = Polygon([(2, 2), (3, 2), (3, 3), (2, 3), (2, 2)])
    multipolygon = MultiPolygon([poly1, poly2])
    converted = ensure_multipolygon(multipolygon)
    print(f"   Tipo original: {type(multipolygon)}")
    print(f"   Tipo convertido: {type(converted)}")
    print(f"   É MultiPolygon? {isinstance(converted, MultiPolygon)}")
    print(f"   Número de polígonos: {len(converted.geoms) if converted else 0}")
    print()
    
    # Teste 3: Criar GeoDataFrame e aplicar conversão
    print("3. Testando em GeoDataFrame:")
    
    # Criar dados de teste
    test_polygons = [
        Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]),  # Polygon
        MultiPolygon([Polygon([(2, 2), (3, 2), (3, 3), (2, 3), (2, 2)])]),  # MultiPolygon
        Polygon([(4, 4), (5, 4), (5, 5), (4, 5), (4, 4)])   # Outro Polygon
    ]
    
    test_classes = [1, 2, 3]
    
    gdf = gpd.GeoDataFrame({
        'codigo_classe': test_classes
    }, geometry=test_polygons, crs='EPSG:4674')
    
    print(f"   GeoDataFrame original:")
    for i, geom in enumerate(gdf.geometry):
        print(f"     Linha {i}: {type(geom)} - É MultiPolygon? {isinstance(geom, MultiPolygon)}")
    
    # Aplicar conversão
    gdf['geometry'] = gdf['geometry'].apply(ensure_multipolygon)
    gdf = gdf.dropna(subset=['geometry']).reset_index(drop=True)
    
    print(f"   GeoDataFrame após conversão:")
    for i, geom in enumerate(gdf.geometry):
        print(f"     Linha {i}: {type(geom)} - É MultiPolygon? {isinstance(geom, MultiPolygon)}")
    
    print()
    print("✅ Teste concluído!")
    
    # Verificar se todas as geometrias são MultiPolygon
    all_multipolygon = all(isinstance(geom, MultiPolygon) for geom in gdf.geometry)
    print(f"✅ Todas as geometrias são MultiPolygon: {all_multipolygon}")
    
    return all_multipolygon

if __name__ == "__main__":
    test_geometry_conversion()
