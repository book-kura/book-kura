import os, json, re, random, time
import urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.parse import quote
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY")
TAG = os.environ.get("AMAZON_TRACKING_ID", "skusagi8655-22") or "skusagi8655-22"
BASE_URL = "https://book-kura.github.io/book-kura"
client = genai.Client(api_key=API_KEY)

def isbn13_to_10(isbn13):
  s = re.sub(r"[^0-9]", "", str(isbn13))
  if len(s) == 10:
    return s
  if len(s) != 13 or not s.startswith("978"):
    return ""
  core = s[3:12]
  total = sum((10 - i) * int(d) for i, d in enumerate(core))
  rem = 11 - (total % 11)
  check = "0" if rem == 11 else ("X" if rem == 10 else str(rem))
  return core + check

def make_cover_svg(title, author, section):
  palette = {
    "male": ("#FBF3E4", "#4A3222", "#B45309"),
    "female": ("#FDF2F4", "#6B2138", "#BE185D"),
  }
  bg, fg, accent = palette.get(section, ("#F5EFE6", "#3E2723", "#795548"))
  t = re.sub(r"[&<>\"']", "", title)
  a = re.sub(r"[&<>\"']", "", author)[:14]
  lines = [t[i:i+8] for i in range(0, min(len(t), 24), 8)]
  tspans = "".join(
    f'<tspan x="72" dy="{19 if i else 0}">{ln}</tspan>'
    for i, ln in enumerate(lines)
  )
  svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" width="140" height="198" viewBox="0 0 140 198">'
    f'<rect width="140" height="198" fill="{bg}"/>'
    f'<rect x="10" y="8" width="122" height="182" fill="none" stroke="{accent}" stroke-width="1.5" rx="3"/>'
    f'<rect x="0" y="0" width="8" height="198" fill="{accent}" opacity="0.35"/>'
    f'<text x="72" y="72" text-anchor="middle" font-family="serif" font-weight="bold" font-size="12" fill="{fg}">{tspans}</text>'
    f'<line x1="38" y1="138" x2="106" y2="138" stroke="{accent}" stroke-width="1" opacity="0.6"/>'
    f'<text x="72" y="156" text-anchor="middle" font-family="sans-serif" font-size="9" fill="{fg}" opacity="0.85">{a}</text>'
    f'<text x="72" y="180" text-anchor="middle" font-family="serif" font-size="7" fill="{accent}" font-weight="bold">MANGA KURA</text>'
    f'</svg>'
  )
  return "data:image/svg+xml;utf8," + quote(svg)

def fetch_openbd_cover(isbn):
  try:
    url = f"https://api.openbd.jp/v1/get?isbn={isbn}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=4) as resp:
      arr = json.loads(resp.read().decode("utf-8"))
      if arr and arr[0]:
        cover = arr[0].get("summary", {}).get("cover", "")
        if cover and cover.startswith("http"):
          return cover.replace("http://", "https://")
  except Exception:
    pass
  return ""

def lookup_book_meta(title, author, section):
  """実在するISBN-10（Amazon商品直リンク用）と表紙画像URLを同時取得"""
  found_isbn10 = ""
  found_cover = ""
  isbns_raw = []

  for raw_q in [f"{title} 1", title]:
    try:
      q = quote(raw_q)
      url = f"https://www.googleapis.com/books/v1/volumes?q={q}&maxResults=5"
      req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
      with urllib.request.urlopen(req, timeout=5) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        for item in res_data.get("items", []):
          vol = item.get("volumeInfo", {})
          vol_title = vol.get("title", "")
          # タイトルが部分一致する書籍を優先
          if title[:4] not in vol_title and vol_title[:4] not in title:
            continue
          for ident in vol.get("industryIdentifiers", []):
            val = ident.get("identifier", "")
            if len(val) in (10, 13):
              isbns_raw.append(val)
              if not found_isbn10:
                c10 = isbn13_to_10(val)
                if c10:
                  found_isbn10 = c10
          if not found_cover:
            links = vol.get("imageLinks", {})
            thumb = links.get("thumbnail") or links.get("smallThumbnail")
            if thumb:
              found_cover = thumb.replace("http://", "https://")
          if found_isbn10 and found_cover:
            break
      time.sleep(0.12)
      if found_isbn10 and found_cover:
        break
    except Exception:
      pass

  if not found_cover and isbns_raw:
    for raw_isbn in isbns_raw[:2]:
      ob = fetch_openbd_cover(raw_isbn)
      if ob:
        found_cover = ob
        break

  if not found_cover:
    found_cover = make_cover_svg(title, author, section)

  return found_isbn10, found_cover

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
weekdays = ["月", "火", "水", "木", "金", "土", "日"]
today_date = f"{now.year}年{now.month}月{now.day}日({weekdays[now.weekday()]})"
short_date = f"{now.month}/{now.day}"
updated_stamp = now.strftime("%m/%d %H:%M")
slug = now.strftime("%Y%m%d-%H%M")
iso_date = now.strftime("%Y-%m-%d")

