// The built-in command parser: each part of a sentence keeps its own numbers (8 h late must not become an 8 h crane outage).
const fs = require('fs'), assert = require('assert');
const src = fs.readFileSync(__dirname + '/src/PortFlowControlTower.template.jsx', 'utf8');
const code = src.slice(src.indexOf('const TERM_WORDS'), src.indexOf('const NOMINAL'));
const offlineParse = new Function(`${code}; return offlineParse;`)();
const V = [{ name: 'ANINA', eta_hr: 5 }, { name: 'EDITH', eta_hr: 9 }, { name: 'DP WORLD LONDON', eta_hr: 20 }];
const p = (t) => offlineParse(t, V, true);
const cases = [
  ['ANINA is 8 hours late and one quay crane is down', [{ type: 'delay', vessel: 'ANINA', hours: 8 }, { type: 'qgc_out', count: 1, start_hr: 0, hours: 24, terminal: 'CTB' }]],
  ['Delay the next ship by 6 hours, fog in the German Bight', [{ type: 'delay', vessel: 'ANINA', hours: 6 }]],
  ['Take 6 quay cranes at Burchardkai offline for 48 hours', [{ type: 'qgc_out', count: 6, start_hr: 0, hours: 48, terminal: 'CTB' }]],
  ['Stop night rail and barge evacuation', [{ type: 'icd', pct: 0 }]],
  ['A storm delayed three ships by 12 hours and two yard cranes broke', [{ type: 'delay', vessel: 'ANINA', hours: 12 }, { type: 'delay', vessel: 'EDITH', hours: 12 }, { type: 'delay', vessel: 'DP WORLD LONDON', hours: 12 }, { type: 'rtg_out', count: 2, hours: 24 }]],
  ['ANINA and EDITH are 6 hours late', [{ type: 'delay', vessel: 'ANINA', hours: 6 }, { type: 'delay', vessel: 'EDITH', hours: 6 }]],
  ['Yard starts 86% full', [{ type: 'yard', pct: 86 }]],
  ['Reset', [{ type: 'reset' }]],
  ['hello there', []],
];
cases.forEach(([t, want]) => assert.deepStrictEqual(p(t), want, t));
console.log(`copilot parser: ${cases.length} checks passed`);
