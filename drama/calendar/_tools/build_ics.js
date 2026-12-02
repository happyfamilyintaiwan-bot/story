// 追劇日曆計算機：產生訂閱用 .ics，並輸出每部劇的大結局摘要（JSON）給 sync.py。
// 由 sync.py 呼叫：node drama/calendar/_tools/build_ics.js
// 檔案：/drama/calendar/ics/<劇>/<平台>.ics（中文）、<平台>.en.ics、<平台>.ja.ics；每次整個資料夾重建。
'use strict';
const fs = require('fs'), path = require('path');
const DIR = path.join(__dirname, '..');
const C = require(path.join(DIR, 'calendar.js'));
const data = JSON.parse(fs.readFileSync(path.join(DIR, 'dramas.json'), 'utf8'));
const BASE = 'https://story.knittinghiyori.com/drama/calendar/';
const PRE = { zh: '', en: 'en/', ja: 'ja/' }, EXT = { zh: '.ics', en: '.en.ics', ja: '.ja.ics' };
const now = Date.parse(data.updated + 'T00:00:00Z');  // 固定成清單更新日，沒改資料就不會產生差異
const OUT = path.join(DIR, 'ics');
fs.rmSync(OUT, { recursive: true, force: true });
const summary = {};
let files = 0;
for (const d of data.dramas) {
  fs.mkdirSync(path.join(OUT, d.id), { recursive: true });
  for (const p of d.platforms) {
    for (const l of Object.keys(PRE)) {
      const page = BASE + PRE[l] + '?d=' + d.id + (p.id !== d.platforms[0].id ? '&p=' + p.id : '');
      fs.writeFileSync(path.join(OUT, d.id, p.id + EXT[l]), C.buildIcs(d, p.id, { lang: l, page, now, refresh: 'PT12H' }));
      files++;
    }
  }
  const sch = C.schedule(d, d.platforms[0].id), last = sch.days[sch.days.length - 1];
  summary[d.id] = {
    first: sch.days.length ? sch.days[0].date : null,
    finale: sch.finale,
    est: !!(sch.finale && last && last.est),
    fmt: sch.finale ? { zh: C.fmtDate(sch.finale, 'zh'), en: C.fmtDate(sch.finale, 'en'), ja: C.fmtDate(sch.finale, 'ja') } : null,
  };
}
process.stdout.write(JSON.stringify({ files, summary }));
