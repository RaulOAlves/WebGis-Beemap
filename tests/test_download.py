#!/usr/bin/env python3
"""
Script para testar download MapBiomas
"""

import os
import sys
sys.path.append('/Volumes/Externo_Mac/00_Projetos/Projetos_Gis/WebGis-Beemap/production')

from mapbiomas_processor import MapBiomasProcessorProduction
from dotenv import load_dotenv

load_dotenv()

def test_download():
    print("🧪 Testando download MapBiomas...")
    
    try:
        # Inicializar processador
        processor = MapBiomasProcessorProduction()
        
        print(f"\n📂 Configuração de diretórios:")
        print(f"  • Temp: {processor.temp_dir}")
        print(f"  • Rasters: {processor.rasters_dir}")
        print(f"  • Clips: {processor.clips_dir}")
        
        print(f"\n📁 Arquivos existentes:")
        
        # Listar arquivos existentes
        if processor.rasters_dir.exists():
            raster_files = list(processor.rasters_dir.glob("*.tif"))
            print(f"  • Rasters ({len(raster_files)}):")
            for f in raster_files:
                size_mb = f.stat().st_size / (1024*1024)
                print(f"    - {f.name} ({size_mb:.1f} MB)")
        
        if processor.clips_dir.exists():
            clip_files = list(processor.clips_dir.glob("*.tif"))
            print(f"  • Clips ({len(clip_files)}):")
            for f in clip_files:
                size_mb = f.stat().st_size / (1024*1024)
                print(f"    - {f.name} ({size_mb:.1f} MB)")
        
        # Testar download para 2022
        print(f"\n⬇️ Testando download para 2022...")
        raster_2022 = processor.download_mapbiomas_year(2022)
        
        if raster_2022:
            size_gb = raster_2022.stat().st_size / (1024*1024*1024)
            print(f"✅ Download 2022 OK: {raster_2022} ({size_gb:.2f} GB)")
        else:
            print(f"❌ Falha no download 2022")
            
        # Testar download para 2023  
        print(f"\n⬇️ Testando download para 2023...")
        raster_2023 = processor.download_mapbiomas_year(2023)
        
        if raster_2023:
            size_gb = raster_2023.stat().st_size / (1024*1024*1024)
            print(f"✅ Download 2023 OK: {raster_2023} ({size_gb:.2f} GB)")
        else:
            print(f"❌ Falha no download 2023")
            
    except Exception as e:
        print(f"❌ Erro no teste: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_download()
