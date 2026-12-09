import os, json, re, time
from datetime import datetime, timezone
import feedparser, requests

FEEDS = ['https://www.infomoney.com.br/feed/', 'https://g1.globo.com/rss/g1/economia/', 'https://br.cointelegraph.com/rss']
HISTORICO_PATH = "scripts/historico.json"
BLOG_DIR = "src/content/blog"

TEMAS_IMG = {'cripto': ['https://images.unsplash.com/photo-1518546305927-5a555bb7020d?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1621761191319-c6fb62004040?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1639762681485-074b7f938ba0?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1642790106117-e829e14a795f?auto=format&fit=crop&w=1200&q=80'], 'loteria': ['https://images.unsplash.com/photo-1554224155-6726b3ff858f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1579621970563-ebec7560ff3e?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1554224155-6726b3ff858f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1565514020179-026b92b84bb6?auto=format&fit=crop&w=1200&q=80'], 'politica': ['https://images.unsplash.com/photo-1529107386315-e1a2ed48a620?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1541872703-74c5e44368f9?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=1200&q=80'], 'bolsa': ['https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1535320903710-d993d3d77d29?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1642543492481-44e81e3914a7?auto=format&fit=crop&w=1200&q=80']}
def escolher_capa_tema(titulo, idx):
    t = titulo.lower()
    if any(k in t for k in ["bitcoin", "cripto", "ethereum", "token", "blockchain"]):
        l = TEMAS_IMG["cripto"]
    elif any(k in t for k in ["mega-sena", "quina", "lotomania", "loteria", "prêmio", "premio"]):
        l = TEMAS_IMG["loteria"]
    elif any(k in t for k in ["lula", "bolsonaro", "milei", "trump", "governo", "eleições", "israel", "china", "stj"]):
        l = TEMAS_IMG["politica"]
    else:
        l = TEMAS_IMG["bolsa"]
    return l[(idx + int(time.time())) % len(l)]


IMAGENS_FALLBACK = [""] # 'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1579621970563-ebec560ff3e?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1518546305927-5a555bb7020d?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1554224155-6726b3ff858f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1565514020179-026b92b84bb6?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1642790106117-e829e14a795f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1639762681485-074b7f938ba0?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1535320903710-d993d3d77d29?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1642543492481-44e81e3914a7?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1529107386315-e1a2ed48a620?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1541872703-74c5e44368f9?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1574629810360-7efbbe195018?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1621761191319-c6fb62004040?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1444653614773-995cb1ef9efa?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?auto=format&fit=crop&w=1200&q=80', 'https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?auto=format&fit=crop&w=1200&q=80']

def carregar_historico():
    if os.path.exists(HISTORICO_PATH):
        try:
            with open(HISTORICO_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
                return {"links": d, "titulos": []} if isinstance(d, list) else d
        except Exception:
            pass
    return {"links": [], "titulos": []}

def salvar_historico(h):
    os.makedirs(os.path.dirname(HISTORICO_PATH), exist_ok=True)
    with open(HISTORICO_PATH, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=2)

def limpar_texto_rss(texto):
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"The post .*? appeared first on .*?\.?", "", texto, flags=re.IGNORECASE)
    return " ".join(texto.split()).strip()

def palavras_chave(t):
    s = re.sub(r"[^a-z0-9\s]", "", t.lower())
    stop = {"para","com","que","dos","das","uma","como","sobre","apos","mais","pelo","pela","nos","nas","diz","veja","entenda"}
    return {w for w in s.split() if len(w) > 3 and w not in stop}

def tema_repetido(titulo, antigos):
    novas = palavras_chave(titulo)
    for a in antigos[-50:]:
        ant = palavras_chave(a)
        inter = len(novas & ant)
        if ant and inter >= 2 and (inter / min(len(novas), len(ant))) >= 0.45:
            return True
    return False

