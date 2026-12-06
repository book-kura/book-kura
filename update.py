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

def fetch_manga_cover(title, author):
  """
  登録不要・503なしの2つの公式APIから日本の商業コミック書影を取得する
  1. Google Books API (intitle + author検索)
  2. 国立国会図書館サーチ (OpenSearch -> ISBN -> 書影サムネイルAPI)
  """
  # 1. Google Books API
  for q_str in [f"intitle:{title} {author}".strip(), f"{title} 1"]:
    try:
      gb = P + f"www.googleapis.com/books/v1/volumes?q={quote(q_str)}&langRestrict=ja&maxResults=5"
      with urllib.request.urlopen(gb, timeout=4) as resp:
        for it in json.loads(resp.read().decode()).get("items", []):
          vi = it.get("volumeInfo", {})
          lk = vi.get("imageLinks", {})
          tb = lk.get("thumbnail") or lk.get("smallThumbnail")
          if tb:
            return tb.replace("http://", P).replace("&edge=curl", "")
    except Exception:
      pass

  # 2. 国立国会図書館サーチ書影API（日本の商業コミックのISBNから公式表紙を取得）
  try:
    ndl_url = P + f"ndlsearch.ndl.go.jp/api/opensearch?title={quote(title)}&mediatype=books&cnt=5"
    with urllib.request.urlopen(ndl_url, timeout=4) as resp:
      xml_txt = resp.read().decode("utf-8", errors="ignore")
    isbns = re.findall(r'xsi:type="dcndl:ISBN"[^>]*>([0-9X-]{10,17})<', xml_txt)
    for raw_isbn in isbns:
      isbn13 = re.sub(r"[^0-9X]", "", raw_isbn)
      if len(isbn13) == 13:
        thumb_url = P + f"ndlsearch.ndl.go.jp/thumbnail/{isbn13}.jpg"
        req = urllib.request.Request(thumb_url, method="HEAD")
        with urllib.request.urlopen(req, timeout=3) as h_resp:
          if h_resp.status == 200 and int(h_resp.headers.get("Content-Length", "0")) > 1000:
            return thumb_url
  except Exception:
    pass

  return ""

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
w_idx = now.weekday()
today_date = f"{now.year}年{now.month}月{now.day}日({['月','火','水','木','金','土','日'][w_idx]})"
short_date, stamp, slug, iso = f"{now.month}/{now.day}", now.strftime("%m/%d %H:%M"), now.strftime("%Y%m%d-%H%M"), now.strftime("%Y-%m-%d")

# 具体的でクリックしたくなる曜日別特集カテゴリ（tag と 選書テーマを連動）
daily_plans = [
  ("完結名作", "【全10巻以内で完結】休日に一気読みできる濃厚ストーリー漫画20選", "全3〜10巻程度で綺麗に完結している完成度の高い名作コミックを中心に選定"),
  ("アニメ化話題作", "【アニメ・実写化で話題沸騰】原作コミック今すぐ読むべき20選", "アニメ化・ドラマ化・映画化されて原作人気が急上昇している話題作を中心に選定"),
  ("異世界・転生", "【異世界・転生・スキル無双】爽快ファンタジー＆令嬢コミック20選", "異世界転生・追放ざまぁ・悪役令嬢・チート能力系の人気作を中心に選定"),
  ("50%還元対象", "【まとめ買い狙い目】Kindle高還元・長編人気シリーズ20選", "10巻以上続く人気長編やポイント還元キャンペーン常連の講談社・集英社・小学館・KADOKAWA作品を中心に選定"),
  ("サスペンス・裏社会", "【ページをめくる手が止まらない】本格サスペンス・頭脳戦・裏社会漫画20選", "ミステリー・デスゲーム・医療・法廷・裏社会ドラマなど大人向けの骨太作品を中心に選定"),
  ("ラブコメ・恋愛", "【胸キュン＆尊さ爆発】今一番推せる王道ラブコメ・溺愛恋愛漫画20選", "少年誌の王道ラブコメと少女・女性誌の溺愛・オフィスラブ・ファンタジー恋愛をバランスよく選定"),
  ("マンガ賞受賞作", "【ハズレなし保証】マンガ大賞・このマンガがすごい！上位の傑作20選", "主要マンガ賞の受賞作・ノミネート作など、批評家と読者の双方から絶賛された名作を中心に選定")
]

tag_name, daily_title, daily_theme = daily_plans[w_idx]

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
  .replace("{short_date}", short_date)
  .replace("{tag_name}", tag_name)
  .replace("{daily_title}", daily_title)
  .replace("{daily_theme}", daily_theme)
  .replace("{exclude_titles}", exc_str)
)

try:
  res = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=prompt,
    config=types.GenerateContentConfig(
      response_mime_type="application/json",
      temperature=0.75,
      max_output_tokens=32768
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
  cover = fetch_manga_cover(base_t, author) or make_svg(base_t, author, sec)
  q_amz = quote(f"{base_t} 1巻 Kindle")
  badge = re.sub(r"無料|0円", tag_name, it.get("badge", tag_name))
  deal_text = re.sub(r"(\d+巻)?無料|0円で配信中", "Kindleまとめ買い・ポイント還元対象（最新価格はAmazonでチェック）", it.get("deal_text", ""))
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
st, sl = re.sub(r'["<>]', '', data.get('article_title', daily_title)), re.sub(r'["<>]', '', data.get('lead_text', ''))

html = open("template.html", encoding="utf-8").read().replace("{{TITLE}}", st).replace("{{LEAD}}", sl).replace("{{URL}}", full_url).replace("{{TAG}}", tag_name).replace("{{DATE}}", today_date).replace("{{MALE_SUM}}", data.get("male_summary", "")).replace("{{FEMALE_SUM}}", data.get("female_summary", "")).replace("{{MALE_CNT}}", str(len(males))).replace("{{FEMALE_CNT}}", str(len(females))).replace("{{MALE_CARDS}}", cards_html(males)).replace("{{FEMALE_CARDS}}", cards_html(females)).replace("{{RELATED}}", rel_html)
open(path, "w", encoding="utf-8").write(html)

picks = [f"・『{it['title']}』（{it['badge']}）" for it in items[:3]]
x_body = (
  f"☕️【Kindleコミック特集】\n"
  f"{st}\n\n"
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
  "title": st,
  "lead": sl,
  "tag": tag_name,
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
