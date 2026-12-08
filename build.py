#!/usr/bin/env python3
"""PonyLeague weekly build.

Usage:
  python3 build.py fetch            # pull latest Sleeper data into ./data
  python3 build.py build WEEK       # write out/week-WEEK.html and out/sheet-rows-WEEK.tsv

Totals: Sleeper `points` is the team score; the captain bonus is the
captain's points counted again. Where the commissioner has set
`custom_points` in Sleeper, that is the total. Otherwise captains come
from captains.json: {"13": {"Rateus": "Justin Jefferson", ...}}.
"""
import json, os, sys, statistics, urllib.request

LEAGUE = "1389388000403685376"
API = "https://api.sleeper.app/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
SHEET_NAME = {"Haz8925": "Haz"}            # Sleeper name -> sheet name
FIX_TOTAL = {(12, "GregKett"): 104.80, (9, "p0nyboy1"): 129.66}  # sheet maths is right, Sleeper override mistyped
# All-time lists from the sheet's All Time Scores tab (2023 onwards), top 7 shown there
ALL_HIGH = [198.20, 189.14, 177.06, 169.56, 168.96, 164.06, 161.84]
ALL_LOW = [8.80, 28.00, 34.90, 41.12, 42.28, 45.58, 46.04]


def get(path):
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.load(r)


def fetch():
    os.makedirs(DATA, exist_ok=True)
    state = get("/state/nfl")
    json.dump(state, open(f"{DATA}/state.json", "w"))
    for name, path in [("league", ""), ("users", "/users"), ("rosters", "/rosters")]:
        json.dump(get(f"/league/{LEAGUE}{path}"), open(f"{DATA}/{name}.json", "w"))
    for w in range(1, int(state["week"]) + 1):
        json.dump(get(f"/league/{LEAGUE}/matchups/{w}"), open(f"{DATA}/m{w}.json", "w"))
    pos = "&".join(f"position[]={p}" for p in ["QB", "RB", "WR", "TE", "DL", "LB", "DB", "K"])
    for w in range(1, int(state["week"]) + 1):
        drafts = get(f"/league/{LEAGUE}/drafts")
    if drafts:
        json.dump(get(f"/draft/{drafts[-1]['draft_id']}"), open(f"{DATA}/draft1.json", "w"))
    for kind in ("projections", "stats"):
            with urllib.request.urlopen(f"https://api.sleeper.app/{kind}/nfl/{state['season']}/{w}?season_type=regular&{pos}", timeout=60) as r:
                open(f"{DATA}/{kind[:4] if kind == 'projections' else 'stats'}{w}.json", "wb").write(r.read())
    allp = get("/players/nfl")
    ids = set()
    for w in range(1, int(state["week"]) + 1):
        for m in json.load(open(f"{DATA}/m{w}.json")):
            ids.update(m.get("players") or []); ids.update(m.get("starters") or [])
    json.dump({i: allp.get(i, {}).get("full_name") or i for i in ids}, open(f"{DATA}/names.json", "w"))
    json.dump({i: allp.get(i, {}).get("position") for i in ids}, open(f"{DATA}/pos.json", "w"))
    print("fetched to week", state["week"], "| last completed:", state["display_week"])


def load(name):
    return json.load(open(f"{DATA}/{name}.json"))


def sheet_captains():
    """Captain and Cap Pts per week from the downloaded sheet (sheet/ponyleague-2026.xlsx)."""
    path = f"{HERE}/sheet/ponyleague-2026.xlsx"
    if not os.path.exists(path):
        return {}
    import openpyxl
    out = {}
    for r in openpyxl.load_workbook(path, data_only=True)["Scores"].iter_rows(min_row=2, values_only=True):
        if r[0] and r[3]:
            out.setdefault(str(int(r[0])), {})[r[1].lstrip("@")] = (str(r[3]).strip(), r[4])
    return out