def extrair_imagem_rss(entry, idx):
    for k in ("media_content", "media_thumbnail"):
        if k in entry and entry[k]:
            u = entry[k][0].get("url", "")
            if u.startswith("http"): return u
    html = entry.get("summary", "") + " " + entry.get("description", "")
    m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', html)
    if m and "Favicon" not in m.group(1) and "g1.png" not in m.group(1):
        return m.group(1)
    import glob; usadas = [re.search(r"heroImage:\s*\"(.*?)\"", open(p, encoding="utf-8").read()).group(1) for p in sorted(glob.glob("src/content/blog/*.md"))[-18:] if "heroImage:" in open(p, encoding="utf-8").read()]; livres = [x for x in IMAGENS_FALLBACK if x not in usadas] or IMAGENS_FALLBACK; return livres[idx % len(livres)]

def buscar_noticia_nova(h, idx):
    for url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:15]:
                lk = e.get("link", "").strip()
                ti = e.get("title", "").strip()
                res = limpar_texto_rss(e.get("summary", e.get("description", "")))
                if lk and ti and lk not in h.get("links", []) and not tema_repetido(ti, h.get("titulos", [])):
                    return {"titulo": ti, "resumo": res[:1500], "link": lk, "imagem": extrair_imagem_rss(e, idx)}
        except Exception as err:
            print(f"Erro no feed {url}: {err}")
    return None

def gerar_artigo_gemini(n, key):
    if not key:
        return None
    prompt = (
        "Você é um jornalista financeiro sênior escrevendo para o blog Radar Financeiro. "
        "Com base na notícia abaixo, escreva um artigo original, completo, informativo e otimizado para SEO em Português do Brasil (mínimo de 4 parágrafos bem estruturados com subtítulos H2 e H3 em Markdown). "
        "NUNCA mencione a fonte original ou frases como 'appeared first on'. "
        "Retorne APENAS um JSON válido com as chaves: 'titulo', 'descricao' (máximo 155 caracteres) e 'conteudo'.\n\n"
        f"Notícia base: {n['titulo']}\nDetalhes: {n['resumo']}"
    )
    for modelo in ["gemini-2.5-flash", "gemini-2.5-flash-lite"]:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=45
            )
            if r.status_code == 200:
                tx = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                tx = re.sub(r"^```json\s*|\s*```$", "", tx.strip())
                return json.loads(tx)
            else:
                print(f"Erro API Gemini ({modelo}): {r.status_code} - {r.text}")
        except Exception as e:
            print(f"Exceção Gemini ({modelo}): {e}")
    return None

def main():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    for i in range(3):
        h = carregar_historico()
        n = buscar_noticia_nova(h, i)
        if not n:
            print("Nenhuma notícia inédita encontrada.")
            break
        art = gerar_artigo_gemini(n, key)
        if not art:
            print(f"Pulando '{n['titulo']}' pois a IA não respondeu (evitando post copiado).")
            continue
        ti = " ".join(str(art.get("titulo", n["titulo"])).split()).replace('"', '')
        de = " ".join(str(art.get("descricao", n["resumo"])[:155]).split()).replace('"', '')
        conteudo = art.get("conteudo", "").strip()
        slug = re.sub(r"[^a-z0-9]+", "-", ti.lower())[:60].strip("-") or str(int(time.time()))
        os.makedirs(BLOG_DIR, exist_ok=True)
        arq = os.path.join(BLOG_DIR, f"{datetime.now().strftime('%Y-%m-%d')}-{slug}.md")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(
                f"---\n"
                f"title: \"{ti}\"\n"
                f"description: \"{de}\"\n"
                f"pubDate: \"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\"\n"
                f"heroImage: \"{n['imagem']}\"\n"
                f"---\n\n{conteudo}\n"
            )
        print(f"Artigo criado: {arq}")
        h.setdefault("links", []).append(n["link"])
        h.setdefault("titulos", []).append(n["titulo"])
        salvar_historico(h)
        time.sleep(2)

if __name__ == "__main__":
    main()
