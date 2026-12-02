"""追劇日曆計算機：改完 dramas.json 或頁面文字後跑一次。
1. 三語頁「目前收錄的劇」清單（爬蟲不跑 JS 也讀得到）
2. FAQ 的 JSON-LD（從頁面 .dc-faq 逐字抓，保證一致）
3. 標題字型的 &text= 子集（只載用到的字）
4. story 首頁「追劇日曆」區的劇清單（播出中、即將開播的前 4 部）
5. 清單上的大結局日（由 _tools/summary.js 用 calendar.js 同一套算法算，需要 node）
6. 三語頁的「本頁更新日」與 WebApplication JSON-LD（dateModified 跟著 dramas.json 的 updated）
7. sitemap.xml 裡三語頁的 lastmod（同 dramas.json 的 updated）
用法：在 story 資料夾執行  python3 drama/calendar/_tools/sync.py
（_tools 底線開頭，GitHub Pages 不會公開）
"""
import html, json, os, re, subprocess, urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://story.knittinghiyori.com/drama/calendar/'
PAGES = {'zh': ('index.html', ''), 'en': ('en/index.html', 'en/'), 'ja': ('ja/index.html', 'ja/')}
FONT = {'zh': 'Noto+Serif+TC', 'en': 'Noto+Serif+TC', 'ja': 'Noto+Serif+JP'}
STATUS = {
    'zh': {'airing': '播出中', 'upcoming': '即將開播', 'ended': '已完結'},
    'en': {'airing': 'airing', 'upcoming': 'coming soon', 'ended': 'finished'},
    'ja': {'airing': '配信中', 'upcoming': '配信予定', 'ended': '配信終了'},
}
ART = {'zh': '追劇日曆文章', 'en': 'guide', 'ja': '記事'}
EPS = {'zh': lambda n: '全 %d 集' % n, 'en': lambda n: '%d episodes' % n, 'ja': lambda n: '全%d話' % n}
FIN = {'zh': ('大結局 ', '推算大結局 '), 'en': ('finale ', 'estimated finale '), 'ja': ('最終回 ', '最終回の推定 ')}
ENDED_H = {'zh': '已完結', 'en': 'Finished', 'ja': '配信終了'}
KIND = {'zh': {'cn': '陸劇', 'jp': '日劇'}, 'en': {'cn': 'C-drama', 'jp': 'J-drama'}, 'ja': {'cn': '中国ドラマ', 'jp': '日本ドラマ'}}
SEP = {'zh': '・', 'en': ', ', 'ja': '・'}
UPDATED = {'zh': '本頁更新：', 'en': 'Page updated: ', 'ja': 'ページ更新：'}
APP = {
    'zh': {'name': '追劇日曆計算機', 'inLanguage': 'zh-Hant-TW', 'currency': 'TWD',
           'featureList': ['輸入開播日、總集數、每次更新集數與更新星期，算出任何劇每天更新第幾集與大結局日',
                           '陸劇平台 VIP、陸劇衛視、韓劇、日劇・動畫常見播法一鍵套用', '停更日、非會員慢幾集可一起算，會員與非會員進度分開顯示',
                           '完結陸劇、日劇的實際排程當範例，一鍵帶入同樣的播法', '下載 .ics 行事曆，大結局一鍵加到 Google 日曆', '分享連結帶著輸入內容']},
    'en': {'name': 'Drama Episode Schedule Calculator', 'inLanguage': 'en', 'currency': 'USD',
           'featureList': ['Enter the premiere date, episode count, episodes per release and release days to get any drama\'s daily episodes and finale date',
                           'One-tap presets for C-drama streaming VIP, C-drama TV, K-drama and J-drama or anime release patterns',
                           'Break dates and free viewers behind VIP, shown as separate tracks',
                           'Finished Chinese and Japanese dramas as examples, with one tap to reuse their release pattern',
                           'Download an .ics calendar or add the finale to Google Calendar', 'Share links keep what you entered']},
    'ja': {'name': 'ドラマ配信スケジュール計算', 'inLanguage': 'ja', 'currency': 'JPY',
           'featureList': ['配信開始日・全話数・1回の配信話数・曜日を入れて、どのドラマでも毎日の配信話数と最終回を計算',
                           '中国ドラマ配信 VIP、衛星テレビ、韓国ドラマ、日本ドラマ・アニメの配信パターンをワンタップで入力',
                           '休止日や無料会員の遅れも計算し、会員と無料会員を分けて表示', '配信終了した中国・日本ドラマの実例と、同じ配信パターンのワンタップ入力',
                           '.ics カレンダーのダウンロードと、最終回の Google カレンダー追加', '入力内容つきの共有リンク']},
}

SUM = json.loads(subprocess.run(['node', os.path.join(HERE, '_tools', 'summary.js')], check=True, capture_output=True, text=True).stdout)['summary']
ORDER = {'airing': 0, 'upcoming': 1, 'ended': 2}

data = json.load(open(os.path.join(HERE, 'dramas.json'), encoding='utf-8'))


def put(s, name, inner):
    pat = re.compile(r'(<!--%s:start-->)[\s\S]*?(<!--%s:end-->)' % (name, name))
    if not pat.search(s):
        raise SystemExit('找不到標記 ' + name)
    return pat.sub(lambda m: m.group(1) + inner + m.group(2), s)


def text(fragment):
    return html.unescape(re.sub(r'<[^>]+>', '', fragment)).strip()


