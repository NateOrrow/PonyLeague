"""Turns docs/latest.json into a Discord webhook message: next week's draft board."""
import json, os, sys

role = os.environ.get("ROLE", "").strip()   # numeric role ID; mentions only ping from message content, never from an embed
if role and not role.isdigit():
    sys.exit(f"DISCORD_ROLE_ID must be the numeric role ID, not {role!r}")

d = json.load(open(sys.argv[1]))
width = max(len(t) for _, t, _ in d["draft"])
board = "\n".join(f"{p:>2}  {t:<{width}}  {s:6.2f}" for p, t, s in d["draft"])
links = []
if d.get("draft_url"):
    links.append(f"[Open the draft on Sleeper]({d['draft_url']})")
links.append(f"[Week {d['week']} round-up]({d['page']})")
print(json.dumps({
    "username": "PonyLeague",
    "content": f"<@&{role}> the week {d['next_week']} draft order is in" if role else "",
    "allowed_mentions": {"parse": [], "roles": [role] if role else []},
    "embeds": [{
        "title": f"Week {d['next_week']} draft order",
        "url": d.get("draft_url") or d["page"],
        "color": 0xD7261E,
        "description": f"```\n{board}\n```\nLowest score in week {d['week']} picks first.\n\n" + "  ·  ".join(links),
        "footer": {"text": d["headline"]},
    }],
}))