def match(given, starters):
    g = given.lower().replace(".", "").replace("-", " ")
    for s in starters:
        n = s[0].lower().replace(".", "").replace("-", " ")
        if g == n or g in n.split() or (len(g) > 3 and g in n):
            return s
    initials = {"".join(w[0] for w in s[0].replace("-", " ").split() if w[0].isalpha()).lower(): s for s in starters}
    if g in initials:
        return initials[g]
    import difflib
    close = difflib.get_close_matches(given, [s[0] for s in starters], n=1, cutoff=0.8)
    if close:
        print(f"NOTE: read '{given}' as '{close[0]}'")
        return next(s for s in starters if s[0] == close[0])
    return None


def team_info():
    """Sleeper team name, username and avatar (embedded so the page needs no outside images)."""
    import base64, io
    from PIL import Image
    os.makedirs(f"{DATA}/avatars", exist_ok=True)
    info = {}
    for u in load("users"):
        meta = u.get("metadata") or {}
        key = SHEET_NAME.get(u["display_name"], u["display_name"])
        url = meta.get("avatar") or (f"https://sleepercdn.com/avatars/thumbs/{u['avatar']}" if u.get("avatar") else None)
        path = f"{DATA}/avatars/{u['user_id']}.png"
        if url and not os.path.exists(path):
            try:
                raw = urllib.request.urlopen(url, timeout=30).read()
                Image.open(io.BytesIO(raw)).convert("RGB").resize((96, 96)).save(path)
            except Exception as e:
                print("avatar failed for", key, e)
        img = "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode() if os.path.exists(path) else ""
        info[key] = dict(name=meta.get("team_name") or u["display_name"], user=u["display_name"], img=img)
    return info


SLOTS = {"QB": {"QB"}, "FLEX": {"RB", "WR", "TE"}, "IDP_FLEX": {"DL", "LB", "DB"}}


# Several phrasings per kind of sentence. Managers are people: singular verbs, they/their.
PHRASES = {
    "fav": ["{a} was the favourite, projected {pa} to {pb}, and delivered.",
            "The projections had {a} ahead, {pa} to {pb}, and so it proved.",
            "{a} went in as favourite ({pa} to {pb} projected) and got the job done.",
            "No surprises here: {a} was projected to win {pa} to {pb} and did."],
    "upset": ["Upset: {a} won despite being projected to lose {pa} to {pb}.",
              "{a} defied the projections, which had {b} ahead {pb} to {pa}.",
              "{b} was projected to win this one {pb} to {pa}, but {a} had other ideas.",
              "Against the odds: {a} was projected to trail {pa} to {pb} and still came out on top."],
    "captain": ["The armband decided it: {b} led {x} to {y} before captains were added.",
                "{b} was ahead {x} to {y} on team points, but {a}'s captain turned it around.",
                "Before the captain bonus, {b} led {x} to {y}. Not after it."],
    "collapse": ["{t} finished {s} below their projection.",
                 "{t} fell {s} short of Sleeper's projection.",
                 "A rough week for {t}, who finished {s} under their projection."],
    "bust": ["{n}{c} let {t} down with {pts} against a projection of {proj}.",
             "{n}{c} was a big miss for {t}: projected {proj}, scored {pts}.",
             "{t} needed more from {n}{c}, who managed {pts} against {proj} projected.",
             "{n}{c} delivered just {pts} for {t}, well short of the {proj} projected."],
    "boom": ["{n}{c} was the star for {t}: {pts} against a projection of {proj}.",
             "{n}{c} carried {t} with {pts}, beating a projection of {proj}.",
             "{t} got a big day from {n}{c}: {pts}, against {proj} projected.",
             "{n}{c} smashed his projection for {t}, {pts} against {proj}."],
    "snaps_big": ["{n} played only {p}% of snaps for {t}, scoring {pts} against a projection of {proj}.",
                  "{n} was on the field for just {p}% of snaps, leaving {t} with {pts} from a projected {proj}.",
                  "Only {p}% of snaps for {n} meant {pts} for {t} instead of the {proj} projected."],
    "snaps": ["{n} played only {p}% of snaps for {t}.",
              "{n} saw just {p}% of snaps for {t}."],
    "bench": ["{t} left {bn} ({bp}) on the bench while {n} scored {p}.",
              "{t} had {bn}'s {bp} sitting on the bench, with {n} starting and scoring {p}.",
              "{bn} scored {bp} on {t}'s bench, while {n} started and managed {p}."],
    "flip": ["Starting him would have won the game.",
             "That swap alone would have won it.",
             "Painful: that would have won the game."],
}
_said = {}


