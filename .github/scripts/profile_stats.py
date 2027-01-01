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
    start = (end - (DAYS - 1) * DAY).isoformat()
    last = end.isoformat()
    counts = Counter(d for repo in repos for d in repo["dates"] if start <= d <= last)
    return dict(count=len(repos), stars=sum(r["stargazers_count"] for r in repos),
                active=len(counts), commits=sum(counts.values()))

def rect(x,y,w,h,fill,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'

def text(x,y,label,size=16,color=WHITE,weight=400,anchor="start"):
    font = "Arial,Helvetica,sans-serif"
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

def render(repos, end, dest=Path("assets")):
    metrics = measure(repos, end)
    for mobile, filename in ((False, "summary.svg"), (True, "summary-small.svg")):
        (dest / filename).write_text(summary(metrics, mobile), encoding="utf-8")
    return metrics

def main():
    end=datetime.now(timezone.utc).date()
    render(fetch(end),end)

if __name__ == "__main__":
    main()
