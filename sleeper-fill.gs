/**
 * PonyLeague: fill Team Pts and Cap Pts from Sleeper.
 * You type the captains on the Scores tab; this fills columns C and E for that week.
 * Install: Extensions > Apps Script, paste this in, save, reload the sheet.
 * Use: PonyLeague menu > Fill week from Sleeper.
 */
const LEAGUE_ID = '1389388000403685376';
const NAME_FIX = { 'Haz': 'Haz8925' };          // sheet name -> Sleeper display name

function onOpen() {
  SpreadsheetApp.getUi().createMenu('PonyLeague')
    .addItem('Fill week from Sleeper', 'fillWeek')
    .addToUi();
}

function getJson_(path) {
  return JSON.parse(UrlFetchApp.fetch('https://api.sleeper.app/v1' + path).getContentText());
}

function norm_(s) {
  return String(s).toLowerCase().replace(/[.'\-]/g, ' ').replace(/\s+/g, ' ').trim();
}

function editDistance_(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++)
    for (let j = 1; j <= b.length; j++)
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
  return d[a.length][b.length];
}

// Finds the captain among the team's starters: full name, surname, initials (JSN) or a small typo.
function findCaptain_(typed, starters) {
  const g = norm_(typed);
  for (const s of starters) {
    const n = norm_(s.name);
    if (n === g || n.split(' ').includes(g) || (g.length > 3 && n.includes(g))) return s;
  }
  for (const s of starters) {
    const initials = norm_(s.name).split(' ').map(w => w[0]).join('');
    if (initials === g.replace(/ /g, '')) return s;
  }
  let best = null, bestD = 3;
  for (const s of starters) {
    const dist = editDistance_(g, norm_(s.name));
    if (dist < bestD) { best = s; bestD = dist; }
  }
  return best;
}

function fillWeek() {
  const ui = SpreadsheetApp.getUi();
  const sheet = SpreadsheetApp.getActive().getSheetByName('Scores');
  const rows = sheet.getRange(2, 1, sheet.getLastRow() - 1, 5).getValues();
  const latest = Math.max(...rows.filter(r => r[0] && r[3]).map(r => r[0]));
  const ans = ui.prompt('Fill which week?', 'Leave blank for week ' + latest, ui.ButtonSet.OK_CANCEL);
  if (ans.getSelectedButton() !== ui.Button.OK) return;
  const week = Number(ans.getResponseText()) || latest;

  const users = {};
  getJson_('/league/' + LEAGUE_ID + '/users').forEach(u => users[u.user_id] = u.display_name);
  const rosterOf = {};
  getJson_('/league/' + LEAGUE_ID + '/rosters').forEach(r => rosterOf[users[r.owner_id]] = r.roster_id);
  const matchups = {};
  getJson_('/league/' + LEAGUE_ID + '/matchups/' + week).forEach(m => matchups[m.roster_id] = m);

  // Player names, only for this week's starters (the full player list is too big to fetch).
  const ids = [].concat(...Object.values(matchups).map(m => m.starters));
  const cache = CacheService.getScriptCache();
  let names = JSON.parse(cache.get('names') || '{}');
  if (ids.some(id => !names[id])) {
    names = {};
    const all = JSON.parse(UrlFetchApp.fetch('https://api.sleeper.app/v1/players/nfl').getContentText());
    ids.forEach(id => names[id] = all[id] ? all[id].full_name || (all[id].first_name + ' ' + all[id].last_name) : id);
    cache.put('names', JSON.stringify(names), 21600);
  }

  const problems = [], totals = [];
  rows.forEach((r, i) => {
    if (r[0] !== week) return;
    const team = String(r[1]).replace(/^@/, '');
    const m = matchups[rosterOf[NAME_FIX[team] || team]];
    const rowNo = i + 2;
    if (!m) { problems.push(r[1] + ': team not found in Sleeper'); return; }
    sheet.getRange(rowNo, 3).setValue(Math.round(m.points * 100) / 100);
    if (!r[3]) { problems.push(r[1] + ': no captain typed'); return; }
    const starters = m.starters.map(id => ({ name: names[id] || id, pts: m.players_points[id] || 0 }));
    const cap = findCaptain_(r[3], starters);
    const capCell = sheet.getRange(rowNo, 5);
    if (!cap) {
      capCell.setValue('').setBackground('#f4cccc');
      problems.push(r[1] + ': captain "' + r[3] + '" is not one of their starters');
      return;
    }
    capCell.setValue(cap.pts).setBackground(null);
    if (norm_(cap.name) !== norm_(r[3])) problems.push(r[1] + ': read "' + r[3] + '" as ' + cap.name);
    totals.push(r[1] + '  ' + (Math.round((m.points + cap.pts) * 100) / 100).toFixed(2));
  });

  ui.alert('Week ' + week + ' filled',
    (problems.length ? 'Check these:\n' + problems.join('\n') + '\n\n' : '') +
    'Totals to type into Sleeper:\n' + totals.join('\n'), ui.ButtonSet.OK);
}
