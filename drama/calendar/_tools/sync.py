"""追劇日曆計算機：改完 dramas.json 或頁面文字後跑一次。
1. 三語頁「目前收錄的劇」清單（爬蟲不跑 JS 也讀得到）
2. FAQ 的 JSON-LD（從頁面 .dc-faq 逐字抓，保證一致）
3. 標題字型的 &text= 子集（只載用到的字）
4. story 首頁「追劇日曆」區的劇清單（播出中、即將開播的前 4 部）
5. 訂閱用 .ics（ics/<劇>/<平台>.ics，由 _tools/build_ics.js 產生，需要 node）
6. 三語頁的「劇清單更新日」與 WebApplication JSON-LD（dateModified 跟著 dramas.json 的 updated）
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
SEP = {'zh': '・', 'en': ', ', 'ja': '・'}
UPDATED = {'zh': '劇清單更新：', 'en': 'Drama list updated: ', 'ja': 'ドラマリスト更新：'}
APP = {
    'zh': {'name': '追劇日曆計算機', 'inLanguage': 'zh-Hant-TW', 'currency': 'TWD',
           'featureList': ['選正在播的陸劇，算出每天更新第幾集與大結局日', '自己輸入開播日、總集數、更新頻率與更新星期，任何劇都能算',
                           '陸劇 VIP、衛視、韓劇、日劇常見播法一鍵套用', '會員與非會員、各平台進度分開顯示',
                           '停更日、超前點播（超點）可自己調整', '下載 .ics 行事曆或訂閱自動更新的行事曆', '大結局一鍵加到 Google 日曆']},
    'en': {'name': 'Drama Episode Schedule Calculator', 'inLanguage': 'en', 'currency': 'USD',
           'featureList': ['Daily episode schedule and finale date for airing Chinese dramas',
                           'Enter any show: premiere date, episode count, episodes per release and release days',
                           'One-tap presets for C-drama VIP, C-drama TV, K-drama and J-drama release patterns',
                           'Separate progress for each platform and membership tier', 'Add breaks and paid early access yourself',
                           'Download an .ics calendar or subscribe to one that updates itself', 'Add the finale to Google Calendar in one tap']},
    'ja': {'name': 'ドラマ配信スケジュール計算', 'inLanguage': 'ja', 'currency': 'JPY',
           'featureList': ['配信中の中国ドラマの毎日の配信話数と最終回の日付', '配信開始日・話数・配信話数・曜日を入れれば、どのドラマでも計算',
                           '中国ドラマ配信 VIP、衛星テレビ、韓国ドラマ、日本ドラマの配信パターンをワンタップで入力',
                           '配信先・会員ランクごとの進み具合', '休止日や有料先行（超点）を自分で調整',
                           '.ics カレンダーのダウンロードと、自動で更新される購読カレンダー', '最終回をワンタップで Google カレンダーに追加']},
}

ics = json.loads(subprocess.run(['node', os.path.join(HERE, '_tools', 'build_ics.js')], check=True, capture_output=True, text=True).stdout)
SUM = ics['summary']
print('✅ 訂閱 .ics', ics['files'], '個檔案')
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
        open_p, close_p = ('（', '）') if lang != 'en' else (' (', ')')
        li = '<li><a href="%s" data-cta="dc_list_%s">%s</a>%s%s%s' % (url, d['id'], html.escape(t), open_p, html.escape(SEP[lang].join(info)), close_p)
        art = (d.get('articles') or {}).get(lang)
        if art:
            li += '・<a href="%s" data-cta="dc_article_%s">%s</a>' % (art, d['id'], ART[lang])
        (done if d.get('status') == 'ended' else items).append(li + '</li>')
    block = '\n<ul class="dc-list">\n' + '\n'.join(items) + '\n</ul>\n'
    if done:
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
if not live:  # 全部完結時，首頁先放最近完結的 2 部，不要留空清單
    live = [d for d in data['dramas'] if d.get('status') == 'ended'][:2]
lis = []
for d in live:
    lis.append('<li><a href="%s?d=%s" data-cta="home_calendar_%s" data-cta-type="story"><strong>%s</strong><span data-dc-home="%s">%s・全 %d 集</span><span class="dc-h-fin"></span></a></li>' % (
        BASE, d['id'], d['id'], html.escape(d['title']['zh']), d['id'], STAT.get(d.get('status'), ''), d['episodes']))
s = put(s, 'dc-home', '\n    <ul>\n      ' + '\n      '.join(lis) + '\n    </ul>\n    ')
open(hub, 'w', encoding='utf-8').write(s)
print('✅ story 首頁追劇日曆', len(lis), '部')
