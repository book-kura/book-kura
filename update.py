import os, json, re, urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.parse import quote
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY")
TAG = os.environ.get("AMAZON_TRACKING_ID") or "skusagi8655-22"
P = "https" + "://"
BASE_URL = P + "book-kura.github.io/book-kura"
AMZ = P + "www.amazon.co.jp"
client = genai.Client(api_key=API_KEY)

def norm_title(title):
  return re.split(r"[〜～―：:（(【\[]", str(title or ""))[0].strip()

def make_svg(title, author, sec):
  bg, fg, ac = ("#FDF2F4", "#6B2138", "#BE185D") if sec == "female" else ("#FBF3E4", "#4A3222", "#B45309")
  t = re.sub(r"[&<>\"']", "", title)
  a = re.sub(r"[&<>\"']", "", author)[:14]
  ls = [t[i:i+8] for i in range(0, min(len(t), 24), 8)]
  ts = "".join(f'<tspan x="72" dy="{19 if i else 0}">{ln}</tspan>' for i, ln in enumerate(ls))
  svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="140" height="198" viewBox="0 0 140 198"><rect width="140" height="198" fill="{bg}"/><rect x="10" y="8" width="122" height="182" fill="none" stroke="{ac}" stroke-width="1.5" rx="3"/><text x="72" y="72" text-anchor="middle" font-family="serif" font-weight="bold" font-size="12" fill="{fg}">{ts}</text><text x="72" y="156" text-anchor="middle" font-family="sans-serif" font-size="9" fill="{fg}">{a}</text><text x="72" y="180" text-anchor="middle" font-family="serif" font-size="7" fill="{ac}" font-weight="bold">MANGA KURA</text></svg>'
  return "data:image/svg+xml;utf8," + quote(svg)

def fetch_google_books_cover(title):
  try:
    gb = P + f"www.googleapis.com/books/v1/volumes?q={quote(title)}&maxResults=3"
    with urllib.request.urlopen(gb, timeout=4) as resp:
      for it in json.loads(resp.read().decode()).get("items", []):
        lk = it.get("volumeInfo", {}).get("imageLinks", {})
        tb = lk.get("thumbnail") or lk.get("smallThumbnail")
        if tb:
          return tb.replace("http://", P).replace("&edge=curl", "")
  except Exception:
    pass
  return ""

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
w_idx = now.weekday()
today_date = f"{now.year}年{now.month}月{now.day}日({['月','火','水','木','金','土','日'][w_idx]})"
ym_str = f"{now.year}年{now.month}月"
short_date, stamp, slug, iso = f"{now.month}/{now.day}", now.strftime("%m/%d %H:%M"), now.strftime("%Y%m%d-%H%M"), now.strftime("%Y-%m-%d")

daily_angles = [
  "週明けの通勤・通学に一気読みしたい高還元＆名作コミック特集",
  "火曜更新！Kindleポイント還元・セール対象の話題作特集",
  "水曜の折り返しに読破したい完結名作＆高還元コミック特集",
  "木曜狙い目！実質半額級ポイント還元＆割引コミック特集",
  "金曜夜から週末にイッキ読みしたい大人気コミック厳選特集",
  "土曜の休日にじっくり浸れる高評価・定番名作コミック特集",
  "日曜締め切り前にチェック！今週の注目セール＆還元コミックまとめ"
]

articles = json.load(open("articles.json", encoding="utf-8")) if os.path.exists("articles.json") else []

exc_set = set()
for past_art in articles[:15]:
  for t in past_art.get("titles", []):
    nt = norm_title(t)
    if nt:
      exc_set.add(nt)
exc_str = "、".join(list(exc_set)[:80]) if exc_set else "なし"

prompt = (
  open("prompt.txt", encoding="utf-8").read()
  .replace("{today_date}", today_date)
  .replace("{ym_str}", ym_str)
  .replace("{short_date}", short_date)
  .replace("{daily_angle}", daily_angles[w_idx])
  .replace("{exclude_titles}", exc_str)
)

try:
  res = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=prompt,
    config=types.GenerateContentConfig(
      response_mime_type="application/json",
      temperature=0.7,
      max_output_tokens=16384
    )
  )
except Exception as e:
  print("Gemini API error:", e)
  raise SystemExit(0)

raw_text = res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
m = re.search(r"\{.*\}", raw_text, re.S)
if not m:
  print("Skipped today: JSON not found in response.")
  raise SystemExit(0)

data = json.loads(m.group(0))
ai_items = data.get("items", [])

items = []
seen = set()
for it in ai_items:
  base_t = norm_title(it.get("title", ""))
  if not base_t or base_t in exc_set or base_t in seen:
    continue
  seen.add(base_t)
  sec = it.get("section") if it.get("section") in ("male", "female") else "male"
  author = it.get("author", "").strip()
  cover = fetch_google_books_cover(base_t) or make_svg(base_t, author, sec)
  q_amz = quote(f"{base_t} 1巻 Kindle")
  # 誤った「無料」断言を防ぐサニタイズ
  badge = re.sub(r"無料|0円", "注目セール", it.get("badge", "高還元対象"))
  deal_text = re.sub(r"(\d+巻)?無料|0円で配信中", "Kindleセール・高還元対象（最新価格はリンク先で確認）", it.get("deal_text", ""))
  items.append({
    "section": sec,
    "title": base_t,
    "author": author,
    "badge": badge,
    "deal_text": deal_text,
    "comment": re.sub(r"[（(]\d+文字[）)]", "", it.get("comment", "")).strip(),
    "url": f"{AMZ}/s?k={q_amz}&i=digital-text&tag={TAG}",
    "image_url": cover
  })