angles = [
  "【99円（最大87%OFF）コミック】人気レーベル特別セール特集（tag: 99円セール）",
  "【実質半額・50%以上還元】ポイント大還元祭・対象コミック特集（tag: 50%還元）",
  "【1〜3巻無料・期間限定】今すぐ無料で読み始められる話題作特集（tag: 無料コミック）",
  "【全巻完結・イッキ読み】週末に一気読みしたい名作コミック特集（tag: 完結名作）"
]
themes = [
  "異世界ファンタジー・転生・スキル無双系と大人向けサスペンスを厚めに",
  "社会派ドラマ・裏社会・お仕事プロフェッショナル漫画を厚めに",
  "マンガ大賞・このマンガがすごい！上位の通好み話題作を中心に",
  "全5〜15巻程度でサクッと完結する隠れた良作・ヒューマンドラマを多めに"
]

feature_angle = random.choice(angles)
today_theme = random.choice(themes)

articles = []
if os.path.exists("articles.json"):
  try:
    with open("articles.json", "r", encoding="utf-8") as f:
      articles = json.load(f)
  except Exception:
    articles = []

exclude_titles = "、".join(articles[0].get("titles", [])[:35]) if articles else "なし"

with open("prompt.txt", "r", encoding="utf-8") as f:
  prompt = (
    f.read()
    .replace("{today_date}", today_date)
    .replace("{short_date}", short_date)
    .replace("{feature_angle}", feature_angle)
    .replace("{today_theme}", today_theme)
    .replace("{exclude_titles}", exclude_titles)
  )

cfg = types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=32768, temperature=0.95)
res = client.models.generate_content(model="gemini-3.8-flash", contents=prompt, config=cfg)

txt = res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
data = json.loads(txt)
items = data.get("items", [])
if not items:
  raise ValueError("Empty")

direct_count = 0
for it in items:
  isbn10, img_url = lookup_book_meta(it["title"], it.get("author", ""), it.get("section", "male"))
  if isbn10:
    it["url"] = f"[https://www.amazon.co.jp/dp/](https://www.amazon.co.jp/dp/){isbn10}?tag={TAG}"
    direct_count += 1
  else:
    raw_q = it.get("search_query") or f"{it['title']} 1巻 Kindle"
    it["url"] = f"[https://www.amazon.co.jp/s?k=](https://www.amazon.co.jp/s?k=){quote(raw_q)}&i=digital-text&tag={TAG}"
  it["image_url"] = img_url
  it["comment"] = re.sub(r"[（(]\d+文字[）)]", "", it.get("comment", "")).strip()

print(f"Direct /dp/ links generated: {direct_count} / {len(items)}")

male_items = [x for x in items if x.get("section") == "male"]
female_items = [x for x in items if x.get("section") == "female"]