def say(kind, week, **kw):
    """Rotate through phrasings so no two games in a week read alike; the start shifts each week."""
    n = _said.get(kind, 0)
    _said[kind] = n + 1
    options = PHRASES[kind]
    return options[(week + n) % len(options)].format(**kw)


def writeups(W, games, team_rows, copy):
    """A few plain sentences per game from projections, snaps and benches. Facts only."""
    if not os.path.exists(f"{DATA}/proj{W}.json"):
        return {}
    sc = load("league")["scoring_settings"]
    score = lambda st: round(sum(v * sc.get(k, 0) for k, v in st.items()), 2)
    proj = {x["player_id"]: score(x["stats"]) for x in load(f"proj{W}")}
    stats = {x["player_id"]: x["stats"] for x in load(f"stats{W}")}
    pos, names = load("pos"), load("names")
    slots = [s for s in load("league")["roster_positions"] if s != "BN"]
    raw = {r["team"]: r for r in team_rows}
    out = {}
    for g in games:
        a, b = g  # a won (or drew)
        side = {}
        for r in (a, b):
            m = raw[r["team"]]["m"]
            cap_id = next((p for p in m["starters"] if names.get(p) == r["capn"]), None)
            pr = sum(proj.get(p, 0) for p in m["starters"]) + (proj.get(cap_id, 0) if cap_id else 0)
            players = []
            for i, p in enumerate(m["starters"]):
                st = stats.get(p, {})
                if pos.get(p) in SLOTS["IDP_FLEX"]:
                    snap = st.get("def_snp", 0) / st["tm_def_snp"] if st.get("tm_def_snp") else None
                else:
                    snap = st.get("off_snp", 0) / st["tm_off_snp"] if st.get("tm_off_snp") else None
                players.append(dict(id=p, name=names.get(p, p), slot=slots[i], pts=m["players_points"].get(p, 0),
                                    proj=proj.get(p, 0), snap=snap, cap=p == cap_id))
            bench = [dict(id=p, name=names.get(p, p), pos=pos.get(p), pts=m["players_points"].get(p, 0))
                     for p in m["players"] if p not in m["starters"]]
            side[r["team"]] = dict(r=r, proj=round(pr, 2), players=players, bench=bench)
        A, B = side[a["team"]], side[b["team"]]
        margin = a["total"] - b["total"]
        lines = []  # (priority, sentence); lower goes first, top 4 kept
        u = lambda t: t
        if margin > 0:
            if A["proj"] >= B["proj"]:
                lines.append((0, say("fav", W, a=u(a["team"]), b=u(b["team"]), pa=f"{A['proj']:.2f}", pb=f"{B['proj']:.2f}")))
            else:
                lines.append((0, say("upset", W, a=u(a["team"]), b=u(b["team"]), pa=f"{A['proj']:.2f}", pb=f"{B['proj']:.2f}")))
        if a["pts"] < b["pts"]:
            lines.append((1, say("captain", W, a=u(a["team"]), b=u(b["team"]), x=f"{b['pts']:.2f}", y=f"{a['pts']:.2f}")))
        worst = max(side.items(), key=lambda kv: kv[1]["proj"] - kv[1]["r"]["total"])
        short = worst[1]["proj"] - worst[1]["r"]["total"]
        if short >= 30:
            lines.append((3, say("collapse", W, t=u(worst[0]), s=f"{short:.2f}")))
        allp = [(t, pl) for t, sd in side.items() for pl in sd["players"]]
        bust = min(allp, key=lambda x: x[1]["pts"] - x[1]["proj"])
        boom = max(allp, key=lambda x: x[1]["pts"] - x[1]["proj"])
        fmt = lambda t, pl: dict(t=u(t), n=pl["name"], c=" (captain)" if pl["cap"] else "", pts=f"{pl['pts']:.2f}", proj=f"{pl['proj']:.2f}")
        if bust[1]["proj"] - bust[1]["pts"] >= 5:
            lines.append((4, say("bust", W, **fmt(*bust))))
        if boom[1]["pts"] - boom[1]["proj"] >= 5:
            lines.append((5, say("boom", W, **fmt(*boom))))
        for t, pl in allp:
            if pl["snap"] is not None and pl["snap"] < 0.5 and pl["proj"] - pl["pts"] >= 5:
                big = pl["proj"] - pl["pts"] >= 10
                lines.append((3.5 if big else 6, say("snaps_big" if big else "snaps", W, p=round(pl["snap"] * 100), **fmt(t, pl))))
        loser = B if margin > 0 else None
        for t, sd in side.items():
            best = None
            for bp in sd["bench"]:
                for pl in sd["players"]:
                    if bp["pos"] in SLOTS.get(pl["slot"], set()) and bp["pts"] > pl["pts"] and not pl["cap"]:
                        gain = bp["pts"] - pl["pts"]
                        if not best or gain > best[2]:
                            best = (bp, pl, gain)
            if best and best[2] >= 3:
                bp, pl, gain = best
                flip = loser is sd and gain > margin
                text = say("bench", W, t=u(t), bn=bp["name"], bp=f"{bp['pts']:.2f}", n=pl["name"], p=f"{pl['pts']:.2f}")
                if flip:
                    text += " " + say("flip", W)
                lines.append((2 if flip else 7, text))
        lines = [x[1] for x in sorted(lines, key=lambda x: x[0])[:4]]
        extra = (copy.get("notes") or {})
        for k in (a["team"], b["team"]):
            if extra.get(k):
                lines.append(extra[k])
        out[a["team"]] = " ".join(lines)
    return out


