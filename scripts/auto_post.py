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

def gerar_artigo_gemini(noticia, api_key):
    modelos = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"]
    prompt = (
        "Voce e um jornalista financeiro especializado em economia, investimentos e criptomoedas no Brasil. "
        "Reescreva a noticia abaixo como um artigo original, informativo e otimizado para SEO em portugues do Brasil.\n"
        "Regras obrigatorias:\n"
        "1. Retorne APENAS um JSON valido (sem blocos ```json( com as chaves: 'titulo', 'descricao' (maximo 155 caracteres) e 'conteudo' (texto em Markdown com subtitulos H2 e H3, paragrafos curtos e linguagem clara).\n"
        "2. Nao invente dados falsos; explique o impacto pratico para o bolso do leitor.\n\n"
        f"Titulo original: { noticia['titulo'] }\n"
        f"Resumo: { noticia['Resumo'] if 'Resumo' in noticia else noticia['resumo'] }"
    )
    resumo_limpo = noticia.get('Resumo', noticia.get('resumo', '')).strip()
    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={api_key}"
        gen_cfg = {"temperature": 0.7, "maxOutputTokens": 2048}
        if "2.5" in modelo:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
        for tentativa in range(2):
            try:
                resp = requests.post(url, json=payload, timeout=45)
                if resp.status_code == 200:
                    data = resp.json()
                    texto = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    texto = texto.replace(chr(96)*3 + "json", "").replace(chr(96)*3, "").strip()
                    return json.loads(texto)
                if resp.status_code in (429, 503):
                    time.sleep(8)
                else:
                    break
            except Exception:
                break
    print("API dl Gemini ocupada no momento; usando fallback editorial local.")
    conteudo_fallback = (
        f"## Resumo do Mercado\n\n{noticia['titulo']}\n\n{resumo_limpo}\n\n"
        "## O que isso significa para o investidor\n\n"
        "Acompanhar as atualizacoes economicas e financeiras e essencial para tomar decisoes mais seguras no dia a dia. "
        "Esta noticia destaca um dos principais movimentos do mercado neste momento."
    )
    return {
        "titulo": noticia["titulo"],
        "descricao": (resumo_limpo[:150] if resumo_limpo else noticia["titulo"][:150]),
        "conteudo": conteudo_fallback
    }

IMAGENS_FINANCAS = ['https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1518546305927-5a555bb7020d?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1579621970563-ebec560ff3e?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?auto=format&fit=crop&w=1200&q=80']
def escolher_imagem(t): return IMAGENS_FINANCAS[abs(hash(t)) % len(IMAGENS_FINANCAS)]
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

    titulo_final = " ".join(str(artigo.get("titulo", noticia["titulo"])).split()).replace(chr(34), "").strip() # artigo.get("titulo", noticia["titulo"]).replace('"', "'").strip()
    desc_final = " ".join(str(artigo.get("descricao", noticia.get("resumo", ""))[:150]).split()).replace(chr(34), "").strip() # artigo.get("descricao", noticia["resumo"][:150]).replace('"', "'").strip()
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
        "heroImage: "{escolher_imagem(titulo_final)}"\n"
        "---\n\n"
    )

    with open(caminho_arquivo, "w", encoding="utf-8") as f:
        f.write(frontmatter + conteudo_md + "\n")

    historico.append(noticia["link"])
    salvar_historico(historico)
    print(f"Artigo salvo com sucesso: {caminho_arquivo}")

if __name__ == "__main__":
    main()
