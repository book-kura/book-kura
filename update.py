import os, json, re, random, time, urllib.request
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
  return re.split(r"[〜～―：:（(]", str(title or ""))[0].strip()

def make_svg(title, author, sec):
  bg, fg, ac = ("#FDF2F4", "#6B2138", "#BE185D") if sec == "female" else ("#FBF3E4", "#4A3222", "#B45309")
  t = re.sub(r"[&<>\"']", "", title)
  a = re.sub(r"[&<>\"']", "", author)[:14]
  ls = [t[i:i+8] for i in range(0, min(len(t), 24), 8)]
  ts = "".join(f'<tspan x="72" dy="{19 if i else 0}">{ln}</tspan>' for i, ln in enumerate(ls))
  svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="140" height="198" viewBox="0 0 140 198"><rect width="140" height="198" fill="{bg}"/><rect x="10" y="8" width="122" height="182" fill="none" stroke="{ac}" stroke-width="1.5" rx="3"/><text x="72" y="72" text-anchor="middle" font-family="serif" font-weight="bold" font-size="12" fill="{fg}">{ts}</text><text x="72" y="156" text-anchor="middle" font-family="sans-serif" font-size="9" fill="{fg}">{a}</text><text x="72" y="180" text-anchor="middle" font-family="serif" font-size="7" fill="{ac}" font-weight="bold">MANGA KURA</text></svg>'
  return "data:image/svg+xml;utf8," + quote(svg)

def fetch_real_amazon_deal(title, author, sec):
  """Amazonの実際の検索/商品HTMLからASIN・書影・実価格・無料/還元情報を取得する"""
  asin, cover, real_badge, real_deal = "", "", "", ""
  short_t = norm_title(title)
  cands = [title, short_t] if short_t and short_t != title else [title]
  headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ja-JP,ja;q=0.9"
  }
  for ct in cands:
    if asin and cover and real_deal:
      break
    try:
      q = quote(f"{ct} 1巻 Kindle")
      req = urllib.request.Request(f"{AMZ}/s?k={q}&i=digital-text", headers=headers)
      with urllib.request.urlopen(req, timeout=7) as resp:
        html = resp.read().decode("utf-8", errors="ignore")
        if not asin:
          m = re.search(r'data-asin="(B0[A-Z0-9]{8})"', html)
          if m:
            asin = m.group(1)
        if not cover:
          im = re.search(r'src="(' + P + r'm\.media-amazon\.com/images/I/[^"]+\.jpg)"', html)
          if im:
            cover = im.group(1)

        # 最初の検索結果ブロックから実価格・無料・ポイント還元を抽出
        block_m = re.search(r'data-asin="B0[A-Z0-9]{8}".*?</div>\s*</div>\s*</div>', html, re.S)
        snip = block_m.group(0) if block_m else html[:25000]
        plain = re.sub(r"<[^>]+>", " ", snip)
        plain = re.sub(r"\s+", " ", plain)

        # 0円 / 無料判定（Kindle Unlimited読み放題のみの0円と区別）
        is_ku_only = "Kindle Unlimited" in plain and "購入" not in plain and "￥0" not in plain
        if not is_ku_only and re.search(r"(￥0\b|¥0\b|0円|期間限定無料)", plain):
          real_badge = "期間限定無料"
          real_deal = "Amazon実売確認：1巻 0円（期間限定無料）"
        else:
          # 価格・割引・ポイント抽出
          pm = re.search(r"[￥¥]\s*([0-9,]+)", plain)
          pt_m = re.search(r"([0-9,]+)\s*ポイント\s*\((\d+)%\)", plain)
          off_m = re.search(r"\((\d+)%OFF\)", plain)
          parts = []
          if pm:
            parts.append(f"実売 {pm.group(1)}円")
          if off_m:
            parts.append(f"{off_m.group(1)}%OFF")
          if pt_m:
            parts.append(f"{pt_m.group(1)}pt還元({pt_m.group(2)}%)")

          if parts:
            real_deal = "Amazon実売確認：" + " / ".join(parts)
            if pm and int(pm.group(1).replace(",", "")) <= 110:
              real_badge = "99円セール"
            elif pt_m and int(pt_m.group(2)) >= 40:
              real_badge = f"{pt_m.group(2)}%還元"
            elif off_m and int(off_m.group(1)) >= 30:
              real_badge = f"{off_m.group(1)}%OFF"
            else:
              real_badge = "セール・還元"
      time.sleep(0.4)
    except Exception:
      pass

  if not cover:
    for ct in cands:
      try:
        gb = P + f"www.googleapis.com/books/v1/volumes?q={quote(ct)}&maxResults=4"
        with urllib.request.urlopen(gb, timeout=4) as resp:
          for it in json.loads(resp.read().decode()).get("items", []):
            lk = it.get("volumeInfo", {}).get("imageLinks", {})
            tb = lk.get("thumbnail") or lk.get("smallThumbnail")
            if tb:
              cover = tb.replace("http://", P).replace("&edge=curl", "")
              break
        if cover:
          break
      except Exception:
        pass

  return asin, (cover or make_svg(title, author, sec)), real_badge, real_deal

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
today_date = f"{now.year}年{now.month}月{now.day}日({['月','火','水','木','金','土','日'][now.weekday()]})"
short_date, stamp, slug, iso = f"{now.month}/{now.day}", now.strftime("%m/%d %H:%M"), now.strftime("%Y%m%d-%H%M"), now.strftime("%Y-%m-%d")

