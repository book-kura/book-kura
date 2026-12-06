import os, json, re, time, urllib.request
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

HEADERS = {
  "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
  "Accept-Language": "ja-JP,ja;q=0.9",
  "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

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

def crawl_real_kindle_deals(exclude_set):
  """
  直近15記事分の重複を除外したうえで、AmazonのKindleマンガ(2293143051)から
  高評価★3.8以上＆レビュー15件以上の「0円(期間限定無料)・99円・高還元」だけを収集する
  """
  targets = [
    (f"{AMZ}/s?i=digital-text&rh=n%3A2293143051%2Cp_36%3A0-0%2Cp_72%3A2275269051&s=popularity-rank", "free_pop", 14),
    (f"{AMZ}/s?i=digital-text&rh=n%3A2293143051%2Cp_36%3A0-0%2Cp_72%3A2275269051&s=date-desc-rank", "free_new", 10),
    (f"{AMZ}/s?i=digital-text&rh=n%3A2293143051%2Cp_36%3A100-11000%2Cp_72%3A2275269051&s=popularity-rank", "sale_99", 10),
    (f"{AMZ}/s?i=digital-text&rh=n%3A2293143051%2Cp_72%3A2275269051&k={quote('ポイント還元 1巻')}&s=popularity-rank", "point_high", 10),
  ]
  collected = []
  seen_asins = set()
  seen_titles = set()

  for url, mode, quota in targets:
    added_in_mode = 0
    try:
      req = urllib.request.Request(url, headers=HEADERS)
      with urllib.request.urlopen(req, timeout=10) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

      blocks = re.findall(r'data-asin="(B0[A-Z0-9]{8})"[^>]*data-component-type="s-search-result"(.*?)</div>\s*</div>\s*</div>\s*</div>', html, re.S)
      for asin, body in blocks:
        if added_in_mode >= quota:
          break
        if asin in seen_asins or "スポンサー" in body or "Sponsored" in body or "インディーズ" in body:
          continue

        tm = re.search(r'<h2[^>]*>.*?<span[^>]*>(.*?)</span>', body, re.S)
        if not tm:
          continue
        raw_title = re.sub(r"<[^>]+>", "", tm.group(1)).strip()
        base_t = norm_title(raw_title)
        if not base_t or base_t in exclude_set or base_t in seen_titles:
          continue

        rev_m = re.search(r'aria-label="5つ星のうち([0-9.]+)".*?aria-label="([0-9,]+)\s*件の評価"', body, re.S)
        if not rev_m:
          rev_m = re.search(r'([0-9.]+)\s*5つ星のうち.*?([0-9,]+)', re.sub(r"<[^>]+>", " ", body))
        rating = float(rev_m.group(1)) if rev_m else 0.0
        rev_cnt = int(rev_m.group(2).replace(",", "")) if rev_m else 0

        if rating < 3.8 or rev_cnt < 15:
          continue

        im = re.search(r'src="(' + P + r'm\.media-amazon\.com/images/I/[^"]+\.jpg)"', body)
        cover = im.group(1) if im else ""

        plain = re.sub(r"<[^>]+>", " ", body)
        plain = re.sub(r"\s+", " ", plain)
        clean_plain = re.sub(r"[￥¥]\s*0\s*Kindle\s*Unlimited", "", plain, flags=re.I)

        badge, deal_fact = "", ""
        if "free" in mode:
          pm_paid = re.search(r"[￥¥]\s*([1-9][0-9,]*)", clean_plain)
          if pm_paid and "期間限定無料" not in clean_plain:
            continue
          badge = "期間限定無料"
          deal_fact = f"【期間限定無料】0円配信中（★{rating} / レビュー{rev_cnt}件）"
        else:
          pm = re.search(r"[￥¥]\s*([0-9,]+)", clean_plain)
          pt_m = re.search(r"([0-9,]+)\s*ポイント\s*\((\d+)\%\)", clean_plain)
          off_m = re.search(r"\((\d+)\%OFF\)", clean_plain)
          price_val = int(pm.group(1).replace(",", "")) if pm else 9999
          pt_pct = int(pt_m.group(2)) if pt_m else 0
          off_pct = int(off_m.group(1)) if off_m else 0

          if price_val == 0:
            badge = "期間限定無料"
            deal_fact = f"【期間限定無料】0円配信中（★{rating} / レビュー{rev_cnt}件）"
          elif price_val <= 110:
            badge = f"{price_val}円セール"
            deal_fact = f"【特価{price_val}円】セール中（★{rating} / レビュー{rev_cnt}件）"
          elif pt_pct >= 40:
            badge = f"{pt_pct}%ポイント還元"
            deal_fact = f"【{pt_pct}%還元】{pm.group(1)}円購入で{pt_m.group(1)}pt還元（★{rating}）"
          elif off_pct >= 25:
            badge = f"{off_pct}%OFF"
            deal_fact = f"【{off_pct}%OFF】特価{pm.group(1)}円（★{rating} / レビュー{rev_cnt}件）"
          else:
            continue

        seen_asins.add(asin)
        seen_titles.add(base_t)
        collected.append({
          "asin": asin,
          "title": raw_title,
          "base_title": base_t,
          "cover": cover,
          "badge": badge,
          "deal_fact": deal_fact,
          "rating": rating,
          "reviews": rev_cnt
        })
        added_in_mode += 1
      # 毎日安定稼働させるためリクエスト間隔を少し長めに確保
      time.sleep(1.2)
    except Exception as e:
      print("Crawl warning:", e)

  collected.sort(key=lambda x: x["reviews"], reverse=True)
  return collected

jst = timezone(timedelta(hours=9))
now = datetime.now(jst)
w_idx = now.weekday()
today_date = f"{now.year}年{now.month}月{now.day}日({['月','火','水','木','金','土','日'][w_idx]})"
short_date, stamp, slug, iso = f"{now.month}/{now.day}", now.strftime("%m/%d %H:%M"), now.strftime("%Y%m%d-%H%M"), now.strftime("%Y-%m-%d")

daily_angles = [
  "週明けの通勤・通学に読むべき0円＆高還元コミック特集",
  "火曜更新！今すぐ無料ダウンロードできる話題の名作特集",
  "水曜の折り返しに一気読みしたい高評価セールコミック特集",
  "木曜狙い目！実質半額級ポイント還元＆無料配信コミック特集",
  "金曜夜から週末にイッキ読みしたい0円＆特価名作特集",
  "土曜の休日にじっくり浸れる高評価・期間限定無料コミック特集",
  "日曜締め切り前に確保！今週の無料＆大幅還元コミック総まとめ"
]

articles = json.load(open("articles.json", encoding="utf-8")) if os.path.exists("articles.json") else []

# 毎日運用対策①：直近15日分（最大300タイトル）を除外してネタ被りを防ぐ
exc_set = set()
for past_art in articles[:15]:
  for t in past_art.get("titles", []):
    nt = norm_title(t)
    if nt:
      exc_set.add(nt)

real_deals = crawl_real_kindle_deals(exc_set)

# 毎日運用対策②：Amazon側の一時ブロック等で4件未満しか取れなかった日は空記事を作らず安全終了
if len(real_deals) < 4:
  print(f"Skipped today: only {len(real_deals)} verified deals found.")
  raise SystemExit(0)

deals_json_str = json.dumps([
  {
    "asin": d["asin"],
    "title": d["title"],
    "badge": d["badge"],
    "deal_fact": d["deal_fact"],
    "rating": d["rating"],
    "reviews": d["reviews"]
  } for d in real_deals
], ensure_ascii=False, indent=2)

prompt = (
  open("prompt.txt", encoding="utf-8").read()
  .replace("{today_date}", today_date)
  .replace("{short_date}", short_date)
  .replace("{daily_angle}", daily_angles[w_idx])
  .replace("{verified_deals_json}", deals_json_str)
)

res = client.models.generate_content(
  model="gemini-3.8-flash",
  contents=prompt,
  config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=32768, temperature=0.6)
)
data = json.loads(res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
ai_items = data.get("items", [])

deal_map = {d["asin"]: d for d in real_deals}
items = []
for it in ai_items:
  asin = it.get("asin", "")
  real = deal_map.get(asin)
  if not real:
    continue
  sec = it.get("section") if it.get("section") in ("male", "female") else "male"
  cover = real["cover"] or make_svg(real["base_title"], it.get("author", ""), sec)
  items.append({
    "section": sec,
    "title": real["title"],
    "author": it.get("author", ""),
    "badge": real["badge"],
    "deal_text": real["deal_fact"],
    "comment": re.sub(r"[（(]\d+文字[）)]", "", it.get("comment", "")).strip(),
    "url": f"{AMZ}/dp/{asin}?tag={TAG}",
    "image_url": cover
  })

if len(items) < 4:
  print("Skipped today: AI returned too few valid items.")
  raise SystemExit(0)

def cards_html(lst):
  out = []
  for it in lst:
    t = re.sub(r'["<>]', '', it['title'])
    a = re.sub(r'["<>]', '', it.get('author', ''))
    href = it["url"]
    out.append(f'<div class="cd"><a href="{href}" target="_blank" rel="noopener noreferrer"><img src="{it["image_url"]}" data-title="{t}" alt="{t}" class="cv js-cover" loading="lazy"></a><div class="bd"><div><div class="bm"><span class="bg">{it["badge"]}</span><span class="au">{a}</span></div><h3><a href="{href}" target="_blank" rel="noopener noreferrer">{t}</a></h3><p class="dl">{it["deal_text"]}</p><p class="cm">{it["comment"]}</p></div><div class="ft"><span class="tm">実売確認：{stamp}</span><a href="{href}" target="_blank" rel="noopener noreferrer" class="bt">Kindle商品ページへ ↗</a></div></div></div>')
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

picks = [f"・『{norm_title(x['title'])}』（{x['badge']}）" for x in items[:3]]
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
