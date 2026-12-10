"""Drafts page for the season (out/drafts.html, published as docs/drafts.html). Run by build.py each week:
    python3 draft_page.py <last draft week> <last scored week>"""
import json, sys, html
import drafts, build

upto = int(sys.argv[1]) if len(sys.argv) > 1 else 14
LAST_SCORED = int(sys.argv[2]) if len(sys.argv) > 2 else upto - 1
D = drafts.all_drafts(upto)
data = {w: dict(src=d["src"], notes=d["notes"],
                teams=sorted(([t, d["order"].get(t), d["teams"][t]] for t in d["teams"]), key=lambda x: (x[1] or 99, x[0].lower())))
        for w, d in D.items()}

# ---------- season stats ----------
import collections
users = {u["user_id"]: u["display_name"] for u in build.load("users")}
team_of = {r["roster_id"]: build.SHEET_NAME.get(users[r["owner_id"]], users[r["owner_id"]]) for r in build.load("rosters")}
pts = {}
for w in D:
    try:
        for m in build.load(f"m{w}"):
            for pid, v in (m.get("players_points") or {}).items():
                pts[(w, team_of[m["roster_id"]], pid)] = v
    except FileNotFoundError:
        pass
scored = lambda w: w <= LAST_SCORED and any(k[0] == w for k in pts)
GROUP = lambda p: "IDP" if p in drafts_idp else p
drafts_idp = {"LB", "DL", "DE", "DT", "DB", "CB", "S", "OLB", "ILB", "EDGE"}
rows, jokes = [], []
for w, d in D.items():
    for t, ps in d["teams"].items():
        for p in ps:
            if drafts.is_joke(p):
                jokes.append(dict(w=w, t=t, name=p["name"], rnd=p.get("rnd")))
                continue
            rows.append(dict(w=w, t=t, id=p["id"], name=p["name"], pos=GROUP(p["pos"]), rnd=p.get("rnd"),
                             pts=pts.get((w, t, p["id"])) if scored(w) else None))
by_player = collections.defaultdict(list)
for r in rows:
    by_player[r["name"]].append(r)
fav = []
for n, rs in by_player.items():
    m = collections.Counter(r["t"] for r in rs)
    got = [r["pts"] for r in rs if r["pts"] is not None]
    fav.append(dict(name=n, pos=rs[0]["pos"], n=len(rs), mgrs=len(m), top=m.most_common(1)[0], avg=round(sum(got) / len(got), 2) if got else None, g=len(got)))
fav.sort(key=lambda x: (-x["n"], -(x["avg"] or 0)))
loyal = []
for n, rs in by_player.items():
    for t, c in collections.Counter(r["t"] for r in rs).items():
        if c >= 4:
            mine = [r["pts"] for r in rs if r["t"] == t and r["pts"] is not None]
            other = [r["pts"] for r in rs if r["t"] != t and r["pts"] is not None]
            loyal.append(dict(t=t, name=n, pos=rs[0]["pos"], c=c, of=len(rs), mine=round(sum(mine) / len(mine), 2) if mine else None,
                              other=round(sum(other) / len(other), 2) if other else None, no=len(other)))
loyal.sort(key=lambda x: (-x["c"], x["t"].lower()))
POS = ["QB", "RB", "WR", "TE", "IDP"]
prof = {}
for t in sorted({r["t"] for r in rows}, key=str.lower):
    rs = [r for r in rows if r["t"] == t]
    weeks = sorted({r["w"] for r in rs})
    mix = {p: round(sum(1 for r in rs if r["pos"] == p) / len(weeks), 2) for p in POS}
    again = sum(1 for r in rs if any(x["t"] == t and x["w"] == r["w"] - 1 and x["id"] == r["id"] for x in rows))
    first = sum(1 for r in rs if r["w"] > 1 and (r["w"] - 1) in weeks)
    got = [r["pts"] for r in rs if r["pts"] is not None]
    prof[t] = dict(weeks=len(weeks), players=len({r["id"] for r in rs}), mix=mix, again=again, againof=first,
                   fav=collections.Counter(r["name"] for r in rs).most_common(1)[0], avg=round(sum(got) / len(got), 2) if got else None,
                   jokes=sum(1 for j in jokes if j["t"] == t))