SLOT_POS = {"QB": {"QB"}, "FLEX": {"RB", "WR", "TE"}, "IDP_FLEX": {"DL", "LB", "DB"}}


def season_trends(W):
    """Draft position v score, captain hits and misses, points left on the bench: weeks 1 to W."""
    import openpyxl
    users = {u["user_id"]: u["display_name"] for u in load("users")}
    team = {r["roster_id"]: SHEET_NAME.get(users[r["owner_id"]], users[r["owner_id"]]) for r in load("rosters")}
    names, pos = load("names"), load("pos")
    slots = [x for x in load("league")["roster_positions"] if x != "BN"]
    sheet = openpyxl.load_workbook(f"{HERE}/sheet/ponyleague-2026.xlsx", data_only=True)["Scores"]
    total, cap_pts, pick = {}, {}, {1: {}}
    d1 = load("draft1")  # Sleeper keeps only the week 1 draft; later orders come from the sheet's Next Draft Pick
    for uid, slot in (d1.get("draft_order") or {}).items():
        nm = users.get(uid)
        if nm:
            pick[1][SHEET_NAME.get(nm, nm)] = slot
    for r in sheet.iter_rows(min_row=2, values_only=True):
        if r[0] and r[5] and int(r[0]) <= W:
            w, t = int(r[0]), r[1].lstrip("@")
            total[(w, t)], cap_pts[(w, t)] = r[5], r[4]
            pick.setdefault(w + 1, {})[t] = r[13]
    missing = set(range(1, 11)) - set(pick[1].values())
    for t in {k[1] for k in total} - set(pick[1]):
        if len(missing) == 1:
            pick[1][t] = missing.pop()  # a manager who has since left the league
    by_pick = {p: [] for p in range(1, 11)}
    for w in range(1, W + 1):
        for (ww, t), v in total.items():
            if ww == w and t in pick.get(w, {}):
                by_pick[pick[w][t]].append(v)
    caps, bench = {}, {}
    for w in range(1, W + 1):
        for m in load(f"m{w}"):
            t = team[m["roster_id"]]
            caps.setdefault(t, [])
            pts = [m["players_points"].get(p, 0) for p in m["starters"]]
            if not any(p not in ("0", None) for p in m["starters"]) or cap_pts.get((w, t)) is None:
                caps[t].append(None)  # no lineup in Sleeper that week
                continue
            top, cp = max(pts), cap_pts[(w, t)]
            caps[t].append(dict(hit=cp >= top - 0.01, missed=round(top - cp, 2)))
            for b in m.get("players") or []:
                if b in m["starters"]:
                    continue
                gain = max([m["players_points"].get(b, 0) - pts[i] for i, s in enumerate(m["starters"])
                            if pos.get(b) in SLOT_POS.get(slots[i], set())] + [0])
                if gain > 0:
                    bench.setdefault(t, []).append((w, gain))
    # per week, the single best bench-for-starter swap
    left = {t: round(sum(max([g for ww, g in bench.get(t, []) if ww == w] + [0]) for w in range(1, W + 1)), 2) for t in caps}
    weeks_left = {t: len({ww for ww, g in bench.get(t, [])}) for t in caps}
    return dict(
        by_pick=[[p, round(statistics.mean(v), 2) if v else None, len(v)] for p, v in by_pick.items()],
        avg_pick={t: round(statistics.mean([pick[w][t] for w in range(1, W + 1) if t in pick.get(w, {})]), 1) for t in caps},
        caps={t: v for t, v in caps.items()},
        bench=sorted([[t, left[t], weeks_left[t]] for t in caps], key=lambda x: -x[1]),
    )


