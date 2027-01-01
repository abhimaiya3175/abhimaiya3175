"""Draw stats for public repositories. Run from the repository root with Python 3.11+."""
import json
import os
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

USER = "abhimaiya3175"
DAYS = 90
DAY = timedelta(days=1)
BG, WHITE, DIM, LINE = "#101933", "#f6f8ff", "#bdcce5", "#2b3b59"
GREEN, GOLD, BLUE, LILAC = "#61edc6", "#ffcb75", "#8aceff", "#b4acff"

def pages(path, **params):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    page = 1
    while True:
        url = "https://api.github.com/" + path + "?" + urlencode(dict(params, per_page=100, page=page))
        for attempt in range(3):
            try:
                with urlopen(Request(url, headers=headers), timeout=30) as r:
                    rows = json.load(r)
                break
            except HTTPError as e:
                if e.code == 409 and path.endswith("/commits") and b"empty" in e.read().lower():
                    return
                if e.code < 500 or attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        if not isinstance(rows, list):
            raise ValueError("Invalid GitHub API response")
        yield from rows
        if len(rows) < 100:
            return
        page += 1

def fetch(end):
    start = end - (DAYS-1)*DAY
    repos = []
    for repo in pages(f"users/{USER}/repos", type="owner", sort="full_name"):
        if repo["private"] or repo["owner"]["login"].lower() != USER:
            continue
        repo["dates"] = []
        repos.append(repo)
        if not repo.get("pushed_at") or repo["pushed_at"][:10] < start.isoformat():
            continue
        path = f"repos/{USER}/{quote(repo['name'],safe='')}/commits"
        for item in pages(path, sha=repo["default_branch"], since=f"{start}T00:00:00Z"):
            commit = item["commit"]
            if ((item.get("author") or {}).get("login") == "github-actions[bot]" and
                    commit["message"].splitlines()[:1] == ["Refresh public profile graphics"]):
                continue
            repo["dates"].append(commit["committer"]["date"][:10])
    if not repos:
        raise RuntimeError("No public repositories returned. Keeping previous graphics.")
    return repos

def measure(repos, end):
    days = [end - i*DAY for i in reversed(range(DAYS))]
    counts = Counter(d for repo in repos for d in repo["dates"])
    values = [counts[d.isoformat()] for d in days]
    # An empty, unfinished UTC day does not break yesterday's streak.
    best = run = 0
    for v in (values if values[-1] else values[:-1]):
        run = run + 1 if v else 0
        best = max(best,run)
    langs = Counter(r.get("language") or "Other" for r in repos)
    labels = sorted(((k,v) for k,v in langs.items() if k != "Other"),key=lambda a:(-a[1],a[0]))[:5]
    if rest := len(repos)-sum(n for _,n in labels):
        labels.append(("Other",rest))
    return dict(days=days,values=values,active=sum(v>0 for v in values),commits=sum(values),
                best=best,current=run,stars=sum(r["stargazers_count"] for r in repos),
                count=len(repos),languages=labels)