weekly = {w: {p: sum(1 for r in rows if r["w"] == w and r["pos"] == p) for p in POS} for w in D}
rounds = {}
for r in rows:
    if r["rnd"]:
        rounds.setdefault(r["w"], {}).setdefault(r["rnd"], collections.Counter())[r["pos"]] += 1
rounds = {w: {k: dict(v) for k, v in rr.items()} for w, rr in rounds.items()}
stats = dict(scored=LAST_SCORED, fav=fav[:20], loyal=loyal, prof=prof, weekly=weekly, rounds=rounds, jokes=jokes,
             n_players=len(by_player), n_picks=len(rows), one_off=sum(1 for v in by_player.values() if len(v) == 1))
page = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>PonyLeague 2026: the drafts</title>
<meta property="og:title" content="PonyLeague 2026: the drafts"><meta property="og:description" content="Every weekly draft this season: favourites, who drafts who, position trends and banter picks.">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:dark;--bg:#111416;--ink:#eceff1;--mute:#9aa3a8;--rule:#2c3236;--panel:#1a1f22;--red:#ff5a4f}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}
.wrap{max-width:1240px;margin:0 auto;padding:24px max(4vw,14px) 60px}
h1,h2{font-family:"Barlow Condensed",sans-serif;margin:0}h1{font-size:44px}h2{font-size:30px;margin:36px 0 4px}
.src{color:var(--mute);font-size:13px;margin:0 0 12px}.lede{max-width:75ch;color:#cfd6da}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0}nav a{color:var(--ink);text-decoration:none;border:1px solid var(--rule);padding:2px 9px;border-radius:4px;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(225px,1fr));gap:10px}
.tm{background:var(--panel);border-radius:6px;padding:10px 12px}.tm h3{margin:0 0 6px;font-size:15px;display:flex;gap:8px;align-items:baseline}
.tm h3 b{font-family:"Barlow Condensed",sans-serif;font-size:22px;color:var(--mute)}
ol{list-style:none;margin:0;padding:0}li{display:flex;gap:6px;align-items:baseline;font-size:14px;padding:2px 0;border-top:1px solid var(--rule)}
li:first-child{border-top:0}.r{color:var(--mute);font-size:12px;width:1.6em;flex:none}
.p{font:600 11px Inter;border-radius:3px;padding:0 4px;flex:none;width:2.6em;text-align:center;color:#111}
.QB{background:#ef7b7b}.RB{background:#7fd1a8}.WR{background:#7fb3f0}.TE{background:#f2c46d}.IDP{background:#c4a6f0}.X{background:#555;color:#ddd}
.nt{color:var(--mute);font-size:12px;margin-left:auto;white-space:nowrap}
.short{color:var(--red);font-size:12px;margin-top:4px}.notes{font-size:13px;color:var(--mute);margin:8px 0 0;padding-left:1.1em}
.st{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}
.st div{background:var(--panel);border-radius:6px;padding:10px 14px}.st b{font:700 34px "Barlow Condensed",sans-serif;display:block}.st span{color:var(--mute);font-size:13px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px}th{font-size:12px;color:var(--mute);text-align:right;font-weight:600;padding:5px 6px;border-bottom:2px solid var(--ink)}
td{padding:5px 6px;border-bottom:1px solid var(--rule);text-align:right;white-space:nowrap}th.l,td.l{text-align:left}.scroll{overflow-x:auto}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px}.find{max-width:75ch;color:#cfd6da;margin:4px 0 12px}
.bars{display:grid;grid-template-columns:repeat(14,minmax(0,1fr));gap:4px;align-items:end;height:200px;margin-top:10px}
.bar{display:flex;flex-direction:column-reverse;height:100%}.bar i{display:block}.bx{display:grid;grid-template-columns:repeat(14,minmax(0,1fr));gap:4px;text-align:center;font-size:12px;color:var(--mute)}
.key{display:flex;gap:12px;font-size:13px;margin-top:8px;flex-wrap:wrap}.key span{display:flex;gap:5px;align-items:center}.key i{width:12px;height:12px;border-radius:2px;display:inline-block}
.mix{display:flex;height:14px;border-radius:3px;overflow:hidden;min-width:140px}.mix i{display:block;height:100%}
h3{font-size:17px;margin:26px 0 6px}.small{font-size:13px;color:var(--mute)}
@media(max-width:900px){.two,.st{grid-template-columns:minmax(0,1fr)}}
.back{margin:0 0 8px}.back a{color:#7fb3d3;text-decoration:none;font-weight:600}</style></head><body><div class="wrap">
<h1>Every PonyLeague draft, 2026</h1>
<p class="back"><a href="/PonyLeague/">&larr; Latest round-up</a></p>
<p class="lede" id="lede"></p>
<nav id="nav"></nav>
<h2>The season in drafts</h2>
<div class="st" id="st"></div>
<div class="two">
 <div><h3>The league's favourites</h3><p class="small">Most-drafted players this season. Avg is points scored in the weeks they were drafted.</p>
 <div class="scroll"><table id="fav"><thead><tr><th class="l">Player</th><th>Drafted</th><th>By</th><th class="l">Most often</th><th>Avg</th></tr></thead><tbody></tbody></table></div></div>
 <div><h3>Who drafts who</h3><p class="small">A manager taking the same player four times or more. Their avg is what the player scored for them; others is for everyone else.</p>
 <div class="scroll"><table id="loyal"><thead><tr><th class="l">Manager</th><th class="l">Player</th><th>Times</th><th>Their avg</th><th>Others</th></tr></thead><tbody></tbody></table></div></div>
</div>
<h3>Position trends</h3><p class="find" id="pfind"></p>
<div class="bars" id="pbars"></div><div class="bx" id="pbx"></div><div class="key" id="pkey"></div>
<p class="small">Players drafted each week by position, banter picks left out. Weeks 2 to 13 can be short where a pick was never added to Sleeper.</p>
<h3>Every manager's draft</h3>
<div class="scroll"><table id="prof"><thead><tr><th class="l">Manager</th><th class="l">Typical draft</th><th>QB</th><th>RB</th><th>WR</th><th>TE</th><th>IDP</th><th>Players used</th><th>Kept from last week</th><th class="l">Their guy</th><th>Avg pick scored</th></tr></thead><tbody></tbody></table></div>
<p class="small">Position counts are per draft. Kept from last week is how often a player they drafted the week before came back to them. Haz weeks 1 to 4 were Callumkb, week 5 was another manager.</p>
<h3 id="rh">Round by round</h3><div class="scroll"><table id="rounds"></table></div>
<p class="small">Only weeks with a Sleeper draft have rounds. Sleeper deletes old drafts, so from week 14 on each one is saved as soon as it happens.</p>
<h2>Every draft</h2><div id="weeks"></div>
<h2>Banter picks</h2><p class="find" id="jfind"></p><div class="scroll"><table id="jokes"><thead><tr><th class="l">Manager</th><th>Picks</th><th class="l">Who</th></tr></thead><tbody></tbody></table></div>
<script>
const D=/*DATA*/null,esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const IDP=new Set(['IDP','LB','DL','DE','DT','DB','CB','S','OLB','ILB','EDGE']);
const cls=p=>IDP.has(p)?'IDP':['QB','RB','WR','TE'].includes(p)?p:'X';
const W=Object.keys(D).map(Number).sort((a,b)=>a-b);
document.getElementById('nav').innerHTML=W.map(w=>'<a href="#w'+w+'">Week '+w+'</a>').join('');
document.getElementById('weeks').innerHTML=W.map(w=>{const d=D[w];
 return '<section id="w'+w+'"><h2>Week '+w+'</h2><p class="src">'+(d.src==='Sleeper draft'?'From the Sleeper draft':'Rebuilt from Sleeper adds')+'</p><div class="grid">'+
 d.teams.map(([t,o,ps])=>{ps=[...ps].sort((a,b)=>(a.rnd||0)-(b.rnd||0));
  return '<div class="tm"><h3><b>'+(o||'&ndash;')+'</b>'+esc(t)+'</h3><ol>'+ps.map(p=>'<li>'+(p.rnd?'<span class="r">R'+p.rnd+'</span>':'')+'<span class="p '+cls(p.pos)+'">'+esc(p.pos)+'</span>'+esc(p.name)+(p.nfl?'':'<span class="nt">no team</span>')+'</li>').join('')+'</ol>'+
  (ps.length<7?'<div class="short">'+(ps.length?(7-ps.length)+' pick'+(7-ps.length>1?'s':'')+' not on Sleeper':'No lineup on Sleeper')+'</div>':'')+'</div>';}).join('')+
 '</div>'+(d.notes.length?'<ul class="notes">'+d.notes.map(n=>'<li style="display:list-item;border:0">'+esc(n)+'</li>').join('')+'</ul>':'')+'</section>';}).join('');

const S=/*STATS*/null,f2=n=>n==null?'&ndash;':Number(n).toFixed(2),COL={QB:'#ef7b7b',RB:'#7fd1a8',WR:'#7fb3f0',TE:'#f2c46d',IDP:'#c4a6f0'},POS=['QB','RB','WR','TE','IDP'];
{const sl=W.filter(w=>D[w].src==='Sleeper draft'),rb=W.filter(w=>D[w].src!=='Sleeper draft');const lst=a=>a.length>1?a.slice(0,-1).join(', ')+' and '+a[a.length-1]:a.join('');
document.getElementById('lede').textContent='Every weekly draft this season, updated each week. '+(sl.length?'Week'+(sl.length>1?'s ':' ')+lst(sl)+(sl.length>1?' come':' comes')+' straight from Sleeper, with the round each player went in. ':'')+(rb.length?'Sleeper deletes old drafts, so weeks '+rb[0]+' to '+rb[rb.length-1]+' are rebuilt from the players each manager added that week: who took whom, but not the round, and a pick never added to Sleeper is missing (marked in red). ':'')+'Teams are in draft order. Points are what each player scored in the week he was drafted, up to week '+S.scored+'.';}
document.getElementById('st').innerHTML=[[S.n_picks,'players drafted, banter aside'],[S.n_players,'different players'],[S.one_off,'drafted only once']].map(x=>'<div><b>'+x[0]+'</b><span>'+x[1]+'</span></div>').join('');
document.querySelector('#fav tbody').innerHTML=S.fav.map(r=>'<tr><td class="l"><span class="p '+cls(r.pos)+'">'+r.pos+'</span> '+esc(r.name)+'</td><td>'+r.n+'</td><td>'+r.mgrs+'</td><td class="l">'+esc(r.top[0])+' ('+r.top[1]+')</td><td>'+f2(r.avg)+'</td></tr>').join('');
document.querySelector('#loyal tbody').innerHTML=S.loyal.map(r=>'<tr><td class="l">'+esc(r.t)+'</td><td class="l"><span class="p '+cls(r.pos)+'">'+r.pos+'</span> '+esc(r.name)+'</td><td>'+r.c+' of '+r.of+'</td><td>'+f2(r.mine)+'</td><td>'+(r.no?f2(r.other):'&ndash;')+'</td></tr>').join('');
{const ws=Object.keys(S.weekly).map(Number).sort((a,b)=>a-b),mx=Math.max(...ws.map(w=>POS.reduce((a,p)=>a+S.weekly[w][p],0)));
document.getElementById('pbars').innerHTML=ws.map(w=>'<div class="bar" title="Week '+w+': '+POS.map(p=>p+' '+S.weekly[w][p]).join(', ')+'">'+POS.map(p=>'<i style="background:'+COL[p]+';height:'+(S.weekly[w][p]/mx*100).toFixed(1)+'%"></i>').join('')+'</div>').join('');
document.getElementById('pbx').innerHTML=ws.map(w=>'<span>'+w+'</span>').join('');
document.getElementById('pkey').innerHTML=POS.map(p=>'<span><i style="background:'+COL[p]+'"></i>'+p+'</span>').join('');
const tot=p=>ws.reduce((a,w)=>a+S.weekly[w][p],0),all=POS.reduce((a,p)=>a+tot(p),0),h=ws.slice(0,Math.ceil(ws.length/2)),l=ws.slice(Math.ceil(ws.length/2));
const share=(arr,p)=>{const n=arr.reduce((a,w)=>a+S.weekly[w][p],0),d=arr.reduce((a,w)=>a+POS.reduce((x,q)=>x+S.weekly[w][q],0),0);return Math.round(n/d*100);};
document.getElementById('pfind').textContent='Across the season the league has drafted '+tot('RB')+' running backs and '+tot('WR')+' receivers. Running backs were '+share(h,'RB')+'% of picks in weeks '+h[0]+' to '+h[h.length-1]+' and '+share(l,'RB')+'% in weeks '+l[0]+' to '+l[l.length-1]+'; receivers went from '+share(h,'WR')+'% to '+share(l,'WR')+'%.';}
document.querySelector('#prof tbody').innerHTML=Object.entries(S.prof).sort((a,b)=>a[0].toLowerCase()<b[0].toLowerCase()?-1:1).map(([t,p])=>{const n=POS.reduce((a,q)=>a+p.mix[q],0);
 return '<tr><td class="l">'+esc(t)+'</td><td class="l"><div class="mix">'+POS.map(q=>'<i style="background:'+COL[q]+';width:'+(p.mix[q]/n*100).toFixed(1)+'%"></i>').join('')+'</div></td>'+POS.map(q=>'<td>'+p.mix[q].toFixed(1)+'</td>').join('')+'<td>'+p.players+'</td><td>'+p.again+' of '+p.againof+'</td><td class="l">'+esc(p.fav[0])+' ('+p.fav[1]+')</td><td>'+f2(p.avg)+'</td></tr>';}).join('');
{const ws=Object.keys(S.rounds).sort((a,b)=>a-b);let g='<thead><tr><th class="l">Round</th>'+ws.map(w=>'<th class="l">Week '+w+'</th>').join('')+'</tr></thead><tbody>';
for(let r=1;r<=7;r++){g+='<tr><td class="l">'+r+'</td>'+ws.map(w=>{const c=S.rounds[w][r]||{};return '<td class="l">'+POS.filter(p=>c[p]).map(p=>'<span class="p '+cls(p)+'">'+p+'</span> '+c[p]).join(' &nbsp;')+'</td>';}).join('')+'</tr>';}
document.getElementById('rounds').innerHTML=g+'</tbody>';}
{const by={};S.jokes.forEach(j=>(by[j.t]=by[j.t]||[]).push(j));const e=Object.entries(by).sort((a,b)=>b[1].length-a[1].length);
document.querySelector('#jokes tbody').innerHTML=e.map(([t,l])=>'<tr><td class="l">'+esc(t)+'</td><td>'+l.length+'</td><td class="l" style="white-space:normal">'+l.map(j=>esc(j.name)+' (wk '+j.w+')').join(', ')+'</td></tr>').join('');
const fave={};S.jokes.forEach(j=>fave[j.name]=(fave[j.name]||0)+1);const ff=Object.entries(fave).sort((a,b)=>b[1]-a[1])[0];
document.getElementById('jfind').textContent=S.jokes.length+' picks spent on players with no NFL team, or on Taysom Hill. '+(e.length?esc(e[0][0])+' leads with '+e[0][1].length+'. ':'')+(ff?'The favourite is '+ff[0]+', taken '+ff[1]+' times.':'')+' Weeks 2 to 13 only count the ones that made it onto Sleeper.';}
</script></div></body></html>"""
open(f"{build.OUT}/drafts.html", "w").write(page.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/")).replace("/*STATS*/null", json.dumps(stats).replace("</", "<\\/")))
print("wrote", f"{build.OUT}/drafts.html")
tot = sum(len(v) for d in D.values() for v in d["teams"].values())
miss = sum(max(0, 7 - len(v)) for w, d in D.items() for t, v in d["teams"].items() if v)
print("players", tot, "missing picks", miss, "of", sum(7 for d in D.values() for v in d["teams"].values() if v))
