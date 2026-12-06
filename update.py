import os, json, re, random
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY")
TAG = os.environ.get("AMAZON_TRACKING_ID", "skusagi8655-22")
client = genai.Client(api_key=API_KEY)

def make_cover_svg(title, author, section):
  palette = {
    "male": ("#FEF3C7", "#92400E", "#D97706"),
    "female": ("#FCE7F3", "#9D174D", "#DB2777"),
  }
  bg, fg, accent = palette.get(section, ("#F5F5F4", "#292524", "#78716C"))
  t = re.sub(r"[&<>\"']", "", title)
  a = re.sub(r"[&<>\"']", "", author)[:14]
  lines = [t[i:i+8] for i in range(0, min(len(t), 24), 8)]
  tspans = "".join(
    f'<tspan x="70" dy="{19 if i else 0}">{ln}</tspan>'
    for i, ln in enumerate(lines)
  )
  svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" width="140" height="198" viewBox="0 0 140 198">'
    f'<rect width="140" height="198" fill="{bg}"/>'
    f'<rect x="8" y="8" width="124" height="182" fill="none" stroke="{accent}" stroke-width="1.5" rx="3"/>'
    f'<rect x="0" y="0" width="7" height="198" fill="{accent}" opacity="0.3"/>'
    f'<text x="70" y="72" text-anchor="middle" font-family="sans-serif" font-weight="bold" font-size="12" fill="{fg}">{tspans}</text>'
    f'<line x1="35" y1="138" x2="105" y2="138" stroke="{accent}" stroke-width="1"/>'
    f'<text x="70" y="156" text-anchor="middle" font-family="sans-serif" font-size="9" fill="{fg}" opacity="0.85">{a}</text>'
    f'<text x="70" y="180" text-anchor="middle" font-family="sans-serif" font-size="7" fill="{accent}" font-weight="bold">MANGA KURA</text>'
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
    <div class="bg-white border border-stone-200 rounded-xl p-3.5 flex gap-3.5 shadow-sm hover:shadow transition">
      <img src="{it['image_url']}" alt="{it['title']}" class="w-20 h-28 object-cover rounded border border-stone-200 shrink-0">
      <div class="flex-1 min-w-0 flex flex-col justify-between">
        <div>
          <div class="flex items-center gap-1.5 mb-1">
            <span class="text-[11px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-800">{it.get('badge','セール')}</span>
            <span class="text-[11px] text-stone-400 truncate">{it.get('author','')}</span>
          </div>
          <h3 class="font-bold text-stone-900 text-sm sm:text-base leading-snug mb-1">{it['title']}</h3>
          <p class="text-sm font-extrabold text-rose-600 mb-1">{it.get('deal_text','')}</p>
          <p class="text-xs text-stone-600 line-clamp-2">{it.get('comment','')}</p>
        </div>
        <div class="mt-2.5 flex items-center justify-between gap-2">
          <span class="text-[11px] text-stone-400">更新時刻：{updated_stamp}</span>
          <a href="{it['url']}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center justify-center bg-amber-500 hover:bg-amber-600 text-white font-bold text-xs px-4 py-2 rounded-lg shadow-sm transition">
            Amazonでチェック ↗
          </a>
        </div>
      </div>
    </div>""")
  return "\n".join(cards)

related_html = ""
for rel in articles[:5]:
  related_html += f"""
  <a href="{rel['path'].replace('articles/', '')}" class="block bg-white border border-stone-200 rounded-lg p-3 hover:border-amber-400 transition">
    <div class="flex items-center gap-2 mb-1">
      <span class="text-[11px] font-bold px-2 py-0.5 rounded bg-stone-100 text-stone-700">{rel['tag']}</span>
      <span class="text-xs text-stone-400">{rel['date']}</span>
    </div>
    <p class="text-sm font-bold text-stone-800 line-clamp-2">{rel['title']}</p>
  </a>"""

os.makedirs("articles", exist_ok=True)
article_path = f"articles/{slug}.html"

article_html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{data['article_title']} – マンガ蔵</title>
  <script src="[https://cdn.tailwindcss.com](https://cdn.tailwindcss.com)"></script>
</head>
<body class="bg-[#FAF8F5] text-stone-800 font-sans antialiased">
  <header class="bg-white border-b border-stone-200 sticky top-0 z-30">
    <div class="max-w-3xl mx-auto px-4 h-14 flex items-center justify-between">
      <a href="../index.html" class="flex items-center gap-2 font-black text-lg text-amber-900">
        <span>📚 マンガ蔵</span>
        <span class="text-xs font-normal text-stone-500 hidden sm:inline">Kindleセール攻略まとめ</span>
      </a>
      <a href="../index.html" class="text-xs font-bold text-amber-800 bg-amber-100 px-3 py-1.5 rounded-full hover:bg-amber-200">← 特集一覧へ</a>
    </div>
  </header>

  <main class="max-w-3xl mx-auto px-4 py-6">
    <div class="flex items-center gap-2 text-xs text-stone-500 mb-2">
      <span class="bg-amber-600 text-white font-bold px-2 py-0.5 rounded">{data.get('tag','Kindleセール')}</span>
      <span>最終更新日：{today_date}</span>
    </div>

    <h1 class="text-xl sm:text-2xl font-black text-stone-900 leading-snug mb-3">{data['article_title']}</h1>
    <p class="text-xs text-stone-400 mb-4">PR：本ページはAmazonアソシエイト・プログラムによる収益を得ています。</p>

    <div class="bg-white border border-stone-200 rounded-xl p-4 mb-6 text-sm leading-relaxed text-stone-700">
      {data.get('lead_text','')}
    </div>

    <!-- 目次（きんとく風アンカーナビ） -->
    <nav class="bg-amber-50/80 border border-amber-200 rounded-xl p-4 mb-8">
      <p class="text-xs font-bold text-amber-900 mb-2">📑 この記事の目次（タップで移動）</p>
      <ul class="space-y-2 text-sm font-bold text-amber-800">
        <li><a href="#sec-male" class="hover:underline">1. 男性コミック『{data.get('male_summary','人気作品')}』など（{len(male_items)}作品）</a></li>
        <li><a href="#sec-female" class="hover:underline">2. 女性コミック『{data.get('female_summary','人気作品')}』など（{len(female_items)}作品）</a></li>
      </ul>
    </nav>

    <section id="sec-male" class="mb-10 scroll-mt-16">
      <h2 class="text-lg font-black text-stone-900 border-l-4 border-amber-500 pl-3 py-1 mb-4 bg-white rounded-r-lg shadow-sm">
        男性コミック『{data.get('male_summary','')}』など
      </h2>
      <div class="space-y-3">
        {render_cards(male_items)}
      </div>
    </section>

    <section id="sec-female" class="mb-10 scroll-mt-16">
      <h2 class="text-lg font-black text-stone-900 border-l-4 border-pink-500 pl-3 py-1 mb-4 bg-white rounded-r-lg shadow-sm">
        女性コミック『{data.get('female_summary','')}』など
      </h2>
      <div class="space-y-3">
        {render_cards(female_items)}
      </div>
    </section>

    <section class="mt-12 pt-6 border-t border-stone-200">
      <h2 class="text-base font-black text-stone-900 mb-3">🔥 あわせて読みたい新着Kindleセール特集</h2>
      <div class="space-y-2.5">
        {related_html if related_html else '<p class="text-xs text-stone-500">次回の更新で関連記事が追加されます。</p>'}
      </div>
    </section>
  </main>

  <footer class="bg-stone-900 text-stone-400 text-xs py-8 mt-12">
    <div class="max-w-3xl mx-auto px-4 text-center space-y-2">
      <p class="font-bold text-stone-200">📚 マンガ蔵 – Kindle名作・高還元セール速報</p>
      <p>※価格・ポイント還元率は予告なく変更される場合があります。最新の価格はAmazonの商品ページにてご確認ください。</p>
    </div>
  </footer>
</body>
</html>"""

with open(article_path, "w", encoding="utf-8") as f:
  f.write(article_html)

articles.insert(0, {
  "slug": slug,
  "path": article_path,
  "title": data["article_title"],
  "lead": data.get("lead_text", ""),
  "tag": data.get("tag", "Kindleセール"),
  "date": today_date,
  "count": len(items),
  "titles": [x["title"] for x in items]
})

with open("articles.json", "w", encoding="utf-8") as f:
  json.dump(articles[:60], f, ensure_ascii=False, indent=2)

print("Generated:", article_path, "Items:", len(items))
