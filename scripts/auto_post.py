import os, json, re, time
from datetime import datetime, timezone
import feedparser, requests

FEEDS = ["https://infomoney.com.br", "https://globo.com", "https://cointelegraph.com"]
HISTORICO_PATH = "scripts/historico.json"
BLOG_DIR = "src/content/blog"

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
def palavras_chave(t):
    s = re.sub(r"[^a-z0-9\s]", "", t.lower())
    stop = {"para","com","que","dos","das","uma","como","sobre","apos","mais","pelo","pela","nos","nas","diz","veja","entenda"}
    return {w for w in s.split() if len(w) > 3 and w not in stop}

def tema_repetido(titulo, antigos):
    novas = palavras_chave(titulo)
    for a in antigos[-40:]:
        ant = palavras_chave(a)
        inter = len(novas & ant)
        if ant and inter >= 2 and (inter / min(len(novas), len(ant))) >= 0.5:
            return True
    return False

def extrair_imagem_rss(entry):
    for k in ("media_content", "media_thumbnail"):
        if k in entry and entry[k]:
            u = entry[k][0].get("url", "")
            if u.startswith("http"): return u
    html = entry.get("summary", "") + " " + entry.get("description", "")
    m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', html)
    if m and "Favicon" not in m.group(1) and "g1.png" not in m.group(1):
        return m.group(1)
    return "https://unsplash.com"
def buscar_noticia_nova(h):
    for url in FEEDS:
        try:
            for e in feedparser.parse(url).entries[:12]:
                lk, ti = e.get("link","").strip(), e.get("title","").strip()
                res = re.sub(r"<[^>]+>", "", e.get("summary", e.get("description",""))).strip()
                if lk and ti and lk not in h.get("links",[]) and not tema_repetido(ti, h.get("titulos",[])):
                    return {"titulo": ti, "resumo": res[:1500], "link": lk, "imagem": extrair_imagem_rss(e)}
        except Exception as err: print(err)
    return None

def gerar_artigo_gemini(n, key):
    p = f"Reescreva como artigo financeiro SEO em PT-BR. Retorne APENAS JSON valido com chaves 'titulo', 'descricao' (max 155 chars) e 'conteudo' (Markdown H2/H3).\nTitulo: {n['titulo']}\nResumo: {n['resumo']}"
    for m in ["gemini-2.5-flash-lite", "gemini-2.5-flash"]:
        try:
            host = "https://googleapis.com"
            r = requests.post(f"https://{host}/v1beta/models/{m}:generateContent?key={key}", json={"contents":[{"parts":[{"text":p}]}]}, timeout=45)
            if r.status_code == 200:
                tx = r.json()["candidates"][0]["content"]["parts"][0]["text"].replace("```json","").replace("```","").strip()
                return json.loads(tx)
        except Exception: pass
    return {"titulo": n["titulo"], "descricao": n["resumo"][:150], "conteudo": f"## Resumo\n\n{n['resumo']}"}

def main():
    key = os.environ.get("GEMINI_API_KEY","").strip()
    for _ in range(3):
        h = carregar_historico()
        n = buscar_noticia_nova(h)
        if not n: break
        art = gerar_artigo_gemini(n, key)
        ti = " ".join(str(art.get("titulo", n["titulo"])).split()).replace('"','')
        de = " ".join(str(art.get("descricao", n["resumo"])[:150]).split()).replace('"','')
        slug = re.sub(r"[^a-z0-9]+", "-", ti.lower())[:60].strip("-") or str(int(time.time()))
        os.makedirs(BLOG_DIR, exist_ok=True)
        arq = os.path.join(BLOG_DIR, f"{datetime.now().strftime('%Y-%m-%d')}-{slug}.md")
        with open(arq, "w", encoding="utf-8") as f:
            f.write(f"---\ntitle: \"{ti}\"\ndescription: \"{de}\"\npubDate: \"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\"\nheroImage: \"{n['imagem']}\"\n---\n\n{art.get('conteudo','')}\n")
        h.setdefault("links",[]).append(n["link"])
        h.setdefault("titulos",[]).append(n["titulo"])
        salvar_historico(h)

if __name__ == "__main__": main()
