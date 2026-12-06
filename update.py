import os, json, re, random
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.parse import quote
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY")
TAG = os.environ.get("AMAZON_TRACKING_ID", "skusagi8655-22")
BASE_URL = "https://book-kura.github.io/book-kura"
client = genai.Client(api_key=API_KEY)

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

for it in items:
  q = quote(it.get("search_query", it["title"]))
  it["url"] = "[https://www.amazon.co.jp/s?k=](https://www.amazon.co.jp/s?k=)" + q + "&i=digital-text&tag=" + TAG
  it["image_url"] = make_cover_svg(it["title"], it.get("author", ""), it.get("section", "male"))

male_items = [x for x in items if x.get("section") == "male"]
female_items = [x for x in items if x.get("section") == "female"]

def render_cards(item_list):
  cards = []
  for it in item_list:
    cards.append(f"""
    <div class="bg-white border border-[#E6DCD0] rounded-2xl p-4 flex gap-3.5 shadow-sm hover:shadow-md hover:border-[#BCAAA4] transition">
      <img src="{it['image_url']}" alt="{it['title']}" class="w-20 h-28 object-cover rounded-lg border border-[#E6DCD0] shadow-sm shrink-0">
      <div class="flex-1 min-w-0 flex flex-col justify-between">
        <div>
          <div class="flex items-center gap-1.5 mb-1">
            <span class="text-[11px] font-bold px-2 py-0.5 rounded-full bg-[#EFE6D8] text-[#4A3222]">{it.get('badge','セール')}</span>
            <span class="text-[11px] text-[#8D6E63] truncate">{it.get('author','')}</span>
          </div>
          <h3 class="font-serif-jp font-extrabold text-[#3E2723] text-sm sm:text-base leading-snug mb-1">{it['title']}</h3>
          <p class="text-sm font-black text-[#B71C1C] mb-1">{it.get('deal_text','')}</p>
          <p class="text-xs text-[#6D4C41] line-clamp-2 leading-relaxed">{it.get('comment','')}</p>
        </div>
        <div class="mt-3 pt-2 border-t border-[#F5EFE6] flex items-center justify-between gap-2">
          <span class="text-[11px] text-[#A1887F]">確認：{updated_stamp}</span>
          <a href="{it['url']}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center justify-center bg-[#4A3222] hover:bg-[#3E2723] text-[#FAF6F0] font-bold text-xs px-4 py-2 rounded-full shadow-sm transition">
            Amazonでチェック ↗
          </a>
        </div>
      </div>
    </div>""")
  return "\n".join(cards)