def render_cards(item_list):
  cards = []
  for it in item_list:
    safe_t = re.sub(r'["<>]', '', it['title'])
    safe_a = re.sub(r'["<>]', '', it.get('author', ''))
    is_direct = "/dp/" in it["url"]
    btn_label = "Amazon商品ページへ ↗" if is_direct else "Amazonでチェック ↗"
    cards.append(f"""
    <div class="book-card">
      <a href="{it['url']}" target="_blank" rel="noopener noreferrer">
        <img src="{it['image_url']}" data-title="{safe_t}" data-author="{safe_a}" alt="{safe_t}" class="book-cover js-cover" loading="lazy">
      </a>
      <div class="book-body">
        <div>
          <div class="book-meta">
            <span class="book-badge">{it.get('badge','セール')}</span>
            <span class="book-author">{safe_a}</span>
          </div>
          <h3 class="book-title"><a href="{it['url']}" target="_blank" rel="noopener noreferrer">{safe_t}</a></h3>
          <p class="book-deal">{it.get('deal_text','')}</p>
          <p class="book-comment">{it.get('comment','')}</p>
        </div>
        <div class="book-foot">
          <span class="book-time">確認：{updated_stamp}</span>
          <a href="{it['url']}" target="_blank" rel="noopener noreferrer" class="amz-btn">{btn_label}</a>
        </div>
      </div>
    </div>""")
  return "\n".join(cards)

related_html = ""
for rel in articles[:5]:
  related_html += f"""
  <a href="{rel['path'].replace('articles/', '')}" class="rel-card">
    <div class="rel-meta">
      <span class="rel-tag">{rel['tag']}</span>
      <span class="rel-date">{rel['date']}</span>
    </div>
    <p class="rel-title">{rel['title']}</p>
  </a>"""

os.makedirs("articles", exist_ok=True)
article_path = f"articles/{slug}.html"
full_article_url = f"{BASE_URL}/{article_path}"
safe_title = re.sub(r'["<>]', '', data['article_title'])
safe_lead = re.sub(r'["<>]', '', data.get('lead_text', ''))

