import os
import re
import pdfplumber
import unicodedata
from fpdf import FPDF
from datetime import datetime

# --- CONFIGURAÇÕES DE CAMINHOS ---
CAMINHO_PDF_LISTA = r"nomes.pdf"
PASTA_PROVAS = r"PastaArquivos"
ARQUIVO_SAIDA = "Relatorio_Auditoria_Provas_Filtrado.pdf"

def normalizar(texto):
    """Limpa o texto removendo acentos, pontuações, extensões e turnos."""
    if not texto: return ""
    
    # 1. Remove extensão
    texto = str(texto).replace('.pdf', '').replace('.docx', '')
    
    # 2. Remove acentos PRIMEIRO (para não perder o 'ã', 'é' nas próximas etapas)
    texto = ''.join(c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn')
    
    # 3. Remove os termos irrelevantes (ignorando maiúsculas/minúsculas)
    padrao_exclusao = r'\b(noite)\b'
    texto = re.sub(padrao_exclusao, '', texto, flags=re.IGNORECASE)
    
    # 4. Transforma qualquer pontuação ou caractere especial em espaço
    texto = re.sub(r'[^a-zA-Z0-9\s]', ' ', texto)
    
    # 5. Converte para minúsculo e junta limpando os espaços extras
    return " ".join(texto.lower().split())

def tem_match(nome_pdf_limpo, lista_arquivos_pasta):
    """Verificação blindada que respeita siglas de 2 letras (IA, RH, TI)."""
    if not nome_pdf_limpo: return True 
    
    # Em vez de tamanho, ignoramos apenas preposições, artigos e numerais romanos irrelevantes
    stop_words = {'a', 'e', 'o', 'as', 'os', 'de', 'do', 'da', 'dos', 'das', 'em', 'no', 'na', 'nos', 'nas', 'por', 'para', 'com', 'i', 'ii', 'iii', 'iv'}
    
    # Cria a lista de palavras-chave da disciplina
    palavras_pdf = [p for p in nome_pdf_limpo.split() if p not in stop_words]
    if not palavras_pdf: return False

    for arq_pasta in lista_arquivos_pasta:
        if not arq_pasta:
            continue
            
        # Match Exato ou Contido de forma direta
        if nome_pdf_limpo == arq_pasta or nome_pdf_limpo in arq_pasta:
            return True
            
        # MATCH RIGOROSO E SEGURO
        # Transforma o nome do arquivo da pasta em uma lista separada de palavras
        palavras_do_arquivo = set(arq_pasta.split())
        
        # Verifica se todas as palavras-chave do PDF existem como palavras INTEIRAS no arquivo
        if all(p in palavras_do_arquivo for p in palavras_pdf):
            return True
            
    return False

# --- 1. EXTRAÇÃO E FILTRAGEM DO PDF ---
disciplinas_pdf = {} 
print("⏳ Iniciando extração e limpeza do PDF...")

with pdfplumber.open(CAMINHO_PDF_LISTA) as pdf:
    for pagina in pdf.pages:
        texto = pagina.extract_text()
        if texto:
            for linha in texto.split('\n'):
                linha_limpa = linha.strip()
                
                # Pula linhas sabidamente descartáveis
                if not linha_limpa or "SEM CONTEUDO" in linha_limpa.upper():
                    continue
                if "pagina" in linha_limpa.lower() or ".rdl" in linha_limpa.lower() or re.search(r'\d{2}/\d{2}/\d{4}', linha_limpa):
                    continue
                
                nome_limpo = normalizar(linha_limpa)
                if not nome_limpo:
                    continue
                
                # Tratamento do nome para exibir bonitinho no PDF final
                nome_exibicao = linha_limpa.split('] ')[-1] if ']' in linha_limpa else linha_limpa
                # Tira a pontuação do final (O ponto final que estava em "Fisiologia Humana.")
                nome_exibicao = re.sub(r'^[^\w]+|[^\w]+$', '', nome_exibicao).strip()
                
                # Se for PROJETO, adiciona no dicionário e ignora o resto dos filtros
                if "projeto" in nome_limpo:
                    disciplinas_pdf[nome_limpo] = nome_exibicao
                    continue
                
                # Ignora TCC e afins
                termos_ignorar = ['libras']
                if any(termo in nome_limpo for termo in termos_ignorar):
                    continue
                
                if len(nome_limpo) > 3:
                    disciplinas_pdf[nome_limpo] = nome_exibicao

# --- 2. LEITURA DA PASTA DE ARQUIVOS ---
arquivos_na_pasta = []
print(f"⏳ Lendo e higienizando os nomes na pasta: {PASTA_PROVAS}")
if os.path.exists(PASTA_PROVAS):
    for arquivo in os.listdir(PASTA_PROVAS):
        if arquivo.lower().endswith(".pdf"):
            arq_limpo = normalizar(arquivo)
            # Só adiciona o arquivo na lista se sobrar algum nome após a limpeza!
            if arq_limpo: 
                arquivos_na_pasta.append(arq_limpo)

# --- 3. COMPARAÇÃO (O PENTE FINO) ---
faltantes = []
for nome_limpo, nome_original in disciplinas_pdf.items():
    if not tem_match(nome_limpo, arquivos_na_pasta):
        faltantes.append(nome_original)

faltantes = sorted(list(set(faltantes)))

# --- 4. GERAÇÃO DO RELATÓRIO PDF ---
print("⏳ Montando o relatório final...")
pdf_rep = FPDF()
pdf_rep.add_page()
pdf_rep.set_font("Arial", 'B', 16)
pdf_rep.cell(190, 10, "Relatorio de Provas - Auditoria 2026", ln=True, align='C')
pdf_rep.set_font("Arial", '', 10)
pdf_rep.cell(190, 7, f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align='C')
pdf_rep.ln(5)

# Tabela de Resumo
pdf_rep.set_fill_color(240, 240, 240)
pdf_rep.set_font("Arial", 'B', 12)
pdf_rep.cell(140, 10, "Indicador de Analise", border=1, fill=True)
pdf_rep.cell(50, 10, "Quantidade", border=1, fill=True, ln=True, align='C')

pdf_rep.set_font("Arial", '', 12)
pdf_rep.cell(140, 10, "Disciplinas totais mapeadas", border=1)
pdf_rep.cell(50, 10, str(len(disciplinas_pdf)), border=1, ln=True, align='C')

pdf_rep.cell(140, 10, "Provas válidas na pasta", border=1)
pdf_rep.cell(50, 10, str(len(arquivos_na_pasta)), border=1, ln=True, align='C')

if faltantes:
    pdf_rep.set_text_color(200, 0, 0)
    pdf_rep.set_font("Arial", 'B', 12)
    status_faltas = str(len(faltantes))
else:
    pdf_rep.set_text_color(0, 120, 0)
    pdf_rep.set_font("Arial", 'B', 12)
    status_faltas = "0"

pdf_rep.cell(140, 10, "Disciplinas Faltantes", border=1)
pdf_rep.cell(50, 10, status_faltas, border=1, ln=True, align='C')

# Lista Detalhada
pdf_rep.set_text_color(0, 0, 0)
pdf_rep.ln(10)
pdf_rep.set_font("Arial", 'B', 14)
pdf_rep.cell(190, 10, "O que ainda falta baixar:", ln=True)
pdf_rep.set_font("Arial", '', 10)

if not faltantes:
    pdf_rep.set_text_color(0, 120, 0)
    pdf_rep.cell(190, 10, "Parabens! 100% dos arquivos foram encontrados.", ln=True)
else:
    for i, nome in enumerate(faltantes, 1):
        nome_encode = nome.encode('latin-1', 'replace').decode('latin-1')
        pdf_rep.multi_cell(190, 7, f"{i}. {nome_encode}", border='B')

pdf_rep.output(ARQUIVO_SAIDA)
print(f"\n✅ Relatorio gerado com sucesso: {ARQUIVO_SAIDA}")