def build(W):
    names = load("names")
    caps_in = json.load(open(f"{HERE}/captains.json")) if os.path.exists(f"{HERE}/captains.json") else {}
    for wk, d in sheet_captains().items():
        caps_in.setdefault(wk, {}).update(d)
    users = {u["user_id"]: u["display_name"] for u in load("users")}
    team = {r["roster_id"]: SHEET_NAME.get(users[r["owner_id"]], users[r["owner_id"]]) for r in load("rosters")}
    weeks, problems = {}, []
    for w in range(1, W + 1):
        rows = []
        for m in load(f"m{w}"):
            t, pts, pp = team[m["roster_id"]], round(m["points"], 2), m["players_points"]
            starters = [(names.get(p, p), round(pp.get(p, 0), 2)) for p in m["starters"]]
            given = caps_in.get(str(w), {}).get(t)
            if isinstance(given, str):
                given = (given, None)
            if given and w == W:
                hit = match(given[0], starters)
                capn = hit[0] if hit else given[0]
                cap = round(float(given[1]), 2) if given[1] not in (None, "") else (hit[1] if hit else 0.0)
                if not hit:
                    problems.append(f"W{w} {t}: captain '{given[0]}' not found in their starters")
                elif abs(hit[1] - cap) > 0.3:
                    problems.append(f"W{w} {t}: sheet says {given[0]} {cap}, Sleeper has {hit[1]}")
                total = round(pts + cap, 2)
            elif m.get("custom_points") is not None:
                total = round(m["custom_points"], 2)
                cap = round(total - pts, 2)
                near = min(starters, key=lambda s: abs(s[1] - cap))
                capn = near[0] if abs(near[1] - cap) < 0.3 else "?"
            else:
                problems.append(f"W{w} {t}: no captain yet")
                cap, capn, total = None, None, pts
            if (w, t) in FIX_TOTAL:
                total = FIX_TOTAL[(w, t)]
                cap = round(total - pts, 2)
                near = min(starters, key=lambda s: abs(s[1] - cap))
                capn = near[0] if abs(near[1] - cap) < 0.3 else capn
            rows.append(dict(m=m, team=t, sleeper=m.get("custom_points"), mid=m["matchup_id"], pts=pts, cap=cap, capn=capn, total=total, starters=starters))
        for r in rows:
            o = next(x for x in rows if x["mid"] == r["mid"] and x is not r)
            r["opp"], r["opp_total"] = o["team"], o["total"]
            r["res"] = "W" if r["total"] > o["total"] else "L" if r["total"] < o["total"] else "D"
        order = sorted(rows, key=lambda r: -r["total"])
        pre = sorted(rows, key=lambda r: -r["pts"])
        for i, r in enumerate(order):
            r["rank"] = i + 1
            r["pre_rank"] = pre.index(r) + 1
            r["lift"] = r["pre_rank"] - r["rank"]
            r["next_pick"] = len(rows) - i
        weeks[w] = rows

    def table(upto):
        s = {}
        for w in range(1, upto + 1):
            for r in weeks[w]:
                d = s.setdefault(r["team"], dict(team=r["team"], pf=0, pa=0, w=0, l=0, d=0, scores=[]))
                d["pf"] += r["total"]; d["pa"] += r["opp_total"]; d["scores"].append(r["total"])
                d[r["res"].lower()] += 1
        t = sorted(s.values(), key=lambda d: -d["pf"])
        for d in s.values():
            g = d["w"] + d["l"] + d["d"]
            d["pct"] = round((d["w"] + 0.5 * d["d"]) / g, 4) if g else 0
            d["pd"] = round(d["pf"] - d["pa"], 2)
        # Record Championship, as the sheet: win % (draw = half), then points difference, then points for
        rec = sorted(s.values(), key=lambda d: (-d["pct"], -d["pd"], -d["pf"]))
        for i, d in enumerate(t):
            d["pos"] = i + 1
            d["gap"] = round(d["pf"] - t[0]["pf"], 2)
            d["pf"], d["pa"] = round(d["pf"], 2), round(d["pa"], 2)
            d["avg"] = round(d["pf"] / len(d["scores"]), 2)
            d["high"] = max(d["scores"])
        for i, d in enumerate(rec):
            d["rec_pos"] = i + 1
            d["gb"] = ((rec[0]["w"] - d["w"]) + (d["l"] - rec[0]["l"])) / 2
        return t

    now, before = table(W), table(W - 1) if W > 1 else []
    prev = {d["team"]: d["pos"] for d in before}
    prev_rec = {d["team"]: d["rec_pos"] for d in before}
    for d in now:
        d["move"] = prev.get(d["team"], d["pos"]) - d["pos"]
        d["rec_move"] = prev_rec.get(d["team"], d["rec_pos"]) - d["rec_pos"]
    rec_race = {d["team"]: [] for d in now}
    for w in range(1, W + 1):
        for d in table(w):
            rec_race[d["team"]].append(-d["gb"])
    rows = weeks[W]
    totals = [r["total"] for r in rows]
    games = {}
    for r in rows:
        games.setdefault(r["mid"], []).append(r)
    games = [sorted(g, key=lambda r: -r["total"]) for g in sorted(games.values(), key=lambda g: abs(g[0]["total"] - g[1]["total"]))]
    losers = [r for r in rows if r["res"] == "L"]
    winners = [r for r in rows if r["res"] == "W"]
    flip = [g for g in games if g[0]["pts"] < g[1]["pts"]]  # captain decided it
    hi, lo = max(rows, key=lambda r: r["total"]), min(rows, key=lambda r: r["total"])
    known = [r for r in rows if r["cap"] is not None]
    award = dict(
        high=hi, low=lo,
        avg=round(statistics.mean(totals), 2), median=round(statistics.median(totals), 2),
        best_cap=max(known, key=lambda r: r["cap"]) if known else None,
        worst_cap=min(known, key=lambda r: r["cap"]) if known else None,
        lift=max(rows, key=lambda r: r["lift"]),
        unlucky=max(losers, key=lambda r: r["total"]) if losers else None,
        lucky=min(winners, key=lambda r: r["total"]) if winners else None,
        flips=[[g[0]["team"], g[1]["team"]] for g in flip],
        high_rank=next((i + 1 for i, v in enumerate(sorted(ALL_HIGH + [hi["total"]], reverse=True)) if v == hi["total"]), None),
        low_rank=next((i + 1 for i, v in enumerate(sorted(ALL_LOW + [lo["total"]])) if v == lo["total"]), None),
    )
    if hi["total"] in ALL_HIGH: award["high_rank"] = ALL_HIGH.index(hi["total"]) + 1
    if lo["total"] in ALL_LOW: award["low_rank"] = ALL_LOW.index(lo["total"]) + 1
    race = {d["team"]: [] for d in now}
    cum = {t: 0 for t in race}
    for w in range(1, W + 1):
        for r in weeks[w]:
            cum[r["team"]] += r["total"]
        lead = max(cum.values())
        for t in race:
            race[t].append(round(cum[t] - lead, 2))
    draft = sorted(rows, key=lambda r: r["next_pick"])
    copy_path = f"{HERE}/copy/week-{W}.json"
    copy = json.load(open(copy_path)) if os.path.exists(copy_path) else {}
    wu = writeups(W, games, rows, copy)
    written = copy.get("writeups") or {}
    for g in games:
        # A hand-written write-up (all five written together each week) replaces the automatic one
        g[0]["writeup"] = written.get(g[0]["team"]) or written.get(g[1]["team"]) or wu.get(g[0]["team"], "")
        if not (written.get(g[0]["team"]) or written.get(g[1]["team"])):
            print("NOTE: automatic write-up used for", g[0]["team"], "v", g[1]["team"])
    for wk in weeks.values():
        for r in wk:
            r.pop("m", None); r.pop("starters", None)
    data = dict(trends=season_trends(W), info=team_info(), copy=copy, week=W, season="2026", games=games, table=now,
                rec=sorted(now, key=lambda d: d["rec_pos"]), rec_race=rec_race, award=award, race=race,
                draft=[[r["next_pick"], r["team"], r["total"]] for r in draft])
    os.makedirs(OUT, exist_ok=True)
    tpl = open(f"{HERE}/template.html").read()
    html = tpl.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/")).replace("{{WEEK}}", str(W))
    open(f"{OUT}/week-{W}.html", "w").write(html)
    print("DRAFT ONLY: review out/week-%d.html, then: python3 build.py publish %d" % (W, W))
    with open(f"{OUT}/sheet-rows-{W}.tsv", "w") as f:
        f.write("Scores tab (Week, Team, Team Pts, Captain, Cap Pts)\n")
        for r in sorted(rows, key=lambda r: r["team"].lower()):
            f.write(f"{W}\t@{r['team']}\t{r['pts']:.2f}\t{r['capn'] or ''}\t{'' if r['cap'] is None else format(r['cap'], '.2f')}\n")
        f.write("\nSleeper totals to enter (commissioner score override)\n")
        for r in sorted(rows, key=lambda r: r["team"].lower()):
            if r["cap"] is None:
                f.write(f"@{r['team']}\tcaptain missing\n")
            else:
                cur = r["sleeper"]
                note = "already correct" if cur is not None and abs(cur - r["total"]) < 0.005 else ("not set yet" if cur is None else f"currently {cur:.2f}, change it")
                f.write(f"@{r['team']}\t{r['total']:.2f}\t{note}\n")
        f.write("\nMatchups tab (Week, Team A, Team B)\n")
        for g in games:
            f.write(f"{W}\t@{g[0]['team']}\t@{g[1]['team']}\n")
    for p in problems:
        if p.startswith(f"W{W} "): print("WARNING", p)
    print("standings:", [(d["team"], d["pf"], f'{d["w"]}-{d["l"]}') for d in now])
    print("wrote", f"{OUT}/week-{W}.html")


