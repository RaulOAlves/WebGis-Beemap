"""
Arquivo de Configuração do MapBiomas Processor
==============================================

Para facilitar a configuração do processamento, altere apenas este arquivo.
Não é necessário mexer no código principal.

INSTRUÇÕES:
1. Escolha o modo de processamento
2. Configure os parâmetros desejados
3. Execute: python mapbiomas_processor.py
"""

# ========================================
# MODO DE PROCESSAMENTO
# ========================================
# Opções: "MUNICIPIO", "ESTADO_COMPLETO", "SERIE_HISTORICA" ou "SERIE_HISTORICA_MUNICIPIO"
MODO = "SERIE_HISTORICA_MUNICIPIO"

# ========================================
# CONFIGURAÇÃO PARA MUNICÍPIO ESPECÍFICO
# ========================================
MUNICIPIO_CONFIG = {
    "nome": "São João da Boa Vista",  # Nome exato do município
    "estado": "SP",                   # Sigla do estado (2 letras)
    "anos": [2022, 2023]             # Lista de anos para processar
}

# ========================================
# CONFIGURAÇÃO PARA ESTADO COMPLETO
# ========================================
ESTADO_CONFIG = {
    "estado": "SP",                   # Sigla do estado (2 letras)
    "anos": [2023],                   # Lista de anos para processar
    "limite_municipios": 5            # None = todos, número = limite para teste
}

# ========================================
# CONFIGURAÇÃO PARA SÉRIE HISTÓRICA COMPLETA
# ========================================
SERIE_HISTORICA_CONFIG = {
    "estado": "SP",                   # Sigla do estado (2 letras)
    "anos_inicio": 1985,              # Ano inicial da série
    "anos_fim": 2024,                 # Ano final da série
    "limite_municipios": None         # None = todos, número = limite para teste
}

# ========================================
# CONFIGURAÇÃO PARA SÉRIE HISTÓRICA DE MUNICÍPIO
# ========================================
SERIE_HISTORICA_MUNICIPIO_CONFIG = {
    "nome": "São João da Boa Vista",  # Nome exato do município
    "estado": "SP",                   # Sigla do estado (2 letras)
    "anos_inicio": 1985,              # Ano inicial da série
    "anos_fim": 2024                  # Ano final da série
}

# ========================================
# EXEMPLOS DE CONFIGURAÇÃO RÁPIDA
# ========================================

# Para processar São João da Boa Vista (SP):
# MODO = "MUNICIPIO"
# MUNICIPIO_CONFIG["nome"] = "São João da Boa Vista"
# MUNICIPIO_CONFIG["estado"] = "SP"
# MUNICIPIO_CONFIG["anos"] = [2022, 2023]

# Para processar Campinas (SP):
# MODO = "MUNICIPIO"
# MUNICIPIO_CONFIG["nome"] = "Campinas"
# MUNICIPIO_CONFIG["estado"] = "SP"
# MUNICIPIO_CONFIG["anos"] = [2023]

# Para processar São Paulo (SP):
# MODO = "MUNICIPIO"
# MUNICIPIO_CONFIG["nome"] = "São Paulo"
# MUNICIPIO_CONFIG["estado"] = "SP"
# MUNICIPIO_CONFIG["anos"] = [2023]

# Para testar com 3 municípios de SP:
# MODO = "ESTADO_COMPLETO"
# ESTADO_CONFIG["estado"] = "SP"
# ESTADO_CONFIG["anos"] = [2023]
# ESTADO_CONFIG["limite_municipios"] = 3

# Para processar todo o estado de SP:
# MODO = "ESTADO_COMPLETO"
# ESTADO_CONFIG["estado"] = "SP"
# ESTADO_CONFIG["anos"] = [2023]
# ESTADO_CONFIG["limite_municipios"] = None

# Para processar todo o Rio de Janeiro:
# MODO = "ESTADO_COMPLETO"
# ESTADO_CONFIG["estado"] = "RJ"
# ESTADO_CONFIG["anos"] = [2022, 2023]
# ESTADO_CONFIG["limite_municipios"] = None

# Para processar série histórica completa de SP (1985-2024):
# MODO = "SERIE_HISTORICA"
# SERIE_HISTORICA_CONFIG["estado"] = "SP"
# SERIE_HISTORICA_CONFIG["anos_inicio"] = 1985
# SERIE_HISTORICA_CONFIG["anos_fim"] = 2024
# SERIE_HISTORICA_CONFIG["limite_municipios"] = None

# Para processar série histórica de São João da Boa Vista (1985-2024):
# MODO = "SERIE_HISTORICA_MUNICIPIO"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["nome"] = "São João da Boa Vista"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["estado"] = "SP"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["anos_inicio"] = 1985
# SERIE_HISTORICA_MUNICIPIO_CONFIG["anos_fim"] = 2024

# Para processar série histórica de Campinas (2000-2024):
# MODO = "SERIE_HISTORICA_MUNICIPIO"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["nome"] = "Campinas"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["estado"] = "SP"
# SERIE_HISTORICA_MUNICIPIO_CONFIG["anos_inicio"] = 2000
# SERIE_HISTORICA_MUNICIPIO_CONFIG["anos_fim"] = 2024

# ========================================
# LISTA DE ESTADOS DISPONÍVEIS
# ========================================
"""
AC - Acre          AL - Alagoas       AP - Amapá
AM - Amazonas      BA - Bahia         CE - Ceará
DF - Distrito Federal   ES - Espírito Santo   GO - Goiás
MA - Maranhão      MT - Mato Grosso   MS - Mato Grosso do Sul
MG - Minas Gerais  PA - Pará          PB - Paraíba
PR - Paraná        PE - Pernambuco    PI - Piauí
RJ - Rio de Janeiro    RN - Rio Grande do Norte   RS - Rio Grande do Sul
RO - Rondônia      RR - Roraima       SC - Santa Catarina
SP - São Paulo     SE - Sergipe       TO - Tocantins
"""

# ========================================
# DICAS DE PERFORMANCE E ARMAZENAMENTO
# ========================================
"""
- Para testes: use 1 ano e limite de municípios
- Para produção: processe estado completo
- Estados grandes (SP, MG): processem por partes
- Anos mais recentes têm dados mais precisos
- Verifique logs em production/logs/ para acompanhar progresso

SÉRIE HISTÓRICA (1985-2024):
- São 40 anos de dados (1985-2024)
- Cada raster tem ~800MB (total ~32GB de downloads)
- Rasters são automaticamente removidos após processamento
- Processo pode levar várias horas dependendo do estado
- Recomendado para estados pequenos ou com limite de municípios

ARMAZENAMENTO:
- Rasters são baixados em production/temp/rasters/
- Após processar cada ano, o raster é automaticamente removido
- Apenas dados processados ficam no banco (muito menor)
- Clips temporários em production/temp/clips/ também são limpos
"""
