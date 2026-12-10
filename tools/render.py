"""Original SVG artwork; Python standard library only.

python tools/render.py --fetch  # Refresh public GitHub data and render.
python tools/render.py          # Render from the committed snapshot.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "tools/profile.json").read_text(encoding="utf-8"))
ASSETS = ROOT / "assets"
SNAPSHOT = ROOT / "tools/activity.json"
THEMES = {
    "day": dict(bg="#f8f5ed", panel="#ffffff", ink="#253a43", muted="#526b74", edge="#d7e2df", accent="#217c74", secondary="#bb634a", sky="#b9e1e4", far="#9dbfc1", hill="#739e97", ground="#446f65", wood="#c99b75", wall="#eee6d7", screen="#203b48", glow="#9be0cd"),
    "night": dict(bg="#101a2b", panel="#172438", ink="#e6eee9", muted="#a6bac5", edge="#304359", accent="#91dac4", secondary="#f3b18a", sky="#1d2b4b", far="#354667", hill="#293e54", ground="#203c3e", wood="#866c62", wall="#233044", screen="#101b2d", glow="#8fdbc8"),
}


def fetch_data():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GH_TOKEN or GITHUB_TOKEN to fetch GitHub data.")
    query = """query($login:String!, $cursor:String) {
      user(login:$login) {
        repositories(first:100, after:$cursor, privacy:PUBLIC, isFork:false,
                     ownerAffiliations:OWNER, orderBy:{field:NAME,direction:ASC}) {
          pageInfo { hasNextPage endCursor }
          nodes { name url stargazerCount primaryLanguage { name color }
            languages(first:20, orderBy:{field:SIZE,direction:DESC}) {
              edges { size node { name color } }
            }
          }
        }
        contributionsCollection {
          contributionCalendar { totalContributions weeks {
            contributionDays { date contributionCount }
          } }
        }
      }
    }"""
    repos, cursor, calendar = [], None, None
    while True:
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": {"login": CONFIG["login"], "cursor": cursor}}).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "kkmia417-profile"},
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.load(response)
        if payload.get("errors") or not payload.get("data", {}).get("user"):
            raise SystemExit("GitHub query failed; keeping the last successful artwork.")
        user = payload["data"]["user"]
        repos.extend(user["repositories"]["nodes"])
        calendar = user["contributionsCollection"]["contributionCalendar"]
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
    result = {"login": CONFIG["login"], "updated": datetime.now(timezone.utc).date().isoformat(), "repositories": repos, "calendar": calendar}
    validate_data(result)
    SNAPSHOT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return result


def validate_data(data):
    if data["login"] != CONFIG["login"]:
        raise ValueError("Activity snapshot belongs to a different account.")
    calendar = data["calendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    if not days or len({d["date"] for d in days}) != len(days):
        raise ValueError("Contribution calendar is empty or contains duplicate dates.")
    if any(d["contributionCount"] < 0 for d in days):
        raise ValueError("Contribution counts cannot be negative.")
    if sum(d["contributionCount"] for d in days) != calendar["totalContributions"]:
        raise ValueError("Contribution total does not match the calendar.")
    names = {r["name"] for r in data["repositories"]}
    for project in CONFIG["projects"]:
        if project["repo"] not in names:
            raise ValueError(f"Featured repository is not public: {project['repo']}")


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'


def text(x, y, value, size, fill, extra=""):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" {extra}>{escape(str(value))}</text>'


def save(name, width, height, title, body, p):
    content = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
<title id="title">{escape(title)}</title>
<style>text{{font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace}}.blink{{animation:blink 3s steps(1) infinite}}@keyframes blink{{50%{{opacity:.4}}}}@media(prefers-reduced-motion:reduce){{.blink{{animation:none}}}}</style>
{rect(1, 1, width-2, height-2, p['bg'], f'rx="16" stroke="{p["edge"]}" stroke-width="2"')}
{body}
</svg>\n'''
    ET.fromstring(content)
    (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8", newline="\n")


def pixel_number(x, y, p):
    digits = ["10010/10010/10010/11111/00010/00010/00010", "00100/01100/00100/00100/00100/00100/01110", "11111/00001/00010/00100/01000/01000/01000"]
    result = ""
    for i, digit in enumerate(digits):
        for row, line in enumerate(digit.split("/")):
            for col, bit in enumerate(line):
                if bit == "1":
                    result += rect(x+i*84+col*12+3, y+row*12+4, 12, 12, p["edge"])
                    result += rect(x+i*84+col*12, y+row*12, 12, 12, p["accent"])
    return result


def landscape(x, y, w, h, p, night):
    out = rect(x, y, w, h, p["sky"])
    out += rect(x+w-57, y+17, 24, 24, "#f8d89d")
    if night:
        out += rect(x+w-49, y+11, 23, 25, p["sky"])
        for dx, dy in [(17, 20), (58, 38), (108, 16), (142, 45), (187, 24), (244, 53)]:
            if dx < w-10:
                out += rect(x+dx, y+dy, 3, 3, "#d8e9da", 'class="blink"')
    else:
        for dx, dy in [(18, 22), (91, 43), (171, 20)]:
            if dx+40 < w:
                out += rect(x+dx, y+dy, 44, 8, "#f7f5e9") + rect(x+dx+8, y+dy-7, 22, 7, "#f7f5e9")
    for idx, (color, base) in enumerate([(p["far"], .58), (p["hill"], .76), (p["ground"], .91)]):
        for j in range(0, w, 12):
            rise = ((j//12*7+idx*11) % 9)*3
            top = y+int(h*base)-rise
            out += rect(x+j, top, min(12,w-j), y+h-top, color)
    return out


def room(p, night):
    out = '<g shape-rendering="crispEdges">'
    out += rect(534, 35, 384, 260, p["edge"]) + rect(542, 43, 368, 244, p["wall"])
    out += rect(562, 61, 224, 132, p["wood"]) + landscape(570, 69, 208, 116, p, night)
    out += rect(670, 69, 8, 116, p["wood"]) + rect(570, 125, 208, 6, p["wood"])
    out += rect(554, 193, 240, 8, p["wood"])
    out += rect(812, 113, 76, 8, p["wood"])
    for x, color, height in [(816,p["secondary"],25),(830,p["accent"],32),(844,p["far"],21)]:
        out += rect(x, 113-height, 10, height, color)
    out += rect(853, 55, 26, 26, p["bg"]) + rect(865, 60, 3, 10, p["ink"]) + rect(865, 67, 8, 3, p["ink"])
    out += rect(612, 161, 124, 76, p["ink"]) + rect(618, 167, 112, 62, p["screen"])
    for i, length in enumerate([38,65,48,76,33]):
        out += rect(628+(i%2)*8, 178+i*8, length, 3, p["glow"] if i%2==0 else p["secondary"])
    out += rect(667, 237, 14, 12, p["ink"]) + rect(640, 247, 68, 5, p["ink"])
    out += rect(574, 253, 300, 12, p["wood"]) + rect(588, 265, 12, 22, p["wood"]) + rect(850, 265, 12, 22, p["wood"])
    out += rect(748, 230, 21, 23, p["secondary"]) + rect(769, 234, 9, 12, p["secondary"]) + rect(771, 237, 4, 6, p["wall"])
    # Original sleeping pixel cat.
    out += rect(800, 240, 40, 13, p["muted"]) + rect(794, 229, 22, 21, p["muted"])
    out += rect(794, 224, 6, 6, p["muted"]) + rect(810, 224, 6, 6, p["muted"])
    out += rect(798, 237, 5, 2, p["bg"]) + rect(808, 237, 5, 2, p["bg"]) + rect(837, 233, 6, 16, p["muted"])
    out += rect(869, 184, 21, 33, p["secondary"])
    for x,y in [(877,164),(866,154),(882,145),(871,138)]:
        out += rect(x, y, 9, 23, p["accent"])
    return out+'</g>'


def banner(mode, p):
    out = text(40, 39, "PLAYER PROFILE  /  417", 13, p["muted"], 'letter-spacing="2"')
    out += pixel_number(42, 65, p)
    out += text(42, 190, "kkmia417", 30, p["ink"], 'font-weight="700"')
    out += text(42, 223, "Game Developer", 19, p["accent"])
    out += text(42, 255, "Unity / C# / Gameplay systems", 14, p["muted"]) + room(p, mode=="night")
    out += rect(42, 311, 7, 7, p["accent"], 'class="blink"')
    out += text(60, 319, "BUILDING WORLDS, ONE COMMIT AT A TIME.", 12, p["muted"])
    out += text(918, 319, "NIGHT MODE" if mode=="night" else "DAY MODE", 12, p["muted"], 'text-anchor="end"')
    save(f"banner-{mode}",960,344,"417 / kkmia417 — Game Developer. A pixel-art workspace by " + ("moonlight" if mode=="night" else "daylight"),out,p)


def project_card(project, repo, mode, p):
    out = rect(24,24,108,108,p["panel"], f'rx="12" stroke="{p["edge"]}"')
    c = p["accent"]
    if project["icon"] == "dialogue":
        out += rect(43,45,60,38,c) + rect(53,83,12,12,c)
        out += rect(57,57,32,4,p["bg"]) + rect(57,67,21,4,p["bg"]) + rect(77,91,36,16,p["secondary"])
    elif project["icon"] == "terminal":
        out += rect(42,46,72,56,c) + rect(48,52,60,44,p["panel"]) + text(53,82,">_",27,c,'font-weight="bold"')
    else:
        out += rect(43,48,70,50,c,'rx="8"') + f'<path d="M70 59 L70 87 L92 73Z" fill="{p["panel"]}"/>'
        out += rect(53,106,50,4,p["secondary"])
    out += text(156,39,project["category"],12,p["accent"],'letter-spacing="1.4"')
    out += text(156,75,project["title"],29,p["ink"],'font-weight="bold"')
    out += text(156,105,project["description"],15,p["muted"])
    language = (repo["primaryLanguage"] or {}).get("name", "Source")
    out += text(156,133,f'{language}   /   {repo["stargazerCount"]} stars',12,p["muted"])
    out += text(919,49,"↗",25,p["accent"],'text-anchor="end"')
    save(f'project-{project["repo"]}-{mode}',960,158,project["title"]+": "+project["description"],out,p)


def stack(mode, p):
    out = ""
    for row, group in enumerate(CONFIG["stack"]):
        y=28+row*119
        out += text(28,y+14,group["label"],13,p["muted"],'letter-spacing="1.4"')
        for i,(label,mark) in enumerate(group["items"]):
            x=255+i*132
            out += rect(x,y,112,88,p["panel"],f'rx="12" stroke="{p["edge"]}"')
            out += rect(x+37,y+10,38,38,p["accent"], 'rx="8"') + text(x+56,y+36,mark,19,p["bg"],'text-anchor="middle" font-weight="bold"')
            out += text(x+56,y+71,label,13,p["ink"],'text-anchor="middle"')
    save(f"stack-{mode}",960,378,"Tech stack: "+", ".join(item[0] for g in CONFIG["stack"] for item in g["items"]),out,p)


def activity(data, mode, p):
    repos = data["repositories"]
    total = data["calendar"]["totalContributions"]
    out = text(26,37,"GITHUB / AT A GLANCE",13,p["muted"],'letter-spacing="1"')
    for x,y,value,label in [(28,91,len(repos),"PUBLIC REPOS*"),(255,91,sum(r["stargazerCount"] for r in repos),"STARS*"),(28,169,total,"CONTRIBUTIONS / YEAR")]:
        out += text(x,y,f"{value:,}",36,p["accent"],'font-weight="bold"') + text(x,y+24,label,11,p["muted"])
    out += text(28,230,"*Owned, non-fork public repositories",10,p["muted"])
    save(f"stats-{mode}",470,250,"GitHub statistics for "+CONFIG["login"],out,p)
    counts, colors = Counter(), {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name=edge["node"]["name"]
            counts[name]+=edge["size"]
            colors[name]=edge["node"]["color"] or p["accent"]
    out = text(26,37,"LANGUAGES / PUBLIC CODE",13,p["muted"],'letter-spacing="1"')
    top = counts.most_common(5)
    if len(counts)>5:
        top.append(("Other",sum(counts.values())-sum(n for _,n in top)))
    total_bytes=sum(counts.values())
    x=28
    for name,size in top:
        width=414*size/total_bytes
        out += rect(round(x,2),59,round(width,2),13,colors.get(name,p["muted"]))
        x+=width
    for i,(name,size) in enumerate(top):
        y=101+i*21
        out += rect(28,y-8,7,7,colors.get(name,p["muted"])) + text(46,y,name,12,p["ink"])
        out += text(440,y,f"{size/total_bytes:.1%}",12,p["muted"],'text-anchor="end"')
    if not top:
        out += text(28,112,"No language data available yet.",14,p["muted"])
    out += text(28,230,"Code bytes, not a proficiency rating",10,p["muted"])
    save(f"languages-{mode}",470,250,"Languages by code bytes in owned public repositories",out,p)
    weeks=data["calendar"]["weeks"]
    out=text(28,37,"A YEAR OF BUILDING",13,p["muted"],'letter-spacing="1.5"') + text(930,37,f"{total:,} contributions",15,p["accent"],'text-anchor="end"')
    cell=min(15,862/len(weeks))
    palette=([p["edge"],"#b4dbce","#7abdac","#3a9785","#217c74"] if mode=="day" else [p["edge"],"#28564e","#3a8171","#69b79e","#a0e1c3"])
    for week_i,week in enumerate(weeks):
        for day in week["contributionDays"]:
            date=datetime.fromisoformat(day["date"])
            row=(date.weekday()+1)%7
            count=day["contributionCount"]
            level=0 if count==0 else 1 if count<4 else 2 if count<10 else 3 if count<20 else 4
            out+=f'<g><title>{day["date"]}: {count} contributions</title>' + rect(round(67+week_i*cell,2),67+row*16,round(cell-3,2),12,palette[level],'rx="2"')+'</g>'
    for row,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        out+=text(28,77+row*16,label,10,p["muted"])
    out+=text(28,211,f'GitHub-visible activity  /  updated {data["updated"]} UTC',11,p["muted"]) + text(762,211,"Less",10,p["muted"])
    for i,color in enumerate(palette):
        out+=rect(799+i*17,201,12,12,color,'rx="2"')
    out+=text(891,211,"More",10,p["muted"])
    save(f"contributions-{mode}",960,236,"GitHub contribution calendar: "+str(total)+" contributions",out,p)


def footer(mode,p):
    out='<g shape-rendering="crispEdges">'+landscape(16,16,928,140,p,mode=="night")
    out+=rect(764,66,4,70,p["ink"])+rect(768,66,38,20,p["secondary"])
    for x,color in [(709,p["accent"]),(680,p["secondary"])]:
        out+=rect(x,112,12,12,"#ebc9a0")+rect(x-3,124,18,15,color)
        out+=rect(x-3,139,6,8,p["ink"])+rect(x+9,139,6,8,p["ink"])
    out+='</g>'+rect(40,39,415,73,p["bg"],'rx="8"')
    out+=text(60,68,"BUILD. PLAY. REPEAT.",23,p["ink"],'font-weight="bold"') + text(60,94,"Thanks for stopping by — see you in-game.",12,p["muted"])
    save(f"footer-{mode}",960,172,"Pixel-art landscape with two adventurers at a checkpoint",out,p)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true")
    args=parser.parse_args()
    data=fetch_data() if args.fetch else json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    validate_data(data)
    ASSETS.mkdir(exist_ok=True)
    repos={r["name"]:r for r in data["repositories"]}
    for mode,p in THEMES.items():
        banner(mode,p)
        for project in CONFIG["projects"]:
            project_card(project,repos[project["repo"]],mode,p)
        stack(mode,p)
        activity(data,mode,p)
        footer(mode,p)
    print(f"Rendered {len(list(ASSETS.glob('*.svg')))} SVG assets from verified data for {data['login']}.")


if __name__=="__main__":
    main()
