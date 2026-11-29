import os, json, html, re, datetime as dt
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
USER="aknycL44"
ROOT=Path(__file__).resolve().parents[1]
TODAY=dt.datetime.now(dt.timezone.utc).date()
START=TODAY-dt.timedelta(days=364)
headers={"Accept":"application/vnd.github+json","User-Agent":"profile-refresh"}
if os.getenv("GITHUB_TOKEN"): headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
def api(path):
    with urlopen(Request("https://api.github.com"+path,headers=headers),timeout=40) as r:
        return json.load(r)
def pages(path, **params):
    for p in range(1,1001):
        batch=api(path+"?"+urlencode(dict(params,per_page=100,page=p)))
        yield from batch
        if len(batch)<100: return
    raise RuntimeError("Pagination limit reached")
def esc(v): return html.escape(str(v),quote=True)
def md(v): return esc(v).replace("|","&#124;").replace("\n"," ").replace("\r"," ").replace("[","&#91;").replace("]","&#93;").replace("*","&#42;").replace(chr(96),"&#96;")
repos=[r for r in pages("/users/"+USER+"/repos",type="owner") if not r["private"] and not r["fork"] and r["name"].lower()!=USER.lower()]
repos.sort(key=lambda r:r["pushed_at"] or "",reverse=True)
days=Counter()
langs=Counter()
seen=set()
rows=[]
for r in repos:
    path="/repos/"+r["full_name"]
    ls=api(path+"/languages")
    langs.update(ls)
    if r["size"]>0:
        for c in pages(path+"/commits",sha=r["default_branch"],author=USER,since=START.isoformat()+"T00:00:00Z"):
            d=dt.datetime.fromisoformat(c["commit"]["author"]["date"].replace("Z","+00:00")).date()
            if START<=d<=TODAY and c["sha"] not in seen:
                days[d]+=1
                seen.add(c["sha"])
    desc=r["description"] or ("Browser-based Linux resource monitoring." if r["name"]=="linux-server-dashboard" else "Public project repository.")
    stack=", ".join(sorted(ls,key=ls.get,reverse=True)[:4]) or "Not detected yet"
    rows.append(f'| [**{md(r["name"].replace("_"," ").replace("-"," "))}**]({r["html_url"]}) | {md(desc)} | {md(stack)} |')
def txt(x,y,v,s=12,c="#94a3b8",a=""):
    return f'<text x="{x}" y="{y}" font-size="{s}" fill="{c}" {a}>{esc(v)}</text>'
def rect(x,y,w,h,c,rx=3,a=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}" {a}/>'
def save(name,h,parts):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{h}" viewBox="0 0 900 {h}"><defs><linearGradient id="bg" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#0b1321"/><stop offset="1" stop-color="#17172d"/></linearGradient></defs>'+rect(1,1,898,h-2,"url(#bg)",14,'stroke="#28384d"')+'<g font-family="monospace">'+''.join(parts)+'</g></svg>\n'
    (ROOT/"assets"/name).write_text(svg,encoding="utf-8")
p=[txt(25,33,"PUBLIC PROJECT ACTIVITY",17,"#e2e8f0",'font-weight="bold"'),txt(25,52,f"LAST 365 DAYS / THROUGH {TODAY}",11)]
for i,(label,num) in enumerate([("PUBLIC PROJECTS",len(repos)),("PROJECT COMMITS",sum(days.values())),("ACTIVE DAYS",len(days))]):
    x=25+i*286
    p += [rect(x,68,278,99,"#111c2c",10,'stroke="#28384d"'),txt(x+18,115,f"{num:02d}",32,"#67e8f9",'font-weight="bold"'),txt(x+18,145,label,12,"#c4b5fd")]
p += [txt(25,192,"Commit history",14,"#e2e8f0",'font-weight="bold"')]
gridstart=START-dt.timedelta(days=(START.weekday()+1)%7)
palette=["#202c40","#155e75","#0891b2","#22d3ee","#a5f3fc"]
lastmonth=None
for i in range((TODAY-gridstart).days+1):
    date=gridstart+dt.timedelta(days=i)
    if date<START: continue
    x=51+(i//7)*15; y=224+(i%7)*14
    if date.month!=lastmonth:
        p.append(txt(x,213,date.strftime("%b"),10))
        lastmonth=date.month
    p.append(rect(x,y,11,11,palette[min(days[date],4)],2))
for i,label in [(0,"S"),(2,"T"),(4,"T"),(6,"S")]: p.append(txt(25,233+i*14,label,10))
p += [txt(25,343,"Public non-fork projects / default branches / own commits only",11),txt(25,362,"Profile repository excluded; private activity is not published.",10)]
save("activity.svg",380,p)
p=[txt(25,33,"LANGUAGES IN PUBLIC PROJECTS",17,"#e2e8f0",'font-weight="bold"'),txt(25,52,"Based on GitHub language bytes (not proficiency).",11)]
total=sum(langs.values())
colors=["#22d3ee","#a78bfa","#34d399","#f59e0b","#f472b6","#94a3b8"]
items=langs.most_common(5)
if len(langs)>5: items.append(("Other",total-sum(v for _,v in items)))
if total:
    x=25
    for i,(label,value) in enumerate(items):
        w=850*value/total
        p.append(rect(x,70,w,14,colors[i],0)); x+=w
        lx=25+(i%3)*285; ly=110+(i//3)*25
        p += [rect(lx,ly-10,10,10,colors[i],2),txt(lx+17,ly,f"{label} {value/total:.1%}",12,"#e2e8f0")]
else: p.append(txt(25,85,"No language data detected yet.",13))
save("languages.svg",160,p)
readme=ROOT/"README.md"
s=readme.read_text(encoding="utf-8")
table="\n| Project | Description | Languages |\n| :--- | :--- | :--- |\n"+("\n".join(rows) if rows else "| No public projects yet | — | — |")+"\n"
updated,n=re.subn(r"(<!-- PROJECTS:START -->).*?(<!-- PROJECTS:END -->)",lambda m:m[1]+"\n"+table+"\n"+m[2],s,flags=re.S)
if n!=1: raise RuntimeError("Expected exactly one project marker pair")
readme.write_text(updated,encoding="utf-8")
print(f"Updated {len(repos)} public projects, {sum(days.values())} commits, {len(langs)} languages.")