article_html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{safe_title} – マンガ蔵</title>
  <meta name="description" content="{safe_lead}">
  <meta property="og:title" content="{safe_title}">
  <meta property="og:description" content="{safe_lead}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{full_article_url}">
  <meta property="og:image" content="{BASE_URL}/banner.jpg">
  <meta name="twitter:card" content="summary_large_image">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Hiragino Kaku Gothic ProN", "Yu Gothic", "Meiryo", sans-serif;
      background-color: #FAF6F0;
      color: #3E2723;
      line-height: 1.6;
    }}
    a {{ color: inherit; text-decoration: none; }}
    img {{ max-width: 100%; display: block; }}

    .site-header {{
      background: rgba(250, 246, 240, 0.95);
      border-bottom: 1px solid #E6DCD0;
      position: sticky;
      top: 0;
      z-index: 30;
    }}
    .header-inner {{
      max-width: 780px;
      margin: 0 auto;
      padding: 0 16px;
      height: 54px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 800;
      font-size: 17px;
      color: #3E2723;
    }}
    .brand-icon {{
      width: 28px;
      height: 28px;
      border-radius: 50%;
      background: #4A3222;
      color: #FAF6F0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 13px;
    }}
    .back-btn {{
      font-size: 12px;
      font-weight: bold;
      color: #4A3222;
      background: #EFE6D8;
      padding: 6px 14px;
      border-radius: 999px;
    }}

    .container {{
      max-width: 780px;
      margin: 0 auto;
      padding: 20px 16px 48px;
    }}
    .mini-banner {{
      border-radius: 12px;
      overflow: hidden;
      border: 1px solid #E6DCD0;
      margin-bottom: 18px;
    }}
    .mini-banner img {{
      width: 100%;
      height: 120px;
      object-fit: cover;
    }}
    .meta-row {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      color: #795548;
      margin-bottom: 8px;
    }}
    .tag-pill {{
      background: #4A3222;
      color: #FAF6F0;
      font-weight: bold;
      padding: 2px 10px;
      border-radius: 999px;
    }}
    .art-title {{
      margin: 0 0 8px;
      font-size: 21px;
      font-weight: 800;
      line-height: 1.4;
      color: #3E2723;
    }}
    .pr-note {{
      font-size: 11px;
      color: #8D6E63;
      margin: 0 0 14px;
    }}
    .lead-box {{
      background: #FFFFFF;
      border: 1px solid #E6DCD0;
      border-radius: 14px;
      padding: 14px 16px;
      font-size: 14px;
      color: #5D4037;
      margin-bottom: 20px;
    }}
    .toc-box {{
      background: #F5EFE6;
      border: 1px solid #DFD3C3;
      border-radius: 14px;
      padding: 14px 16px;
      margin-bottom: 28px;
    }}
    .toc-head {{
      margin: 0 0 8px;
      font-size: 12px;
      font-weight: bold;
      color: #4A3222;
    }}
    .toc-list {{
      margin: 0;
      padding-left: 18px;
      font-size: 13px;
      font-weight: bold;
      color: #5D4037;
    }}
    .toc-list li {{ margin-bottom: 6px; }}
    .toc-list a:hover {{ text-decoration: underline; }}

    .sec-block {{ margin-bottom: 36px; }}
    .sec-h2 {{
      font-size: 17px;
      font-weight: 800;
      background: #FFFFFF;
      padding: 8px 12px;
      border-radius: 0 10px 10px 0;
      margin: 0 0 14px;
      box-shadow: 0 1px 4px rgba(0,0,0,0.04);
    }}
    .sec-male {{ border-left: 4px solid #B45309; }}
    .sec-female {{ border-left: 4px solid #BE185D; }}

    .card-stack {{
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .book-card {{
      background: #FFFFFF;
      border: 1px solid #E6DCD0;
      border-radius: 14px;
      padding: 14px;
      display: flex;
      gap: 14px;
      box-shadow: 0 2px 6px rgba(62, 39, 35, 0.04);
    }}
    .book-cover {{
      width: 80px;
      height: 112px;
      object-fit: cover;
      border-radius: 8px;
      border: 1px solid #E6DCD0;
      background: #FAF6F0;
      flex-shrink: 0;
    }}
    .book-body {{
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}
    .book-meta {{
      display: flex;
      align-items: center;
      gap: 6px;
      margin-bottom: 4px;
    }}
    .book-badge {{
      font-size: 11px;
      font-weight: bold;
      padding: 2px 8px;
      border-radius: 999px;
      background: #EFE6D8;
      color: #4A3222;
    }}
    .book-author {{
      font-size: 11px;
      color: #8D6E63;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .book-title {{
      margin: 0 0 4px;
      font-size: 15px;
      font-weight: 800;
      color: #3E2723;
      line-height: 1.35;
    }}
    .book-deal {{
      margin: 0 0 4px;
      font-size: 14px;
      font-weight: 900;
      color: #B71C1C;
    }}
    .book-comment {{
      margin: 0;
      font-size: 12px;
      color: #6D4C41;
      line-height: 1.5;
    }}
    .book-foot {{
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px solid #F5EFE6;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }}
    .book-time {{
      font-size: 11px;
      color: #A1887F;
    }}
    .amz-btn {{
      background: #4A3222;
      color: #FAF6F0;
      font-size: 12px;
      font-weight: bold;
      padding: 7px 14px;
      border-radius: 999px;
      white-space: nowrap;
    }}

    .rel-sec {{
      margin-top: 40px;
      padding-top: 20px;
      border-top: 1px solid #E6DCD0;
    }}
    .rel-h2 {{
      font-size: 15px;
      font-weight: 800;
      margin: 0 0 12px;
    }}
    .rel-card {{
      display: block;
      background: #FFFFFF;
      border: 1px solid #E6DCD0;
      border-radius: 12px;
      padding: 12px;
      margin-bottom: 10px;
    }}
    .rel-meta {{
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 4px;
    }}
    .rel-tag {{
      font-size: 11px;
      font-weight: bold;
      padding: 2px 8px;
      border-radius: 999px;
      background: #F5EFE6;
      color: #5D4037;
    }}
    .rel-date {{ font-size: 11px; color: #8D6E63; }}
    .rel-title {{ margin: 0; font-size: 13px; font-weight: bold; color: #3E2723; }}

    .site-footer {{
      background: #3E2723;
      color: #D7CCC8;
      text-align: center;
      padding: 28px 16px;
      font-size: 12px;
      margin-top: 40px;
    }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="header-inner">
      <a href="../index.html" class="brand">
        <span class="brand-icon">☕</span>
        <span>マンガ蔵</span>
      </a>
      <a href="../index.html" class="back-btn">← 特集一覧へ</a>
    </div>
  </header>

  <main class="container">
    <div class="mini-banner">
      <a href="../index.html"><img src="../banner.jpg" alt="マンガ蔵バナー"></a>
    </div>

    <div class="meta-row">
      <span class="tag-pill">{data.get('tag','Kindleセール')}</span>
      <span>最終更新：{today_date}</span>
    </div>

    <h1 class="art-title">{data['article_title']}</h1>
    <p class="pr-note">PR：本ページはAmazonアソシエイト・プログラムによる収益を得ています。</p>

    <div class="lead-box">{data.get('lead_text','')}</div>

    <nav class="toc-box">
      <p class="toc-head">📑 本日の特集目次（タップで移動）</p>
      <ul class="toc-list">
        <li><a href="#sec-male">1. 男性コミック『{data.get('male_summary','人気作品')}』など（{len(male_items)}作品）</a></li>
        <li><a href="#sec-female">2. 女性コミック『{data.get('female_summary','人気作品')}』など（{len(female_items)}作品）</a></li>
      </ul>
    </nav>

    <section id="sec-male" class="sec-block">
      <h2 class="sec-h2 sec-male">男性コミック『{data.get('male_summary','')}』など</h2>
      <div class="card-stack">{render_cards(male_items)}</div>
    </section>

    <section id="sec-female" class="sec-block">
      <h2 class="sec-h2 sec-female">女性コミック『{data.get('female_summary','')}』など</h2>
      <div class="card-stack">{render_cards(female_items)}</div>
    </section>

    <section class="rel-sec">
      <h2 class="rel-h2">☕ あわせて読みたい新着Kindleセール特集</h2>
      {related_html if related_html else '<p style="font-size:12px;color:#8D6E63;">次回の更新で関連記事が追加されます。</p>'}
    </section>
  </main>

  <footer class="site-footer">
    <p style="font-weight:bold;color:#FAF6F0;margin:0 0 6px;">☕ マンガ蔵 – Kindle名作・高還元セール速報</p>
    <p style="color:#A1887F;margin:0;">※価格・ポイント還元率は予告なく変更される場合があります。最新の価格はAmazonの商品ページにてご確認ください。</p>
  </footer>

  <script>
    document.addEventListener("DOMContentLoaded", async () => {{
      const imgs = Array.from(document.querySelectorAll("img.js-cover"));
      for (const img of imgs) {{
        if (img.src && img.src.startsWith("http")) continue;
        const title = img.dataset.title || "";
        if (!title) continue;
        try {{
          const q = encodeURIComponent(title + " コミック");
          const res = await fetch(`[https://www.googleapis.com/books/v1/volumes?q=$](https://www.googleapis.com/books/v1/volumes?q=$){{q}}&maxResults=3`);
          if (res.ok) {{
            const json = await res.json();
            const items = json.items || [];
            let foundUrl = "";
            let isbn = "";
            for (const it of items) {{
              const vol = it.volumeInfo || {{}};
              const links = vol.imageLinks || {{}};
              if (links.thumbnail || links.smallThumbnail) {{
                foundUrl = (links.thumbnail || links.smallThumbnail).replace("http://", "https://");
                break;
              }}
              const ids = vol.industryIdentifiers || [];
              const hit = ids.find(x => x.identifier && (x.identifier.length === 10 || x.identifier.length === 13));
              if (hit && !isbn) isbn = hit.identifier;
            }}
            if (!foundUrl && isbn) {{
              const obRes = await fetch(`[https://api.openbd.jp/v1/get?isbn=$](https://api.openbd.jp/v1/get?isbn=$){{isbn}}`);
              if (obRes.ok) {{
                const obJson = await obRes.json();
                if (obJson && obJson[0] && obJson[0].summary && obJson[0].summary.cover) {{
                  foundUrl = obJson[0].summary.cover.replace("http://", "https://");
                }}
              }}
            }}
            if (foundUrl) {{
              img.src = foundUrl;
            }}
          }}
        }} catch (e) {{}}
        await new Promise(r => setTimeout(r, 120));
      }}
    }});
  </script>
</body>
</html>"""

with open(article_path, "w", encoding="utf-8") as f:
  f.write(article_html)

picks = [x["title"] for x in items[:4]]
x_post_body = (
  f"☕️【Kindleセール速報】{data['article_title']}\n\n"
  f"本日のピックアップ注目作📚\n"
  + "\n".join(f"・『{t}』" for t in picks) +
  f"\nほか厳選{len(items)}作品を男女コミック別に整理しました！\n\n"
  f"▼ 対象巻数・セール一覧はこちら\n{full_article_url}\n"
  f"#Kindleセール #漫画好きと繋がりたい"
)
with open("x_post.txt", "w", encoding="utf-8") as f:
  f.write(x_post_body)

articles.insert(0, {
  "slug": slug,
  "path": article_path,
  "title": data["article_title"],
  "lead": data.get("lead_text", ""),
  "tag": data.get("tag", "Kindleセール"),
  "date": today_date,
  "iso_date": iso_date,
  "pub_rfc": format_datetime(now),
  "count": len(items),
  "titles": [x["title"] for x in items],
  "x_post": x_post_body
})

with open("articles.json", "w", encoding="utf-8") as f:
  json.dump(articles[:60], f, ensure_ascii=False, indent=2)

rss_items = []
for a in articles[:15]:
  esc_t = re.sub(r"[&<>]", "", a["title"])
  esc_d = re.sub(r"[&<>]", "", a["lead"])
  link = f"{BASE_URL}/{a['path']}"
  pub = a.get("pub_rfc", format_datetime(now))
  rss_items.append(
    f"  <item>\n"
    f"    <title>{esc_t}</title>\n"
    f"    <link>{link}</link>\n"
    f"    <guid>{link}</guid>\n"
    f"    <pubDate>{pub}</pubDate>\n"
    f"    <description>{esc_d}</description>\n"
    f"  </item>"
  )

rss_xml = (
  f'<?xml version="1.0" encoding="UTF-8"?>\n'
  f'<rss version="2.0">\n'
  f'<channel>\n'
  f'  <title>マンガ蔵 – Kindle名作・高還元セール速報</title>\n'
  f'  <link>{BASE_URL}/</link>\n'
  f'  <description>Kindleの99円・50%還元・無料コミックを毎日厳選して紹介するブックカフェ</description>\n'
  + "\n".join(rss_items) +
  f'\n</channel>\n</rss>'
)
with open("feed.xml", "w", encoding="utf-8") as f:
  f.write(rss_xml)

sm_urls = [f"  <url><loc>{BASE_URL}/</loc><lastmod>{iso_date}</lastmod></url>"]
for a in articles[:60]:
  d = a.get("iso_date", iso_date)
  sm_urls.append(f"  <url><loc>{BASE_URL}/{a['path']}</loc><lastmod>{d}</lastmod></url>")

sitemap_xml = (
  '<?xml version="1.0" encoding="UTF-8"?>\n'
  '<urlset xmlns="[http://www.sitemaps.org/schemas/sitemap/0.9](http://www.sitemaps.org/schemas/sitemap/0.9)">\n'
  + "\n".join(sm_urls) +
  '\n</urlset>'
)
with open("sitemap.xml", "w", encoding="utf-8") as f:
  f.write(sitemap_xml)

print("Generated:", article_path, "Direct /dp/ links:", direct_count)
