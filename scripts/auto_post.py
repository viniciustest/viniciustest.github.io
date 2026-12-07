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
def escolher_imagem(t, img_rss=""):
    if img_rss and img_rss.startswith("http") and "Favicon" not in img_rss:
        return img_rss
    u = "https://images.unsplash.com/photo-"
    q = "?auto=format&fit=crop&w=1200&q=80"
    temas = {
        "futebol": [
            u+"1508098682722-e99c43a406b2"+q,
            u+"1574629810360-7efbbe195018"+q,
            u+"1518605368461-1ee7e161cd66"+q,
            u+"1522778119026-d647f0596c20"+q,
            u+"1431324155629-1a6deb1dec8d"+q
        ],
        "loteria": [
            u+"1518133910546-b6c2fb7d79e0"+q,
            u+"1596838132731-3301c3fd4317"+q,
            u+"1580519542036-c47de6196ba5"+q,
            u+"1634128221889-82ed6efebfc3"+q
        ],
        "politica": [
            u+"1541872703-74c5e44368f9"+q,
            u+"1529107386315-e1a2ed48a620"+q,
            u+"1555848962-6e79363ec58f"+q,
            u+"1575320181282-9afab399332c"+q,
            u+"1523292562811-8fa7962a88c8"+q
        ],
        "tecnologia": [
            u+"1518770660439-4636190af475"+q,
            u+"1677442136019-21780ecad995"+q,
            u+"1550751827-4bd374c3f58b"+q,
            u+"1526374965328-7f61d4dc18c5"+q
        ],
        "carros": [
            u+"1494976388531-d1058494cdd8"+q,
            u+"1492144534655-ae79c964c9d7"+q,
            u+"1503376780353-7e6692767b70"+q
        ],
        "saude": [
            u+"1505751172876-fa1923c5c528"+q,
            u+"1584308666744-24d5c474f2ae"+q,
            u+"1576091160399-112ba8d25d1d"+q
        ],
        "agro": [
            u+"1500382017468-9049fed747ef"+q,
            u+"1516467508483-a7212febe31a"+q,
            u+"1500937386664-56d1dfef3854"+q
        ],
        "cripto": [
            u+"1518546305927-5a555bb7020d"+q,
            u+"1621761191319-c6fb62004040"+q,
            u+"1622630998477-20aa696ecb05"+q
        ],
        "financas": [
            u+"1611974789855-9c2a0a7236a3"+q,
            u+"1590283603385-17ffb3a7f29f"+q,
            u+"1579621970563-ebec560ff3e"+q,
            u+"1526304640581-d334cdbbf45e"+q,
            u+"1554224155-6726b3ff858f"+q
        ]
    }
    chaves = {
        "futebol": ["futebol","palmeiras","flamengo","corinthians","sao paulo","santos","gremio","inter","atletico","cruzeiro","copa do brasil","liverpool","manchester","clube","campeao"],
        "loteria": ["mega-sena","quina","lotofacil","lotomania","loteria","dia de sorte","aposta","sorteio"],
        "politica": ["lula","bolsonaro","senado","camara","congresso","stf","eleic","prefeito","governo","ministro","milei","trump","israel","netanyahu","ira","pec","justica","alcolumbre"],
        "tecnologia": ["ia ","inteligencia artificial","google","microsoft","apple","meta","nvidia","openai","chatgpt","robo","hacker","ciberseguranca","instagram","tiktok","discord","spacex","chip"],
        "carros": ["carro","veiculo","ipva","licenciamento","moto","bmw","volkswagen","chevrolet","byd","tesla","pneu","cnh","etanol"],
        "saude": ["saude","anvisa","vacina","hospital","medico","mpox","emagrecedora","remedio","medicamento"],
        "agro": ["agro","frango","carne","boi","pecuaria","safra","cana","soja","pessego","maracuja","fazenda"],
        "cripto": ["bitcoin","btc","cripto","ethereum","binance","blockchain"],
    }
    s = t.lower()
    for a, b in [("á","a"),("à","a"),("â","a"),("ã","a"),("é","e"),("ê","e"),("í","i"),("ó","o"),("ô","o"),("õ","o"),("ú","u"),("ç","c")]:
        s = s.replace(a, b)
    for k, pals in chaves.items():
        if any(w in s for w in pals):
            lista = temas[k]
            return lista[sum(ord(c) for c in t) % len(lista)]
    lista = temas["financas"]
    return lista[sum(ord(c) for c in t) % len(lista)]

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
        raise RuntimeError("GEMINI_API_KEY nao configurada.")

    for _ in range(3):
        historico = carregar_historico()
        noticia = buscar_noticia_nova(historico)
        if not noticia:
            print("Sem mais noticias novas.")
            break

        print("Gerando artigo para:", noticia["titulo"])
        artigo = gerar_artigo_gemini(noticia, api_key)

        titulo_final = " ".join(str(artigo.get("titulo", noticia["titulo"])).split()).replace(chr(34), "").strip()
        desc_final = " ".join(str(artigo.get("descricao", noticia.get("resumo", ""))[:150]).split()).replace(chr(34), "").strip()
        conteudo_md = str(artigo.get("conteudo", "")).strip()
        data_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        img_url = escolher_imagem(titulo_final) if "escolher_imagem" in globals() else ""

        os.makedirs(BLOG_DIR, exist_ok=True)
        nome_arquivo = f"{datetime.now().strftime('%Y-%m-%d')}-{slugify(titulo_final)}.md"
        caminho_arquivo = os.path.join(BLOG_DIR, nome_arquivo)

        frontmatter = f"---\ntitle: \"{titulo_final}\"\ndescription: \"{desc_final}\"\npubDate: \"{data_iso}\"\nheroImage: \"{img_url}\"\n---\n\n"
        with open(caminho_arquivo, "w", encoding="utf-8") as f:
            f.write(frontmatter + conteudo_md + "\n")

        historico.append(noticia["link"])
        salvar_historico(historico)
        print("Artigo salvo:", caminho_arquivo)
        time.sleep(3)

if __name__ == "__main__":
    main()