def rect(x,y,w,h,fill,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'

def text(x,y,label,size=16,color=WHITE,weight=400,anchor="start",mono=False):
    font = "Courier New,monospace" if mono else "Arial,Helvetica,sans-serif"
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" font-family="{font}" text-anchor="{anchor}">{escape(str(label))}</text>')

def svg(w,h,title,body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<title>{escape(title)}</title>'+rect(0,0,w,h,BG,14)+body+'</svg>\n')

def summary(m,mobile):
    w,h = (390,168) if mobile else (900,104)
    cols = 2 if mobile else 4
    s = ""
    for i,(key,label,c) in enumerate([("count","Public repos",GREEN),("stars","Stars received",GOLD),
                                     ("commits","Commits · 90d",BLUE),("active","Active days · 90d",LILAC)]):
        x = w*(i%cols+.5)/cols
        y = (i//cols)*84
        s += text(x,y+(39 if mobile else 49),f"{m[key]:,}",31 if mobile else 37,c,700,"middle")
        s += text(x,y+(63 if mobile else 77),label,15 if mobile else 17,DIM,400,"middle")
        if i%cols:
            s += rect(x-w/cols/2,y+19,1,46 if mobile else 66,LINE)
    if mobile:
        s += rect(16,84,358,1,LINE)
    return svg(w,h,"Public repository statistics",s)

def activity(m,mobile):
    w,h = (390,525) if mobile else (900,302)
    x=21 if mobile else 30
    days,values=m["days"],m["values"]
    end = days[-1]
    start = days[0]
    first = start.strftime("%d %b" if start.year == end.year else "%d %b %Y")
    stamp = f'{first} – {end:%d %b %Y} UTC'
    s = text(x,34,"COMMIT ACTIVITY",16,GREEN,700,mono=True)
    s += text(x,59,stamp,15,DIM)
    # Each column is a Monday-to-Sunday week. Empty edge dates stay blank.
    offset=start.weekday()
    step=19 if mobile else 20
    left=x+42
    for idx in (0,2,4,6):
        s += text(x,91+idx*step,["Mon","","Wed","","Fri","","Sun"][idx],14,DIM)
    for i,(d,n) in enumerate(zip(days,values)):
        col,row=divmod(i+offset,7)
        c = "#24334e" if not n else "#21695f" if n<=2 else "#2da88b" if n<=5 else GREEN
        px,py=left+step*col,78+row*step
        s += f'<g><title>{d} · {n} commits</title>'+rect(px,py,step-4,step-4,c,3)
        if d == end:
            s += f'<rect x="{px-1}" y="{py-1}" width="{step-2}" height="{step-2}" rx="4" fill="none" stroke="{WHITE}" stroke-width="1.5"/>'
        s += '</g>'
    if not mobile:
        s += rect(453,24,1,h-48,LINE)
    y=230 if mobile else 239
    gap=119 if mobile else 137
    s += text(x,y,"Commits today",15,DIM)+text(x,y+29,f"{values[-1]:,}",23,GREEN,700)
    for j,(key,label) in enumerate([("current","Current streak"),("best","Best streak")],1):
        n=m[key]
        s+=text(x+j*gap,y,label,15,DIM)+text(x+j*gap,y+29,f'{n} day'+('s' if n!=1 else ''),23,WHITE,700)
    if mobile:
        s+=rect(21,281,348,1,LINE)
    x,y=(21,311) if mobile else (486,34)
    s+=text(x,y,"PRIMARY LANGUAGES",16,GOLD,700,mono=True)
    s+=text(x,y+25,"Public repositories by main language",15,DIM)
    largest=max(n for _,n in m["languages"])
    for i,(name,n) in enumerate(m["languages"]):
        ypos=y+58+i*(27 if mobile else 34)
        color=[BLUE,GREEN,GOLD,LILAC,"#fb9c87","#93a6c4"][i]
        label={"Jupyter Notebook":"Jupyter"}.get(name,name)
        if len(label)>15:
            label=label[:14]+"…"
        length= w-x-(28 if mobile else 40)-143
        s+=text(x,ypos,label,15,WHITE)
        s+=rect(x+118,ypos-11,length,10,LINE,5)
        s+=rect(x+118,ypos-11,round(length*n/largest,1),10,color,5)
        s+=text(w-(22 if mobile else 32),ypos,n,16,color,700,"end")
    return svg(w,h,"Commit calendar and primary languages",s)

def render(repos,end,dest=Path("assets")):
    m=measure(repos,end)
    for name,draw in (("summary",summary),("activity",activity)):
        for mobile in (False,True):
            suffix="-small" if mobile else ""
            (dest/f"{name}{suffix}.svg").write_text(draw(m,mobile),encoding="utf-8")
    return m

def main():
    end=datetime.now(timezone.utc).date()
    render(fetch(end),end)

if __name__ == "__main__":
    main()
