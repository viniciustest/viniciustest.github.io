#!/usr/bin/env python3
import os
import json
import feedparser
import requests
from datetime import datetime
from pathlib import Path

FEEDS = [
    "https://www.infomoney.com.br/feed/",
    "https://g1.globo.com/rss/g1/economia/"
]
HISTORICO_PATH = Path("scripts/historico.json")
OUTPUT_DIR = Path("src/content/blog")
HERO_IMAGE = "../../assets/blog-placeholder-1.jpg"
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

def carregar_historico():
    if HISTORICO_PATH.exists():
        with open(HISTORICO_PATH, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def salvar_historico(historico):
    HISTORICO_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORICO_PATH, "w", encoding="utf-8") as f:
        json.dump(list(historico), f, ensure_ascii=False, indent=2)

def buscar_nova_noticia(historico):
    for feed_url in FEEDS:
        feed = feedparser.parse(feed_url)
        for entry in feed.entries:
            link = entry.get("link", "")
            if link and link not in historico:
                return {
                    "title": entry.get("title", "").strip(),
                    "summary": entry.get("summary", entry.get("description", "")).strip(),
                    "link": link,
                    "published": entry.get("published", datetime.now().isoformat())
                }
    return None

def reescrever_com_gemini(title, summary):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não definido no ambiente")

    prompt = f"""Reescreva a notícia abaixo como um artigo SEO em português do Brasil, em Markdown.
Regras:
- Título otimizado para SEO (máx 60 caracteres)
- Meta description (máx 155 caracteres)
- Texto estruturado com H2, H3, listas, negrito
- Tom jornalístico, direto, sem floreios
- 400-600 palavras
- Não inclua o frontmatter, apenas o corpo do artigo

Título original: {title}
Resumo original: {summary}"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048}
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    resp = requests.post(GEMINI_API_URL, json=payload, headers=headers, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()

def extrair_titulo_seo(markdown):
    for line in markdown.splitlines():
        if line.startswith("# "):
            return line[2:].strip()[:60]
    return "Artigo sobre Finanças"

def extrair_descricao_seo(markdown):
    for line in markdown.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("##"):
            return line[:155]
    return "Análise de notícia financeira."

def slugify(text):
    import re
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")[:80]

def salvar_artigo(title, description, markdown, pub_date):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(title)
    filename = f"{pub_date[:10]}-{slug}.md"
    filepath = OUTPUT_DIR / filename

    frontmatter = f"""---
title: "{title.replace('"', '\\"')}"
description: "{description.replace('"', '\\"')}"
pubDate: {pub_date}
heroImage: "{HERO_IMAGE}"
---

"""
    content = frontmatter + markdown
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath

def main():
    historico = carregar_historico()
    noticia = buscar_nova_noticia(historico)
    if not noticia:
        print("Nenhuma notícia nova encontrada.")
        return

    print(f"Processando: {noticia['title']}")
    markdown = reescrever_com_gemini(noticia["title"], noticia["summary"])
    titulo_seo = extrair_titulo_seo(markdown)
    descricao_seo = extrair_descricao_seo(markdown)
    pub_date = noticia["published"]
    if "T" not in pub_date:
        pub_date = datetime.now().isoformat()

    filepath = salvar_artigo(titulo_seo, descricao_seo, markdown, pub_date)
    historico.add(noticia["link"])
    salvar_historico(historico)
    print(f"Artigo salvo em: {filepath}")

if __name__ == "__main__":
    main()
