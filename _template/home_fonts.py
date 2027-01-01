"""首頁標題字型：只取首頁標題用到的字，做成小字型檔放在 /assets/fonts/。

什麼時候跑：首頁加作品、改標題之後，在 story 資料夾執行（需要網路，約 5 秒）
    python3 _template/home_fonts.py
只檢查有沒有缺字（不改檔案、不用網路；_template/check.py 會自動檢查）：
    python3 _template/home_fonts.py --check
忘了跑也不會壞：缺的字會用手機內建的字型顯示，只是看起來不一樣。
"""
import json, re, sys, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE, OUT = ROOT / 'index.html', ROOT / 'assets' / 'fonts'
# CSS 裡用 var(--serif) 的標籤與 class，新增時補在這裡
TAGS, CLASSES = {'h1', 'h2', 'h3', 'summary', 'strong'}, {'pola-name', 'mark'}
VOID = {'img', 'br', 'hr', 'input', 'meta', 'link', 'source', 'path', 'rect', 'circle', 'line', 'use', 'ins'}
ASCII = ''.join(chr(c) for c in range(0x21, 0x7f))
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'


class Titles(HTMLParser):
    def __init__(self):
        super().__init__(); self.stack, self.chars = [], set()

    def handle_starttag(self, tag, attrs):
        if tag in VOID: return
        cls = set((dict(attrs).get('class') or '').split())
        self.stack.append((tag, tag in TAGS or bool(cls & CLASSES) or bool(self.stack and self.stack[-1][1])))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag: del self.stack[i:]; break

    def handle_data(self, data):
        if self.stack and self.stack[-1][1] and self.stack[-1][0] not in ('script', 'style'):
            self.chars |= {c for c in data if c.isprintable() and not c.isspace()}


def title_chars():
    p = Titles(); p.feed(PAGE.read_text(encoding='utf-8'))
    return ''.join(sorted(p.chars))


def lacking():
    rec = OUT / 'home-title-chars.json'
    have = set(json.loads(rec.read_text(encoding='utf-8'))) if rec.exists() else set()
    return ''.join(c for c in title_chars() if c not in have)


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30).read()


def fetch(family, wght, text, name):
    css = get(f'https://fonts.googleapis.com/css2?family={family.replace(" ", "+")}:wght@{wght}&text={urllib.parse.quote(text)}').decode()
    urls = re.findall(r'url\((https://fonts\.gstatic\.com/[^)]+)\)', css)
    assert len(set(urls)) == 1, f'{name}：預期 1 個字型檔，拿到 {len(set(urls))} 個'
    data = get(urls[0]); assert data[:4] == b'wOF2', '不是 woff2'
    (OUT / name).write_bytes(data); print(f'✅ assets/fonts/{name}　{len(data) / 1024:.1f} KB')


if __name__ == '__main__':
    if '--check' in sys.argv:
        lack = lacking()
        print('✅ 首頁標題字型不缺字' if not lack else f'❌ 首頁標題字型缺字：{lack}，請跑 python3 _template/home_fonts.py')
        sys.exit(bool(lack))
    OUT.mkdir(parents=True, exist_ok=True); text = title_chars()
    fetch('Noto Serif TC', '500..600', text, 'noto-serif-tc-home.woff2')
    fetch('Jost', '300..400', ASCII, 'jost-latin.woff2')
    (OUT / 'home-title-chars.json').write_text(json.dumps(text, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'標題共 {len(text)} 個字')