if len(items) < 4:
  print(f"Skipped today: only {len(items)} valid items.")
  raise SystemExit(0)

def cards_html(lst):
  out = []
  for it in lst:
    t = re.sub(r'["<>]', '', it['title'])
    a = re.sub(r'["<>]', '', it.get('author', ''))
    href = it["url"]
    out.append(f'<div class="cd"><a href="{href}" target="_blank" rel="noopener noreferrer"><img src="{it["image_url"]}" data-title="{t}" alt="{t}" class="cv js-cover" loading="lazy"></a><div class="bd"><div><div class="bm"><span class="bg">{it["badge"]}</span><span class="au">{a}</span></div><h3><a href="{href}" target="_blank" rel="noopener noreferrer">{t}</a></h3><p class="dl">{it["deal_text"]}</p><p class="cm">{it["comment"]}</p></div><div class="ft"><span class="tm">更新：{stamp}</span><a href="{href}" target="_blank" rel="noopener noreferrer" class="bt">Kindleでチェック ↗</a></div></div></div>')
  return "\n".join(out)

males = [x for x in items if x.get("section") == "male"]
females = [x for x in items if x.get("section") == "female"]
rel_html = "".join(f'<a href="{r["path"].replace("articles/","")}" class="rc"><div style="font-size:11px;color:#8D6E63">{r["tag"]} ・ {r["date"]}</div><div style="font-size:13px;font-weight:700">{r["title"]}</div></a>' for r in articles[:5])

os.makedirs("articles", exist_ok=True)
path = f"articles/{slug}.html"
full_url = f"{BASE_URL}/{path}"
st, sl = re.sub(r'["<>]', '', data['article_title']), re.sub(r'["<>]', '', data.get('lead_text', ''))

html = open("template.html", encoding="utf-8").read().replace("{{TITLE}}", st).replace("{{LEAD}}", sl).replace("{{URL}}", full_url).replace("{{TAG}}", data.get("tag", "Kindleセール")).replace("{{DATE}}", today_date).replace("{{MALE_SUM}}", data.get("male_summary", "")).replace("{{FEMALE_SUM}}", data.get("female_summary", "")).replace("{{MALE_CNT}}", str(len(males))).replace("{{FEMALE_CNT}}", str(len(females))).replace("{{MALE_CARDS}}", cards_html(males)).replace("{{FEMALE_CARDS}}", cards_html(females)).replace("{{RELATED}}", rel_html)
open(path, "w", encoding="utf-8").write(html)

picks = [f"・『{it['title']}』（{it['badge']}）" for it in items[:3]]
x_body = (
  f"☕️【Kindleセール速報】\n"
  f"{data['article_title']}\n\n"
  + "\n".join(picks) +
  f"\nほか厳選{len(items)}作品を掲載📚\n\n"
  f"▼ 一覧はこちら\n{full_url}\n"
  f"#Kindleセール #漫画好きと繋がりたい"
)
open("x_post.txt", "w", encoding="utf-8").write(x_body)

light_books = [{
  "t": x["title"],
  "a": x["author"],
  "d": x["deal_text"],
  "b": x["badge"],
  "c": x["comment"],
  "u": x["url"]
} for x in items]

articles.insert(0, {
  "slug": slug,
  "path": path,
  "title": data["article_title"],
  "lead": data.get("lead_text", ""),
  "tag": data.get("tag", "Kindleセール"),
  "date": today_date,
  "iso_date": iso,
  "pub_rfc": format_datetime(now),
  "count": len(items),
  "titles": [x["title"] for x in items],
  "x_post": x_body,
  "books": light_books
})
json.dump(articles[:60], open("articles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

rss = f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>マンガ蔵</title><link>{BASE_URL}/</link><description>Kindleセール速報</description>' + "".join(f'<item><title>{re.sub(r"[&<>]","",a["title"])}</title><link>{BASE_URL}/{a["path"]}</link><guid>{BASE_URL}/{a["path"]}</guid><pubDate>{a.get("pub_rfc",format_datetime(now))}</pubDate><description>{re.sub(r"[&<>]","",a["lead"])}</description></item>' for a in articles[:15]) + '</channel></rss>'
open("feed.xml", "w", encoding="utf-8").write(rss)

sm = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="[http://www.sitemaps.org/schemas/sitemap/0.9](http://www.sitemaps.org/schemas/sitemap/0.9)">' + f'<url><loc>{BASE_URL}/</loc></url>' + "".join(f'<url><loc>{BASE_URL}/{a["path"]}</loc></url>' for a in articles[:60]) + '</urlset>'
open("sitemap.xml", "w", encoding="utf-8").write(sm)

print("Done:", path, "items:", len(items))