angles = [
  "【99円・大幅割引コミック】人気レーベル特別セール特集（tag: 99円セール）",
  "【高還元コミック】ポイント大還元祭・対象コミック特集（tag: 50%還元）",
  "【1巻無料・期間限定】今すぐ無料で読み始められる話題作特集（tag: 無料コミック）",
  "【全巻完結・イッキ読み】週末に一気読みしたい名作コミック特集（tag: 完結名作）"
]
themes = [
  "異世界ファンタジー・転生・スキル無双系と大人向けサスペンスを厚めに",
  "社会派ドラマ・裏社会・お仕事プロフェッショナル漫画を厚めに",
  "マンガ大賞・このマンガがすごい！上位の通好み話題作を中心に",
  "全5〜15巻程度でサクッと完結する隠れた良作・ヒューマンドラマを多めに"
]

articles = json.load(open("articles.json", encoding="utf-8")) if os.path.exists("articles.json") else []
exc = "、".join(articles[0].get("titles", [])[:35]) if articles else "なし"
prompt = open("prompt.txt", encoding="utf-8").read().replace("{today_date}", today_date).replace("{short_date}", short_date).replace("{feature_angle}", random.choice(angles)).replace("{today_theme}", random.choice(themes)).replace("{exclude_titles}", exc)

res = client.models.generate_content(model="gemini-3.8-flash", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=32768, temperature=0.95))
data = json.loads(res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
items = data.get("items", [])

for it in items:
  asin, img, r_badge, r_deal = fetch_real_amazon_deal(it["title"], it.get("author", ""), it.get("section", "male"))
  if asin:
    it["url"] = f"{AMZ}/dp/{asin}?tag={TAG}"
  else:
    q = quote(f"{norm_title(it['title'])} 1巻 Kindle")
    it["url"] = f"{AMZ}/s?k={q}&i=digital-text&tag={TAG}"
  it["image_url"] = img
  # Amazon実ページから取得できた場合は、AIの推測ではなく実売データで上書きする
  if r_badge:
    it["badge"] = r_badge
  if r_deal:
    it["deal_text"] = r_deal
  else:
    # 実売取得不可時は断定的な「無料」表記を除去してリンク先確認を促す
    it["badge"] = "価格要確認"
    it["deal_text"] = re.sub(r"無料|0円", "セール対象（最新価格はAmazonで確認）", it.get("deal_text", ""))
  it["comment"] = re.sub(r"[（(]\d+文字[）)]", "", it.get("comment", "")).strip()

def cards_html(lst):
  out = []
  for it in lst:
    t = re.sub(r'["<>]', '', it['title'])
    a = re.sub(r'["<>]', '', it.get('author', ''))
    href = it["url"]
    lbl = "Kindle商品ページへ ↗" if "/dp/" in href else "Amazonでチェック ↗"
    out.append(f'<div class="cd"><a href="{href}" target="_blank" rel="noopener noreferrer"><img src="{it["image_url"]}" data-title="{t}" alt="{t}" class="cv js-cover" loading="lazy"></a><div class="bd"><div><div class="bm"><span class="bg">{it.get("badge","セール")}</span><span class="au">{a}</span></div><h3><a href="{href}" target="_blank" rel="noopener noreferrer">{t}</a></h3><p class="dl">{it.get("deal_text","")}</p><p class="cm">{it.get("comment","")}</p></div><div class="ft"><span class="tm">確認：{stamp}</span><a href="{href}" target="_blank" rel="noopener noreferrer" class="bt">{lbl}</a></div></div></div>')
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

picks = [f"・『{norm_title(x['title'])}』" for x in items[:3]]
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
  "a": x.get("author", ""),
  "d": x.get("deal_text", ""),
  "b": x.get("badge", "セール"),
  "c": x.get("comment", ""),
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

print("Done:", path)
