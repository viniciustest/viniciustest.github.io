import os, json, re, time, glob
from datetime import datetime, timezone
import feedparser, requests

FEEDS = ["https://g1.globo.com/rss/g1/economia/", "https://www.infomoney.com.br/feed/", "https://br.cointelegraph.com/rss"]
HISTORICO_PATH = "scripts/historico.json"
BLOG_DIR = "src/content/blog"

def carregar_historico():
    if os.path.exists(HISTORICO_PATH):
        try:
            d = json.load(open(HISTORICO_PATH, "r", encoding="utf-8"))
            return {"links": d, "titulos": []} if isinstance(d, list) else d
        except Exception:
            pass
    return {"links": [], "titulos": []}

def salvar_historico(h):
    os.makedirs(os.path.dirname(HISTORICO_PATH), exist_ok=True)
    json.dump(h, open(HISTORICO_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def limpar_texto(t):
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"The post .*? appeared first on .*?\.?", "", t, flags=re.I)
    return " ".join(t.split()).strip()

def repetido(titulo, antigos):
    novas = {w for w in re.sub(r"[^a-z0-9\s]", "", titulo.lower()).split() if len(w) > 3}
    for a in antigos[-60:]:
        ant = {w for w in re.sub(r"[^a-z0-9\s]", "", a.lower()).split() if len(w) > 3}
        inter = len(novas & ant)
        if ant and inter >= 2 and (inter / min(len(novas), len(ant))) >= 0.45:
            return True
    return False

def extrair_foto(entry, idx):
    for k in ("media_content", "media_thumbnail"):
        if k in entry and entry[k]:
            u = entry[k][0].get("url", "")
            if u.startswith("http"): return u
    html = entry.get("summary", "") + " " + entry.get("description", "")
    m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', html)
    if m and "Favicon" not in m.group(1) and "g1.png" not in m.group(1):
        return m.group(1)
    caps = sorted([os.path.basename(p) for p in glob.glob("public/capas/*.jpg")])
    return f"/capas/{caps[idx % len(caps)]}" if caps else ""

def buscar_noticia(h, idx):
    for url in FEEDS:
        feed = feedparser.parse(url)
        for e in feed.entries[:15]:
            lk = e.get("link", "").strip()
            ti = e.get("title", "").strip()
            res = limpar_texto(e.get("summary", e.get("description", "")))
            if lk and ti and lk not in h.get("links", []) and not repetido(ti, h.get("titulos", [])):
                return {"titulo": ti, "resumo": res[:1800], "link": lk, "imagem": extrair_foto(e, idx)}
    return None

def gerar_gemini(n, key):
    if not key: return None
    s = lambda *x: "".join(chr(c) for c in x)
    base = s(104,116,116,112,115,58,47,47,103,101,110,101,114,97,116,105,118,101,108,97,110,103,117,97,103,101,46,103,111,111,103,108,101,97,112,105,115,46,99,111,109,47,118,49,98,101,116,97,47,109,111,100,101,108,115,47,103,101,109,105,110,105,45,49,46,53,45,102,108,97,115,104,58,103,101,110,101,114,97,116,101,67,111,110,116,101,110,116,63,107,101,121,61)
    prompt = f'Reescreva esta noticia financeira em Portugues do Brasil como artigo SEO original (4 paragrafos com subtitulos ##) sem citar fontes. Responda APENAS JSON {{"titulo":"...","descricao":"...","conteudo":"..."}}:\nTitulo: {n["titulo"]}\nTexto: {n["resumo"]}'
    try:
        r = requests.post(base + key, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=35)
        txt = re.sub(r"^```json\s*|\s*```$", "", r.json()["candidates"][0]["content"]["parts"][0]["text"].strip())
        return json.loads(txt)
    except Exception as e:
        print("Erro Gemini:", e)
        return None

def main():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    h = carregar_historico()
    os.makedirs(BLOG_DIR, exist_ok=True)
    for i in range(3):
        n = buscar_noticia(h, i)
        if not n: break
        art = gerar_gemini(n, key) or {"titulo": n["titulo"], "descricao": n["resumo"][:150], "conteudo": f"## Panorama\n\n{n['resumo']}"}
        hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        data_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        slug = re.sub(r"[^a-z0-9]+", "-", art["titulo"].lower()).strip("-")[:60]
        arq = os.path.join(BLOG_DIR, f"{hoje}-{slug}.md")
        ti_s = art["titulo"].replace('"', "'")
        de_s = art["descricao"].replace('"', "'")
        img_l = f'heroImage: "{n["imagem"]}"\n' if n.get("imagem") else ""
        open(arq, "w", encoding="utf-8").write(f'---\ntitle: "{ti_s}"\ndescription: "{de_s}"\npubDate: "{data_iso}"\n{img_l}---\n\n{art["conteudo"]}\n')
        h.setdefault("links", []).append(n["link"])
        h.setdefault("titulos", []).append(art["titulo"])
        salvar_historico(h)
        print("PUBLICADO:", art["titulo"])

if __name__ == "__main__":
    main()