for lang, (path, prefix) in PAGES.items():
    p = os.path.join(HERE, path)
    s = open(p, encoding='utf-8').read()

    items, done = [], []
    for d in sorted(data['dramas'], key=lambda d: ORDER.get(d.get('status'), 0)):
        t = d['title'].get(lang) or d['title']['zh']
        url = BASE + prefix + '?d=' + d['id']
        info = [EPS[lang](d['episodes'])]
        sm = SUM.get(d['id']) or {}
        if sm.get('fmt'):
            info.append(FIN[lang][1 if sm.get('est') else 0] + sm['fmt'][lang])
        if d.get('status') != 'ended':
            info.insert(0, STATUS[lang].get(d.get('status'), ''))
        elif d.get('kind') in KIND[lang]:
            info.insert(0, KIND[lang][d['kind']])
        open_p, close_p = ('（', '）') if lang != 'en' else (' (', ')')
        li = '<li><a href="%s" data-cta="dc_list_%s">%s</a>%s%s%s' % (url, d['id'], html.escape(t), open_p, html.escape(SEP[lang].join(info)), close_p)
        art = (d.get('articles') or {}).get(lang)
        if art:
            li += '・<a href="%s" data-cta="dc_article_%s">%s</a>' % (art, d['id'], ART[lang])
        (done if d.get('status') == 'ended' else items).append(li + '</li>')
    block = '\n<ul class="dc-list">\n' + '\n'.join(items or done) + '\n</ul>\n'
    if items and done:  # 有播出中的劇時，完結劇另外列
        block += '<h3 class="dc-list-h">%s</h3>\n<ul class="dc-list">\n' % ENDED_H[lang] + '\n'.join(done) + '\n</ul>\n'
    s = put(s, 'dc-list', block)
    s = put(s, 'dc-updated', UPDATED[lang] + data['updated'])
    a = APP[lang]
    app = {'@context': 'https://schema.org', '@type': 'WebApplication', 'name': a['name'], 'url': BASE + prefix,
           'applicationCategory': 'EntertainmentApplication', 'operatingSystem': 'All', 'inLanguage': a['inLanguage'],
           'dateModified': data['updated'], 'featureList': a['featureList'],
           'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': a['currency']},
           'publisher': {'@type': 'Organization', 'name': '編織日和 Knitting Hiyori', 'url': 'https://knittinghiyori.com/'}}
    s = put(s, 'dc-app-ld', '\n<script type="application/ld+json">\n' + json.dumps(app, ensure_ascii=False) + '\n</script>\n')

    faq_block = re.search(r'<section[^>]*class="dc-faq"[\s\S]*?</section>', s).group(0)
    qa = re.findall(r'<details><summary>([\s\S]*?)</summary><p>([\s\S]*?)</p></details>', faq_block)
    ld = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': text(q), 'acceptedAnswer': {'@type': 'Answer', 'text': text(a)}} for q, a in qa]}
    s = put(s, 'dc-faq-ld', '\n<script type="application/ld+json">\n' + json.dumps(ld, ensure_ascii=False) + '\n</script>\n')

    heads = ''.join(text(h) for h in re.findall(r'<h[12][^>]*>([\s\S]*?)</h[12]>', s))
    heads += ''.join(d['title'].get(lang) or d['title']['zh'] for d in data['dramas'])
    chars = ''.join(sorted(set(heads) - set(' \n')))
    href = 'https://fonts.googleapis.com/css2?family=%s:wght@900&display=swap&text=%s' % (FONT[lang], urllib.parse.quote(chars))
    s = put(s, 'dc-font', '<link rel="stylesheet" href="%s">' % html.escape(href))

    open(p, 'w', encoding='utf-8').write(s)
    print('✅', path, '播出中', len(items), '部、已完結', len(done), '部、FAQ', len(qa), '題、字型', len(chars), '字')

# story 首頁（hub）追劇日曆區
ROOT = os.path.dirname(os.path.dirname(HERE))
hub = os.path.join(ROOT, 'index.html')
s = open(hub, encoding='utf-8').read()
STAT = {'airing': '播出中', 'upcoming': '即將開播', 'ended': '已完結'}
live = [d for d in sorted(data['dramas'], key=lambda d: ORDER.get(d.get('status'), 0)) if d.get('status') != 'ended'][:4]
if not live:  # 沒有播出中的劇：首頁放完結劇範例（最多 3 部）
    live = [d for d in data['dramas'] if d.get('status') == 'ended'][:3]
KIND_HUB = {'cn': '陸劇範例', 'jp': '日劇範例'}
lis = []
for d in live:
    lis.append('<li><a href="%s?d=%s" data-cta="home_calendar_%s" data-cta-type="story"><strong>%s</strong><span data-dc-home="%s">%s・全 %d 集</span><span class="dc-h-fin"></span></a></li>' % (
        BASE, d['id'], d['id'], html.escape(d['title']['zh']), d['id'],
        KIND_HUB.get(d.get('kind'), '範例') if d.get('status') == 'ended' else STAT.get(d.get('status'), ''), d['episodes']))
s = put(s, 'dc-home', '\n    <ul>\n      ' + '\n      '.join(lis) + '\n    </ul>\n    ')
open(hub, 'w', encoding='utf-8').write(s)
print('✅ story 首頁追劇日曆', len(lis), '部')

# sitemap.xml：三語計算機頁的 lastmod 跟著 dramas.json 的 updated
smp = os.path.join(ROOT, 'sitemap.xml')
s = open(smp, encoding='utf-8').read()
n = 0
for prefix in ('', 'en/', 'ja/'):
    pat = re.compile(r'(<loc>%s</loc>\s*<lastmod>)[^<]*(</lastmod>)' % re.escape(BASE + prefix))
    s, k = pat.subn(lambda m: m.group(1) + data['updated'] + m.group(2), s)
    n += k
open(smp, 'w', encoding='utf-8').write(s)
print('✅ sitemap lastmod', n, '頁')