related_html = ""
for rel in articles[:5]:
  related_html += f"""
  <a href="{rel['path'].replace('articles/', '')}" class="block bg-white border border-[#E6DCD0] rounded-xl p-3.5 hover:border-[#8D6E63] transition">
    <div class="flex items-center gap-2 mb-1">
      <span class="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#F5EFE6] text-[#5D4037]">{rel['tag']}</span>
      <span class="text-xs text-[#8D6E63]">{rel['date']}</span>
    </div>
    <p class="font-serif-jp text-sm font-bold text-[#3E2723] line-clamp-2">{rel['title']}</p>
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
  <script src="[https://cdn.tailwindcss.com](https://cdn.tailwindcss.com)"></script>
  <link rel="preconnect" href="[https://fonts.googleapis.com](https://fonts.googleapis.com)">
  <link rel="preconnect" href="[https://fonts.gstatic.com](https://fonts.gstatic.com)" crossorigin>
  <link href="[https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@600;800&family=Zen+Kaku+Gothic+New:wght@400;500;700;900&display=swap](https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@600;800&family=Zen+Kaku+Gothic+New:wght@400;500;700;900&display=swap)" rel="stylesheet">
  <style>
    body {{
      font-family: 'Zen Kaku Gothic New', sans-serif;
      background-color: #FAF6F0;
      color: #3E2723;
    }}
    .font-serif-jp {{
      font-family: 'Shippori Mincho', serif;
    }}
  </style>
</head>
<body class="antialiased">
  <header class="bg-[#FAF6F0]/90 backdrop-blur-md border-b border-[#E6DCD0] sticky top-0 z-30">
    <div class="max-w-3xl mx-auto px-4 h-14 flex items-center justify-between">
      <a href="../index.html" class="flex items-center gap-2">
        <span class="w-7 h-7 rounded-full bg-[#4A3222] text-[#FAF6F0] flex items-center justify-center text-xs">☕</span>
        <span class="font-serif-jp font-extrabold text-lg text-[#3E2723]">マンガ蔵</span>
      </a>
      <a href="../index.html" class="text-xs font-bold text-[#4A3222] bg-[#EFE6D8] px-3.5 py-1.5 rounded-full hover:bg-[#E6DCD0] transition">← 特集一覧へ</a>
    </div>
  </header>

  <main class="max-w-3xl mx-auto px-4 py-6">
    <div class="mb-5 rounded-xl overflow-hidden border border-[#E6DCD0] shadow-sm">
      <a href="../index.html"><img src="../banner.jpg" alt="マンガ蔵バナー" class="w-full h-24 sm:h-32 object-cover"></a>
    </div>

    <div class="flex items-center gap-2 text-xs text-[#795548] mb-2">
      <span class="bg-[#4A3222] text-[#FAF6F0] font-bold px-2.5 py-0.5 rounded-full">{data.get('tag','Kindleセール')}</span>
      <span>最終更新：{today_date}</span>
    </div>

    <h1 class="font-serif-jp text-xl sm:text-2xl font-extrabold text-[#3E2723] leading-snug mb-2">{data['article_title']}</h1>
    <p class="text-[11px] text-[#8D6E63] mb-4">PR：本ページはAmazonアソシエイト・プログラムによる収益を得ています。</p>

    <div class="bg-white border border-[#E6DCD0] rounded-2xl p-4 mb-6 text-sm leading-relaxed text-[#5D4037] shadow-sm">
      {data.get('lead_text','')}
    </div>

    <nav class="bg-[#F5EFE6] border border-[#DFD3C3] rounded-2xl p-4 mb-8">
      <p class="text-xs font-bold text-[#4A3222] mb-2">📑 本日の特集目次（タップで移動）</p>
      <ul class="space-y-2 text-sm font-bold text-[#5D4037]">
        <li><a href="#sec-male" class="hover:text-[#3E2723] hover:underline">1. 男性コミック『{data.get('male_summary','人気作品')}』など（{len(male_items)}作品）</a></li>
        <li><a href="#sec-female" class="hover:text-[#3E2723] hover:underline">2. 女性コミック『{data.get('female_summary','人気作品')}』など（{len(female_items)}作品）</a></li>
      </ul>
    </nav>

    <section id="sec-male" class="mb-10 scroll-mt-16">
      <h2 class="font-serif-jp text-lg font-extrabold text-[#3E2723] border-l-4 border-[#B45309] pl-3 py-1.5 mb-4 bg-white rounded-r-xl shadow-sm">
        男性コミック『{data.get('male_summary','')}』など
      </h2>
      <div class="space-y-3">
        {render_cards(male_items)}
      </div>
    </section>

    <section id="sec-female" class="mb-10 scroll-mt-16">
      <h2 class="font-serif-jp text-lg font-extrabold text-[#3E2723] border-l-4 border-[#BE185D] pl-3 py-1.5 mb-4 bg-white rounded-r-xl shadow-sm">
        女性コミック『{data.get('female_summary','')}』など
      </h2>
      <div class="space-y-3">
        {render_cards(female_items)}
      </div>
    </section>

    <section class="mt-12 pt-6 border-t border-[#E6DCD0]">
      <h2 class="font-serif-jp text-base font-extrabold text-[#3E2723] mb-3">☕ あわせて読みたい新着Kindleセール特集</h2>
      <div class="space-y-2.5">
        {related_html if related_html else '<p class="text-xs text-[#8D6E63]">次回の更新で関連記事が追加されます。</p>'}
      </div>
    </section>
  </main>

  <footer class="bg-[#3E2723] text-[#D7CCC8] text-xs py-8 mt-12">
    <div class="max-w-3xl mx-auto px-4 text-center space-y-2">
      <p class="font-serif-jp font-bold text-[#FAF6F0]">☕ マンガ蔵 – Kindle名作・高還元セール速報</p>
      <p class="text-[#A1887F]">※価格・ポイント還元率は予告なく変更される場合があります。最新の価格はAmazonの商品ページにてご確認ください。</p>
    </div>
  </footer>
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

print("Generated:", article_path, "RSS & Sitemap updated. Items:", len(items))
