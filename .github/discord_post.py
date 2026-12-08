"""Turns docs/latest.json into a Discord webhook message: next week's draft board."""
import json, sys

d = json.load(open(sys.argv[1]))
width = max(len(t) for _, t, _ in d["draft"])
board = "\n".join(f"{p:>2}  {t:<{width}}  {s:6.2f}" for p, t, s in d["draft"])
links = []
if d.get("draft_url"):
    links.append(f"[Open the draft on Sleeper]({d['draft_url']})")
links.append(f"[Week {d['week']} round-up]({d['page']})")
print(json.dumps({
    "username": "PonyLeague",
    "allowed_mentions": {"parse": []},
    "embeds": [{
        "title": f"Week {d['next_week']} draft order",
        "url": d.get("draft_url") or d["page"],
        "color": 0xD7261E,
        "description": f"```\n{board}\n```\nLowest score in week {d['week']} picks first.\n\n" + "  ·  ".join(links),
        "footer": {"text": d["headline"]},
    }],
}))
