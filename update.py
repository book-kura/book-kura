import os, json, re, random, time, urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.parse import quote
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY")
TAG = os.environ.get("AMAZON_TRACKING_ID") or "skusagi8655-22"
BASE_URL = "https://book-kura.github.io/book-kura"
client = genai.Client(api_key=API_KEY)

def clean_href(u):
  m = re.search(r"https?://[^\s\)\]\">]+", str(u or ""))
  return m.group(0) if m else str(u or "").strip()

def isbn13_to_10(s):
  s = re.sub(r"[^0-9]", "", str(s))
  if len(s) == 10: return s
  if len(s) != 13 or not s.startswith("978"): return ""
  c = s[3:12]
  r = 11 - (sum((10 - i) * int(d) for i, d in enumerate(c)) % 11)
  return c + ("0" if r == 11 else ("X" if r == 10 else str(r)))

def make_svg(title, author, sec):
  bg, fg, ac = ("#FDF2F4", "#6B2138", "#BE185D") if sec == "female" else ("#FBF3E4", "#4A3222", "#B45309")
  t = re.sub(r"[&<>\"']", "", title)
  a = re.sub(r"[&<>\"']", "", author)[:14]
  ls = [t[i:i+8] for i in range(0, min(len(t), 24), 8)]
  ts = "".join(f'<tspan x="72" dy="{19 if i else 0}">{ln}</tspan>' for i, ln in enumerate(ls))
  svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="140" height="198" viewBox="0 0 140 198"><rect width="140" height="198" fill="{bg}"/><rect x="10" y="8" width="122" height="182" fill="none" stroke="{ac}" stroke-width="1.5" rx="3"/><text x="72" y="72" text-anchor="middle" font-family="serif" font-weight="bold" font-size="12" fill="{fg}">{ts}</text><text x="72" y="156" text-anchor="middle" font-family="sans-serif" font-size="9" fill="{fg}">{a}</text><text x="72" y="180" text-anchor="middle" font-family="serif" font-size="7" fill="{ac}" font-weight="bold">MANGA KURA</text></svg>'
  return "data:image/svg+xml;utf8," + quote(svg)

def lookup_meta(title, author, sec):
  isbn10, cover, raws = "", "", []
  for q in [f"{title} 1", title]:
    try:
      u = clean_href(f"https://www.googleapis.com/books/v1/volumes?q={quote(q)}&maxResults=5")
      req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
      with urllib.request.urlopen(req, timeout=5) as resp:
        for it in json.loads(resp.read().decode()).get("items", []):
          v = it.get("volumeInfo", {})
          vt = v.get("title", "")
          if title[:4] not in vt and vt[:4] not in title: continue
          for idt in v.get("industryIdentifiers", []):
            val = idt.get("identifier", "")
            if len(val) in (10, 13):
              raws.append(val)
              if not isbn10: isbn10 = isbn13_to_10(val)
          if not cover:
            lk = v.get("imageLinks", {})
            tb = lk.get("thumbnail") or lk.get("smallThumbnail")
            if tb: cover = tb.replace("http://", "https://")
      time.sleep(0.1)
      if isbn10 and cover: break
    except Exception: pass
  if not cover:
    for r in raws[:2]:
      try:
        with urllib.request.urlopen(clean_href(f"https://api.openbd.jp/v1/get?isbn={r}"), timeout=4) as resp:
          arr = json.loads(resp.read().decode())
          if arr and arr[0] and arr[0].get("summary", {}).get("cover"):
            cover = arr[0]["summary"]["cover"].replace("http://", "https://")
            break
      except Exception: pass
  return isbn10, (cover or make_svg(title, author, sec))

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
today_date = f"{now.year}年{now.month}月{now.day}日({['月','火','水','木','金','土','日'][now.weekday()]})"
short_date, stamp, slug, iso = f"{now.month}/{now.day}", now.strftime("%m/%d %H:%M"), now.strftime("%Y%m%d-%H%M"), now.strftime("%Y-%m-%d")

angles = ["【99円（最大87%OFF）コミック】人気レーベル特別セール特集（tag: 99円セール）","【実質半額・50%以上還元】ポイント大還元祭・対象コミック特集（tag: 50%還元）","【1〜3巻無料・期間限定】今すぐ無料で読み始められる話題作特集（tag: 無料コミック）","【全巻完結・イッキ読み】週末に一気読みしたい名作コミック特集（tag: 完結名作）"]
themes = ["異世界ファンタジー・転生・スキル無双系と大人向けサスペンスを厚めに","社会派ドラマ・裏社会・お仕事プロフェッショナル漫画を厚めに","マンガ大賞・このマンガがすごい！上位の通好み話題作を中心に","全5〜15巻程度でサクッと完結する隠れた良作・ヒューマンドラマを多めに"]

articles = json.load(open("articles.json", encoding="utf-8")) if os.path.exists("articles.json") else []
exc = "、".join(articles[0].get("titles", [])[:35]) if articles else "なし"
prompt = open("prompt.txt", encoding="utf-8").read().replace("{today_date}", today_date).replace("{short_date}", short_date).replace("{feature_angle}", random.choice(angles)).replace("{today_theme}", random.choice(themes)).replace("{exclude_titles}", exc)

