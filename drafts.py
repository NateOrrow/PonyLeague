"""Every PonyLeague draft this season, rebuilt for the draft stats.

Week 1 is the league's own Sleeper draft. Each later week is a separate Sleeper mock draft that isn't
linked to the league, so unless its link is in DRAFT_LINKS the haul is rebuilt from the players each
manager added to Sleeper that week (transactions round = week). That gives who took whom, but not the
pick order within a team, and a pick that was never added to Sleeper (usually a retired joke pick) is lost.
"""
import json, os, sys, urllib.request
import build

L = build.LEAGUE
DRAFT_LINKS = {1: "1389388000403685377"}   # week 1 is the league's own draft; later weeks come from copy/week-(N-1).json draft_url
JOKE = {"Taysom Hill"}   # banter picks that still have an NFL team; anyone without a team counts too


def draft_links():
    links = dict(DRAFT_LINKS)
    for f in os.listdir(f"{build.HERE}/copy"):
        if f.startswith("week-") and f.endswith(".json"):
            url = json.load(open(f"{build.HERE}/copy/{f}")).get("draft_url") or ""
            if "/draft/" in url:
                links[int(f[5:-5]) + 1] = url.rstrip("/").split("/")[-1]
    return links


def is_joke(p):
    return not p.get("nfl") or p["name"] in JOKE
P = None


def players():
    global P
    if P is None:
        path = f"{build.DATA}/players.json"
        if not os.path.exists(path):
            json.dump(build.get("/players/nfl"), open(path, "w"))
        P = json.load(open(path))
    return P


def who(pid):
    p = players().get(pid) or {}
    name = p.get("full_name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x) or pid
    return dict(id=pid, name=name, pos=p.get("position") or "?", nfl=p.get("team"))


def tx(w):
    path = f"{build.HERE}/history/tx-2026/{w}.json"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(build.get(f"/league/{L}/transactions/{w}"), open(path, "w"))
    return [x for x in json.load(open(path)) if x["status"] == "complete"]


def from_draft(did, users):
    """A Sleeper draft. Sleeper deletes old drafts around week 12, so each one is kept in history/ (committed)."""
    path = f"{build.HERE}/history/sleeper-draft-{did}.json"
    if not os.path.exists(path):
        old = f"{build.DATA}/draft_{did}.json"
        d = json.load(open(old)) if os.path.exists(old) else dict(meta=build.get(f"/draft/{did}"), picks=build.get(f"/draft/{did}/picks"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(d, open(path, "w"))
    d = json.load(open(path))
    teams = {}
    for p in sorted(d["picks"], key=lambda p: p["pick_no"]):
        t = build.SHEET_NAME.get(users.get(p["picked_by"]), users.get(p["picked_by"]))
        teams.setdefault(t, []).append(dict(who(p["player_id"]), rnd=p["round"], pick=p["pick_no"]))
    order = {build.SHEET_NAME.get(users.get(u), users.get(u)): s for u, s in (d["meta"].get("draft_order") or {}).items()}
    return teams, order, []


def from_adds(w, team, users):
    """Players added in week w's transactions, minus mistakes and in-week injury replacements."""
    notes, adds, gone = [], {}, set()
    evts = sorted(tx(w), key=lambda x: x["created"])
    for x in evts:
        for pid, rid in (x.get("adds") or {}).items():
            t = team[rid]
            if x.get("drops") and any(team[r] == t for r in x["drops"].values()) and x["type"] == "free_agent":
                out = [who(p)["name"] for p, r in x["drops"].items() if team[r] == t]
                notes.append(f"{t}: {who(pid)['name']} came in for {', '.join(out)}, so {', '.join(out)} is counted as the pick")
                adds.setdefault(t, {})[pid] = dict(who(pid), swap_for=out)
                continue
            adds.setdefault(t, {})[pid] = dict(who(pid), at=x["created"], kind=x["type"])
            gone.discard((t, pid))      # re-added, so it stands
        for pid, rid in (x.get("drops") or {}).items():
            t = team[rid]
            a = adds.get(t, {}).get(pid)
            swap = x.get("adds") and any(team[r] == t for r in x["adds"].values())
            if a and "at" in a and not swap and x["created"] - a["at"] < 20 * 60 * 1000:
                gone.add((t, pid))      # added then removed within minutes: a slip or a commissioner fix
    rosters = {team[m["roster_id"]]: m.get("players") or [] for m in build.load(f"m{w}")}
    teams = {}
    for t in set(rosters) | set(adds):
        picks = [a for pid, a in adds.get(t, {}).items() if (t, pid) not in gone and "swap_for" not in a]
        for pid in rosters.get(t, []):
            if pid not in adds.get(t, {}):
                picks.append(dict(who(pid), carried=True))
        teams[t] = picks
    for (t, pid) in sorted(gone):
        notes.append(f"{t}: {who(pid)['name']} added then removed within minutes, ignored")
    return teams, {}, notes


def sheet_order():
    """Draft slot per week from the sheet: Next Draft Pick (column N) of week w is the slot for week w + 1."""
    import openpyxl
    ws = openpyxl.load_workbook(f"{build.HERE}/sheet/ponyleague-2026.xlsx", data_only=True)["Scores"]
    order = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] and r[1] and r[13]:
            order.setdefault(int(r[0]) + 1, {})[r[1].lstrip("@")] = int(r[13])
    return order


def all_drafts(upto):
    users = {u["user_id"]: u["display_name"] for u in build.load("users")}
    team = {r["roster_id"]: build.SHEET_NAME.get(users[r["owner_id"]], users[r["owner_id"]]) for r in build.load("rosters")}
    out, order, links = {}, sheet_order(), draft_links()
    for w in range(1, upto + 1):
        if w in links:
            teams, _, notes = from_draft(links[w], users)
            src = "Sleeper draft"
        else:
            teams, _, notes = from_adds(w, team, users)
            src = "rebuilt from adds"
        o = dict(order.get(w, {}))
        if w in links:
            got = from_draft(links[w], users)[1]
            for t, s in got.items():
                if t in o and o[t] != s:
                    notes.append(f"{t}: picked {s} in Sleeper's draft, the sheet says {o[t]}")
            o.update({t: s for t, s in got.items() if t})
        if w == 1:
            left = set(range(1, 11)) - set(o.values())
            if len(left) == 1 and "Haz" in teams and "Haz" not in o:
                o["Haz"] = left.pop()      # Callumkb, who has since left the league
        out[w] = dict(teams={t: v for t, v in teams.items() if t}, order=o, notes=notes, src=src)
    return out


if __name__ == "__main__":
    upto = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    D = all_drafts(upto)
    for w, d in D.items():
        print(f"\n== Week {w} ({d['src']})")
        for t in sorted(d["teams"], key=lambda t: d["order"].get(t, 99)):
            ps = d["teams"][t]
            print(f"  {d['order'].get(t, ''):>2} {t:15} {len(ps)}: " + ", ".join(f"{p['name']} {p['pos']}" + (" (r%d)" % p["rnd"] if "rnd" in p else "") + (" [no NFL team]" if not p["nfl"] else "") for p in ps))
        for n in d["notes"]:
            print("     note:", n)