def publish(W):
    """Copy a reviewed draft into docs/ (what GitHub Pages serves). Run only after sign-off."""
    import shutil
    docs = os.path.join(HERE, "docs")
    os.makedirs(f"{docs}/weeks", exist_ok=True)
    open(f"{docs}/.nojekyll", "a").close()
    shutil.copy(f"{OUT}/week-{W}.html", f"{docs}/weeks/week-{W}.html")
    latest = max(int(f[5:-5]) for f in os.listdir(f"{docs}/weeks") if f.startswith("week-"))
    if W >= latest:
        shutil.copy(f"{OUT}/week-{W}.html", f"{docs}/index.html")
    print("copied week", W, "into docs/. Commit and push to make it live.")


def facts(W):
    """Everything needed to write the week's matchup write-ups, written to out/facts-W.txt."""
    sc = load("league")["scoring_settings"]
    score = lambda st: round(sum(v * sc.get(k, 0) for k, v in st.items()), 2)
    proj = {x["player_id"]: score(x["stats"]) for x in load(f"proj{W}")}
    stats = {x["player_id"]: x for x in load(f"stats{W}")}
    names, pos = load("names"), load("pos")
    users = {u["user_id"]: u["display_name"] for u in load("users")}
    team = {r["roster_id"]: SHEET_NAME.get(users[r["owner_id"]], users[r["owner_id"]]) for r in load("rosters")}
    caps = sheet_captains().get(str(W), {})
    out = []
    for mid in sorted({m["matchup_id"] for m in load(f"m{W}")}):
        out.append(f"=== game {mid}")
        for m in [x for x in load(f"m{W}") if x["matchup_id"] == mid]:
            t = team[m["roster_id"]]
            out.append(f"{t}: team {m['points']:.2f}, total {m.get('custom_points') or 0:.2f}, captain {caps.get(t, ('?',))[0]}")
            for p in m["starters"]:
                x = stats.get(p, {}); st = x.get("stats", {})
                k = ("def_snp", "tm_def_snp") if pos.get(p) in ("DL", "LB", "DB") else ("off_snp", "tm_off_snp")
                snap = f"{st.get(k[0], 0) / st[k[1]]:.0%}" if st.get(k[1]) else "n/a"
                usual = []
                for pw in range(max(1, W - 4), W):
                    if os.path.exists(f"{DATA}/stats{pw}.json"):
                        ps = next((y["stats"] for y in load(f"stats{pw}") if y["player_id"] == p), {})
                        if ps.get(k[1]) and ps.get(k[0]):
                            usual.append(ps[k[0]] / ps[k[1]])
                if usual and st.get(k[1]):
                    avg = sum(usual) / len(usual)
                    snap += f" (usual {avg:.0%})" + ("  <-- WELL BELOW USUAL" if st.get(k[0], 0) / st[k[1]] < avg * 0.85 else "")
                out.append(f"   {names.get(p, p):24} {pos.get(p) or '':3} {x.get('team', '')} v {x.get('opponent', '')}  proj {proj.get(p, 0):6.2f}  scored {m['players_points'].get(p, 0):6.2f}  snaps {snap}")
            for p in m["players"]:
                if p not in m["starters"]:
                    out.append(f"   bench {names.get(p, p):18} {pos.get(p) or '':3} scored {m['players_points'].get(p, 0):6.2f}  proj {proj.get(p, 0):6.2f}")
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/facts-{W}.txt", "w").write("\n".join(out) + "\n")
    print("wrote", f"{OUT}/facts-{W}.txt")


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch()
    elif sys.argv[1] == "facts":
        facts(int(sys.argv[2]))
    elif sys.argv[1] == "publish":
        publish(int(sys.argv[2]))
    else:
        build(int(sys.argv[2]))
