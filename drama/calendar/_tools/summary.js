// 追劇日曆計算機：輸出每部劇的大結局摘要（JSON）給 sync.py，用 calendar.js 同一套算法。
// 由 sync.py 呼叫：node drama/calendar/_tools/summary.js
'use strict';
const fs = require('fs'), path = require('path');
const DIR = path.join(__dirname, '..');
const C = require(path.join(DIR, 'calendar.js'));
const data = JSON.parse(fs.readFileSync(path.join(DIR, 'dramas.json'), 'utf8'));
const summary = {};
for (const d of data.dramas) {
  const sch = C.schedule(d, d.platforms[0].id), last = sch.days[sch.days.length - 1];
  summary[d.id] = {
    first: sch.days.length ? sch.days[0].date : null,
    finale: sch.finale,
    est: !!(sch.finale && last && last.est),
    fmt: sch.finale ? { zh: C.fmtDate(sch.finale, 'zh'), en: C.fmtDate(sch.finale, 'en'), ja: C.fmtDate(sch.finale, 'ja') } : null,
  };
}
process.stdout.write(JSON.stringify({ summary }));