res = client.models.generate_content(model="gemini-3.8-flash", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=32768, temperature=0.95))
data = json.loads(res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
items = data.get("items", [])

for it in items:
  isbn10, img = lookup_meta(it["title"], it.get("author", ""), it.get("section", "male"))
  q = quote(it.get("search_query") or f"{it['title']} 1巻 Kindle")
  it["url"] = clean_href(f"[https://www.amazon.co.jp/dp/](https://www.amazon.co.jp/dp/){isbn10}?tag={TAG}") if isbn10 else clean_href(f"[https://www.amazon.co.jp/s?k=](https://www.amazon.co.jp/s?k=){q}&i=digital-text&tag={TAG}")
  it["image_url"] = img
  it["comment"] = re.sub(r"[（(]\d+文字[）)]", "", it.get("comment", "")).strip()

def cards_html(lst):
  out = []
  for it in lst:
    t, a, href = re.sub(r'["<>]', '', it['title']), re.sub(r'["<>]', '', it.get('author', '')), clean_href(it["url"])
    lbl = "Amazon商品ページへ ↗" if "/dp/" in href else "Amazonでチェック ↗"
    out.append(f'<div class="cd"><a href="{href}" target="_blank" rel="noopener noreferrer"><img src="{it["image_url"]}" data-title="{t}" alt="{t}" class="cv js-cover" loading="lazy"></a><div class="bd"><div><div class="bm"><span class="bg">{it.get("badge","セール")}</span><span class="au">{a}</span></div><h3><a href="{href}" target="_blank" rel="noopener noreferrer">{t}</a></h3><p class="dl">{it.get("deal_text","")}</p><p class="cm">{it.get("comment","")}</p></div><div class="ft"><span class="tm">確認：{stamp}</span><a href="{href}" target="_blank" rel="noopener noreferrer" class="bt">{lbl}</a></div></div></div>')
  return "\n".join(out)

males = [x for x in items if x.get("section") == "male"]
females = [x for x in items if x.get("section") == "female"]
rel_html = "".join(f'<a href="{r["path"].replace("articles/","")}" class="rc"><div style="font-size:11px;color:#8D6E63">{r["tag"]} ・ {r["date"]}</div><div style="font-size:13px;font-weight:700">{r["title"]}</div></a>' for r in articles[:5])

os.makedirs("articles", exist_ok=True)
path = f"articles/{slug}.html"
full_url = clean_href(f"{BASE_URL}/{path}")
st, sl = re.sub(r'["<>]', '', data['article_title']), re.sub(r'["<>]', '', data.get('lead_text', ''))

html = open("template.html", encoding="utf-8").read().replace("{{TITLE}}", st).replace("{{LEAD}}", sl).replace("{{URL}}", full_url).replace("{{TAG}}", data.get("tag", "Kindleセール")).replace("{{DATE}}", today_date).replace("{{MALE_SUM}}", data.get("male_summary", "")).replace("{{FEMALE_SUM}}", data.get("female_summary", "")).replace("{{MALE_CNT}}", str(len(males))).replace("{{FEMALE_CNT}}", str(len(females))).replace("{{MALE_CARDS}}", cards_html(males)).replace("{{FEMALE_CARDS}}", cards_html(females)).replace("{{RELATED}}", rel_html)
open(path, "w", encoding="utf-8").write(html)

x_body = f"☕️【Kindleセール速報】{data['article_title']}\n\n" + "\n".join(f"・『{x['title']}』" for x in items[:4]) + f"\nほか厳選{len(items)}作品を掲載！\n\n▼ 一覧はこちら\n{full_url}\n#Kindleセール"
open("x_post.txt", "w", encoding="utf-8").write(x_body)

articles.insert(0, {"slug": slug, "path": path, "title": data["article_title"], "lead": data.get("lead_text", ""), "tag": data.get("tag", "Kindleセール"), "date": today_date, "iso_date": iso, "pub_rfc": format_datetime(now), "count": len(items), "titles": [x["title"] for x in items]})
json.dump(articles[:60], open("articles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

rss = f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>マンガ蔵</title><link>{BASE_URL}/</link><description>Kindleセール速報</description>' + "".join(f'<item><title>{re.sub(r"[&<>]","",a["title"])}</title><link>{BASE_URL}/{a["path"]}</link><guid>{BASE_URL}/{a["path"]}</guid><pubDate>{a.get("pub_rfc",format_datetime(now))}</pubDate><description>{re.sub(r"[&<>]","",a["lead"])}</description></item>' for a in articles[:15]) + '</channel></rss>'
open("feed.xml", "w", encoding="utf-8").write(rss)

sm = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="[http://www.sitemaps.org/schemas/sitemap/0.9](http://www.sitemaps.org/schemas/sitemap/0.9)">' + f'<url><loc>{BASE_URL}/</loc></url>' + "".join(f'<url><loc>{BASE_URL}/{a["path"]}</loc></url>' for a in articles[:60]) + '</urlset>'
open("sitemap.xml", "w", encoding="utf-8").write(sm)
print("Done:", path)
