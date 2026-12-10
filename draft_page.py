"""Review page: every draft this season (out/drafts-2026.html). Not for publishing as is."""
import json, sys, html
import drafts, build

upto = int(sys.argv[1]) if len(sys.argv) > 1 else 14
D = drafts.all_drafts(upto)
data = {w: dict(src=d["src"], notes=d["notes"],
                teams=sorted(([t, d["order"].get(t), d["teams"][t]] for t in d["teams"]), key=lambda x: (x[1] or 99, x[0].lower())))
        for w, d in D.items()}
page = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>PonyLeague 2026: every draft</title>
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
</style></head><body><div class="wrap">
<h1>Every PonyLeague draft, 2026</h1>
<p class="lede">Week 1 and week 14 come straight from Sleeper's draft, with the round each player went in. Weeks 2 to 13 were separate drafts Sleeper doesn't link to the league, so each haul is rebuilt from the players that manager added that week. Those show who took whom, but not the round, and any pick that was never added to Sleeper is missing (marked in red). Teams are in draft order, from the sheet's Next Draft Pick. <i>No team</i> means the player had no NFL team at the time of the data, which is usually a retired pick.</p>
<nav id="nav"></nav><div id="weeks"></div>
<script>
const D=/*DATA*/null,esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const IDP=new Set(['LB','DL','DE','DT','DB','CB','S','OLB','ILB','EDGE']);
const cls=p=>IDP.has(p)?'IDP':['QB','RB','WR','TE'].includes(p)?p:'X';
const W=Object.keys(D).map(Number).sort((a,b)=>a-b);
document.getElementById('nav').innerHTML=W.map(w=>'<a href="#w'+w+'">Week '+w+'</a>').join('');
document.getElementById('weeks').innerHTML=W.map(w=>{const d=D[w];
 return '<section id="w'+w+'"><h2>Week '+w+'</h2><p class="src">'+(d.src==='Sleeper draft'?'From the Sleeper draft':'Rebuilt from Sleeper adds')+'</p><div class="grid">'+
 d.teams.map(([t,o,ps])=>{ps=[...ps].sort((a,b)=>(a.rnd||0)-(b.rnd||0));
  return '<div class="tm"><h3><b>'+(o||'&ndash;')+'</b>'+esc(t)+'</h3><ol>'+ps.map(p=>'<li>'+(p.rnd?'<span class="r">R'+p.rnd+'</span>':'')+'<span class="p '+cls(p.pos)+'">'+esc(p.pos)+'</span>'+esc(p.name)+(p.nfl?'':'<span class="nt">no team</span>')+'</li>').join('')+'</ol>'+
  (ps.length<7?'<div class="short">'+(ps.length?(7-ps.length)+' pick'+(7-ps.length>1?'s':'')+' not on Sleeper':'No lineup on Sleeper')+'</div>':'')+'</div>';}).join('')+
 '</div>'+(d.notes.length?'<ul class="notes">'+d.notes.map(n=>'<li style="display:list-item;border:0">'+esc(n)+'</li>').join('')+'</ul>':'')+'</section>';}).join('');
</script></div></body></html>"""
open(f"{build.OUT}/drafts-2026.html", "w").write(page.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/")))
print("wrote", f"{build.OUT}/drafts-2026.html")
tot = sum(len(v) for d in D.values() for v in d["teams"].values())
miss = sum(max(0, 7 - len(v)) for w, d in D.items() for t, v in d["teams"].items() if v)
print("players", tot, "missing picks", miss, "of", sum(7 for d in D.values() for v in d["teams"].values() if v))
