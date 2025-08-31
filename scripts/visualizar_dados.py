#!/usr/bin/env python3
"""
Visualizador de Dados MapBiomas
==============================

Script para visualizar e analisar dados do banco MapBiomas
com gráficos, estatísticas e séries históricas.
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import psycopg2
from pathlib import Path
import os
from dotenv import load_dotenv
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configurar estilo dos gráficos
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class MapBiomasVisualizer:
    """Classe para visualizar dados do MapBiomas"""
    
    def __init__(self):
        """Inicializa o visualizador"""
        load_dotenv()
        
        # Configurar conexão com banco
        self.db_params = {
            'host': os.getenv('DB_HOST'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME'),
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASSWORD')
        }
        
        # Criar pasta para gráficos
        self.output_dir = Path(__file__).parent / 'visualizacoes'
        self.output_dir.mkdir(exist_ok=True)
        
        print(f"📊 MapBiomas Visualizer inicializado")
        print(f"📁 Gráficos salvos em: {self.output_dir}")
    
    def get_connection(self):
        """Cria conexão com o banco"""
        return psycopg2.connect(**self.db_params)
    
    def get_data_summary(self):
        """Obtém resumo dos dados disponíveis"""
        print("\n📋 RESUMO DOS DADOS NO BANCO")
        print("=" * 50)
        
        with self.get_connection() as conn:
            # Estatísticas gerais
            query = """
                SELECT 
                    COUNT(*) as total_registros,
                    COUNT(DISTINCT cod_mun) as municipios,
                    COUNT(DISTINCT ano) as anos,
                    MIN(ano) as ano_inicial,
                    MAX(ano) as ano_final,
                    ROUND(SUM(area_ha)::numeric, 2) as area_total_ha,
                    ROUND(SUM(area_ha)/10000::numeric, 2) as area_total_km2
                FROM mapbiomas_uso_solo;
            """
            
            df_summary = pd.read_sql(query, conn)
            
            for _, row in df_summary.iterrows():
                print(f"📊 Total de registros: {row['total_registros']:,}")
                print(f"🏛️ Municípios processados: {row['municipios']:,}")
                print(f"📅 Anos disponíveis: {row['anos']} ({row['ano_inicial']}-{row['ano_final']})")
                print(f"🌍 Área total: {row['area_total_ha']:,} ha ({row['area_total_km2']:,} km²)")
            
            # Anos disponíveis
            query_anos = """
                SELECT ano, COUNT(DISTINCT cod_mun) as municipios
                FROM mapbiomas_uso_solo 
                GROUP BY ano 
                ORDER BY ano;
            """
            
            df_anos = pd.read_sql(query_anos, conn)
            print(f"\n📅 ANOS PROCESSADOS:")
            for _, row in df_anos.iterrows():
                print(f"  {row['ano']}: {row['municipios']} municípios")
            
            # Classes mais comuns
            query_classes = """
                SELECT 
                    h.nome_classe,
                    COUNT(*) as ocorrencias,
                    ROUND(SUM(u.area_ha)::numeric, 2) as area_total_ha
                FROM mapbiomas_uso_solo u
                JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                GROUP BY h.nome_classe
                ORDER BY area_total_ha DESC
                LIMIT 10;
            """
            
            df_classes = pd.read_sql(query_classes, conn)
            print(f"\n🏆 TOP 10 CLASSES POR ÁREA:")
            for _, row in df_classes.iterrows():
                print(f"  {row['nome_classe']}: {row['area_total_ha']:,} ha")
    
    def plot_area_by_year(self, municipio_nome=None, save=True):
        """Gráfico de área por ano (série histórica)"""
        print(f"\n📈 Gerando gráfico: Área por Ano")
        
        with self.get_connection() as conn:
            if municipio_nome:
                query = """
                    SELECT 
                        u.ano,
                        h.nome_classe,
                        SUM(u.area_ha) as area_ha
                    FROM mapbiomas_uso_solo u
                    JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                    WHERE u.nome_muni ILIKE %s
                    GROUP BY u.ano, h.nome_classe
                    ORDER BY u.ano, area_ha DESC;
                """
                df = pd.read_sql(query, conn, params=[f"%{municipio_nome}%"])
                title = f"Evolução do Uso do Solo - {municipio_nome}"
            else:
                query = """
                    SELECT 
                        u.ano,
                        h.nome_classe,
                        SUM(u.area_ha) as area_ha
                    FROM mapbiomas_uso_solo u
                    JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                    GROUP BY u.ano, h.nome_classe
                    ORDER BY u.ano, area_ha DESC;
                """
                df = pd.read_sql(query, conn)
                title = "Evolução do Uso do Solo - Todos os Municípios"
        
        if df.empty:
            print(f"❌ Nenhum dado encontrado")
            return
        
        # Criar gráfico interativo
        fig = px.line(df, x='ano', y='area_ha', color='nome_classe',
                     title=title,
                     labels={'area_ha': 'Área (hectares)', 'ano': 'Ano'})
        
        fig.update_layout(
            width=1200, height=600,
            xaxis_title="Ano",
            yaxis_title="Área (hectares)",
            legend_title="Classe de Uso do Solo"
        )
        
        if save:
            filename = f"area_por_ano_{municipio_nome or 'todos'}.html"
            filepath = self.output_dir / filename
            fig.write_html(filepath)
            print(f"💾 Gráfico salvo: {filepath}")
        
        fig.show()
        return fig
    
    def plot_top_classes_pie(self, ano=None, municipio_nome=None, save=True):
        """Gráfico de pizza das principais classes"""
        print(f"\n🥧 Gerando gráfico: Pizza das Classes")
        
        with self.get_connection() as conn:
            where_clauses = []
            params = []
            
            if ano:
                where_clauses.append("u.ano = %s")
                params.append(ano)
            
            if municipio_nome:
                where_clauses.append("u.nome_muni ILIKE %s")
                params.append(f"%{municipio_nome}%")
            
            where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            query = f"""
                SELECT 
                    h.nome_classe,
                    SUM(u.area_ha) as area_ha,
                    COUNT(*) as ocorrencias
                FROM mapbiomas_uso_solo u
                JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                {where_sql}
                GROUP BY h.nome_classe
                ORDER BY area_ha DESC;
            """
            
            df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            print(f"❌ Nenhum dado encontrado")
            return
        
        # Agrupar classes menores
        total_area = df['area_ha'].sum()
        df['percentual'] = (df['area_ha'] / total_area) * 100
        
        # Manter top 8 e agrupar resto como "Outros"
        df_top = df.head(8).copy()
        outros_area = df.tail(len(df) - 8)['area_ha'].sum()
        
        if outros_area > 0:
            outros_row = pd.DataFrame({
                'nome_classe': ['Outros'],
                'area_ha': [outros_area],
                'percentual': [(outros_area / total_area) * 100]
            })
            df_plot = pd.concat([df_top, outros_row], ignore_index=True)
        else:
            df_plot = df_top
        
        # Criar gráfico
        title_parts = []
        if municipio_nome:
            title_parts.append(municipio_nome)
        if ano:
            title_parts.append(str(ano))
        
        title = f"Distribuição do Uso do Solo - {' - '.join(title_parts) if title_parts else 'Geral'}"
        
        fig = px.pie(df_plot, values='area_ha', names='nome_classe',
                    title=title,
                    hover_data=['percentual'])
        
        fig.update_traces(textposition='inside', textinfo='percent+label')
        fig.update_layout(width=800, height=600)
        
        if save:
            filename = f"pizza_classes_{municipio_nome or 'todos'}_{ano or 'todos'}.html"
            filepath = self.output_dir / filename
            fig.write_html(filepath)
            print(f"💾 Gráfico salvo: {filepath}")
        
        fig.show()
        return fig
    
    def plot_municipios_ranking(self, classe_nome=None, ano=None, top_n=15, save=True):
        """Ranking de municípios por área de uma classe"""
        print(f"\n🏆 Gerando gráfico: Ranking de Municípios")
        
        with self.get_connection() as conn:
            where_clauses = []
            params = []
            
            if classe_nome:
                where_clauses.append("h.nome_classe ILIKE %s")
                params.append(f"%{classe_nome}%")
            
            if ano:
                where_clauses.append("u.ano = %s")
                params.append(ano)
            
            where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            query = f"""
                SELECT 
                    u.nome_muni,
                    h.nome_classe,
                    SUM(u.area_ha) as area_ha
                FROM mapbiomas_uso_solo u
                JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                {where_sql}
                GROUP BY u.nome_muni, h.nome_classe
                ORDER BY area_ha DESC
                LIMIT %s;
            """
            
            params.append(top_n)
            df = pd.read_sql(query, conn, params=params)
        
        if df.empty:
            print(f"❌ Nenhum dado encontrado")
            return
        
        # Criar gráfico de barras
        title_parts = []
        if classe_nome:
            title_parts.append(f"Classe: {classe_nome}")
        if ano:
            title_parts.append(f"Ano: {ano}")
        
        title = f"Top {top_n} Municípios por Área - {' - '.join(title_parts) if title_parts else 'Geral'}"
        
        fig = px.bar(df, x='area_ha', y='nome_muni',
                    title=title,
                    labels={'area_ha': 'Área (hectares)', 'nome_muni': 'Município'},
                    orientation='h')
        
        fig.update_layout(
            width=1000, height=600,
            yaxis={'categoryorder': 'total ascending'}
        )
        
        if save:
            filename = f"ranking_municipios_{classe_nome or 'todas'}_{ano or 'todos'}.html"
            filepath = self.output_dir / filename
            fig.write_html(filepath)
            print(f"💾 Gráfico salvo: {filepath}")
        
        fig.show()
        return fig
    
    def generate_dashboard(self, municipio_nome=None):
        """Gera dashboard completo"""
        print(f"\n🎛️ GERANDO DASHBOARD COMPLETO")
        print("=" * 50)
        
        # 1. Resumo dos dados
        self.get_data_summary()
        
        # 2. Série histórica
        self.plot_area_by_year(municipio_nome=municipio_nome)
        
        # 3. Pizza das classes (ano mais recente)
        with self.get_connection() as conn:
            query = "SELECT MAX(ano) FROM mapbiomas_uso_solo"
            ano_recente = pd.read_sql(query, conn).iloc[0, 0]
        
        self.plot_top_classes_pie(ano=ano_recente, municipio_nome=municipio_nome)
        
        # 4. Ranking de municípios (se não for município específico)
        if not municipio_nome:
            self.plot_municipios_ranking(classe_nome="Pastagem", ano=ano_recente)
            self.plot_municipios_ranking(classe_nome="Formação Florestal", ano=ano_recente)
        
        print(f"\n✅ Dashboard completo gerado!")
        print(f"📁 Arquivos salvos em: {self.output_dir}")
    
    def export_data_csv(self, municipio_nome=None):
        """Exporta dados para CSV"""
        print(f"\n💾 Exportando dados para CSV...")
        
        with self.get_connection() as conn:
            if municipio_nome:
                query = """
                    SELECT 
                        u.cod_mun,
                        u.nome_muni,
                        u.ano,
                        h.codigo_classe,
                        h.nome_classe,
                        h.nivel,
                        u.area_ha
                    FROM mapbiomas_uso_solo u
                    JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                    WHERE u.nome_muni ILIKE %s
                    ORDER BY u.ano, h.codigo_classe;
                """
                df = pd.read_sql(query, conn, params=[f"%{municipio_nome}%"])
                filename = f"dados_mapbiomas_{municipio_nome}.csv"
            else:
                query = """
                    SELECT 
                        u.cod_mun,
                        u.nome_muni,
                        u.ano,
                        h.codigo_classe,
                        h.nome_classe,
                        h.nivel,
                        u.area_ha
                    FROM mapbiomas_uso_solo u
                    JOIN mapbiomas_hierarquia h ON u.codigo_classe = h.codigo_classe
                    ORDER BY u.cod_mun, u.ano, h.codigo_classe;
                """
                df = pd.read_sql(query, conn)
                filename = f"dados_mapbiomas_completo.csv"
        
        filepath = self.output_dir / filename
        df.to_csv(filepath, index=False, encoding='utf-8')
        
        print(f"✅ Dados exportados: {filepath}")
        print(f"📊 {len(df)} registros exportados")

def main():
    """Função principal"""
    print("📊 MapBiomas Visualizer")
    print("=" * 30)
    
    viz = MapBiomasVisualizer()
    
    # Gerar dashboard para São João da Boa Vista
    print(f"\n🎯 Gerando visualizações para São João da Boa Vista...")
    viz.generate_dashboard(municipio_nome="São João da Boa Vista")
    
    # Exportar dados
    viz.export_data_csv(municipio_nome="São João da Boa Vista")
    
    print(f"\n✅ Visualizações concluídas!")
    print(f"🌐 Abra os arquivos .html no navegador para ver os gráficos interativos")

if __name__ == "__main__":
    main()
