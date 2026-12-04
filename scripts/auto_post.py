import os
import json
import re
import time
from datetime import datetime, timezone
import feedparser
import requests

FEEDS = ["https://www.infomoney.com.br/feed/", "https://g1.globo.com/rss/g1/economia/", "https://br.cointelegraph.com/rss"]

HISTORICO_PATH = "scripts/historico.json"
BLOG_DIR = "src/content/blog"

def carregar_historico():
    if os.path.exists(HISTORICO_PATH):
        try:
            with open(HISTORICO_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def salvar_historico(historico):
    os.makedirs(os.path.dirname(HISTORICO_PATH), exist_ok=True)
    with open(HISTORICO_PATH, "w", encoding="utf-8") as f:
        json.dump(historico, f, ensure_ascii=False, indent=2)

def buscar_noticia_nova(historico):
    for url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:10]:
                link = entry.get("link", "").strip()
                titulo = entry.get("title", "").strip()
                resumo = entry.get("summary", entry.get("description", "")).strip()
                resumo_limpo = re.sub(r"<[^>]+>", "", resumo)
                if link and titulo and link not in historico:
                    return {"titulo": titulo, "resumo": resumo_limpo[:1500], "link": link}
        except Exception as e:
            print(f"Erro ao ler feed {url}: {e}")
    return None

def listar_modelos_disponiveis(api_key):
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    modelos = []
    for m in resp.json().get("models", []):
        nome = m.get("name", "").replace("models/", "")
        metodos = m.get("supportedGenerationMethods", [])
        if "generateContent" in metodos and ("gemini" in nome or "gemma" in nome):
            modelos.append(nome)
    modelos.sort(key=lambda x: (0 if "flash" in x else 1, x))
    return modelos

def gerar_artigo_gemini(noticia, api_key):
    modelos = listar_modelos_disponiveis(api_key)
    print("Modelos disponiveis na chave:", modelos[:5])
    prompt = (
        "Voce e um jornalista financeiro especializado em economia, investimentos e criptomoedas no Brasil. "
        "Reescreva a noticia abaixo como um artigo original, informativo e otimizado para SEO em portugues do Brasil.\n"
        "Regras obrigatorias:\n"
        "1. Retorne APeNAS um JSON valido (sem blocos ``json( com as chaves: 'titulo', 'descricao' (maximo 155 caracteres) e 'conteudo' (texto em Markdown com subtitulos H2 e H3, paragrafos curtos e linguagem clara).\n"
        "2. Nao invente dados falsos; explique o impacto pratico para o bolso do leitor.\n\n"
        f"Titulo original: { noticia['titulo'] }\n"
        f"Resumo: { noticia['Resumo'] if 'Resumo' in noticia else noticia['resumo'] }"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
    }
    ultimo_erro = None
    for modelo in modelos[:6]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={api_key}"
        try:
            resp = requests.post(url, json=payload, timeout=45)
        except Exception as e:
            ultimo_erro = f"{modelo}: {e}"
            continue
        if resp.status_code == 200:
            data = resp.json()
            texto = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            texto = texto.replace(chr(96)*3 + "json", "").replace(chr(96)*3, "").strip()
            return json.loads(texto)
        ultimo_erro = f"{modelo}: {resp.status_code} - {resp.text[:200]}"
    raise RuntimeError(f"Nenhum modelo respondeu: {ultimo_erro }")

def slugify(texto):
    texto = texto.lower()
    texto = re.sub(r"[áàâãä]", "a", texto)
    texto = re.sub(r"[éèêë]", "e", texto)
    texto = re.sub(r"[íìîï]", "i", texto)
    texto = re.sub(r"[óòôõö]", "o", texto)
    texto = re.sub(r"[úùûü]", "u", texto)
    texto = re.sub(r"[ç]", "c", texto)
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto[:65] or f"noticia-{int(time.time())}"

def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada.")

    historico = carregar_historico()
    noticia = buscar_noticia_nova(historico)
    if not noticia:
        print("Nenhuma notícia nova encontrada nos feeds.")
        return

    print(f"Gerando artigo para: {noticia['titulo']}")
    artigo = gerar_artigo_gemini(noticia, api_key)

    titulo_final = artigo.get("titulo", noticia["titulo"]).replace('"', "'").strip()
    desc_final = artigo.get("descricao", noticia["resumo"][:150]).replace('"', "'").strip()
    conteudo_md = artigo.get("conteudo", "").strip()
    data_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    os.makedirs(BLOG_DIR, exist_ok=True)
    nome_arquivo = f"{datetime.now().strftime('%Y-%m-%d')}-{slugify(titulo_final)}.md"
    caminho_arquivo = os.path.join(BLOG_DIR, nome_arquivo)

    frontmatter = (
        "---\n"
        f'title: "{titulo_final}"\n'
        f'description: "{desc_final}"\n'
        f'pubDate: "{data_iso}"\n'
        "heroImage: '../../assets/blog-placeholder-1.jpg'\n"
        "---\n\n"
    )

    with open(caminho_arquivo, "w", encoding="utf-8") as f:
        f.write(frontmatter + conteudo_md + "\n")

    historico.append(noticia["link"])
    salvar_historico(historico)
    print(f"Artigo salvo com sucesso: {caminho_arquivo}")

if __name__ == "__main__":
    main()
