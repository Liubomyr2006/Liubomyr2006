import os
import json
from collections import Counter, defaultdict
from math import sin, cos, exp
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """
query($from: DateTime!, $to: DateTime!, $cursor: String) {
  user(login:"Liubomyr2006") {
    contributionsCollection(from:$from,to:$to) {
      totalCommitContributions
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(first:50, after:$cursor, ownerAffiliations:[OWNER], privacy:PUBLIC) {
      pageInfo { endCursor hasNextPage }
      nodes { name stargazerCount isFork languages(first:25,orderBy:{field:SIZE,direction:DESC}){
        edges { size node { name } }
      } }
    }
  }
}
"""

def fetch():
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=364)).replace(hour=0,minute=0,second=0)
    args = {'from':start.strftime('%Y-%m-%dT00:00:00Z'),'to':now.strftime('%Y-%m-%dT%H:%M:%SZ'),'cursor':None}
    stars, langs = 0, Counter()
    while True:
        request = Request('https://api.github.com/graphql',
            json.dumps(dict(query=QUERY,variables=args)).encode(),
            {'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
        with urlopen(request,timeout=40) as response:
            result = json.load(response)
        if result.get('errors'):
            raise RuntimeError(result['errors'])
        user = result['data']['user']
        repos = user['repositories']
        for repo in repos['nodes']:
            stars += repo['stargazerCount']
            if not repo["isFork"] and repo["name"].lower() != "liubomyr2006":
                for edge in repo['languages']['edges']:
                    langs[edge['node']['name']] += edge['size']
        page = repos['pageInfo']
        if not page['hasNextPage']:
            break
        args['cursor'] = page['endCursor']
    activity = user['contributionsCollection']
    calendar = {day['date']:day['contributionCount']
                for week in activity['contributionCalendar']['weeks'] for day in week['contributionDays']}
    if not calendar:
        raise ValueError("Empty contribution calendar")
    days = [calendar.get((start.date()+timedelta(days=i)).isoformat(), 0) for i in range(365)]
    return days, activity['totalCommitContributions'], stars, langs, now.date()

red, white, grey = '#ff4558','#f4f4f7','#aaadba'

def panel(height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" font-family="DejaVu Sans Mono,monospace"><rect width="960" height="{height}" rx="14" fill="#101116"/>'

def label(x,y,value,size=16,color=white,weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>'

def streaks(days):
    run = best = 0
    for value in days[:-1]:
        run = run+1 if value else 0
        best = max(best,run)
    run += int(days[-1]>0)
    return run,max(best,run)

def isolines(field, level):
    """Trace a contour through a grid, joining crossings on shared cell edges."""
    links = defaultdict(list)
    for y, (upper, lower) in enumerate(zip(field, field[1:])):
        for x in range(len(upper)-1):
            a, b = upper[x], upper[x+1]
            d, c = lower[x], lower[x+1]
            if min(a,b,c,d) >= level or max(a,b,c,d) < level:
                continue
            hits = []
            if (a >= level) != (b >= level):
                hits.append((x+(level-a)/(b-a), y))
            if (b >= level) != (c >= level):
                hits.append((x+1, y+(level-b)/(c-b)))
            if (d >= level) != (c >= level):
                hits.append((x+(level-d)/(c-d), y+1))
            if (a >= level) != (d >= level):
                hits.append((x, y+(level-a)/(d-a)))
            if len(hits) == 4 and ((a+b+c+d)/4 >= level) != (a >= level):
                hits = hits[1:] + hits[:1]
            for p,q in zip(hits[::2], hits[1::2]):
                links[p].append(q)
                links[q].append(p)

    starts = [p for p in links if len(links[p]) == 1]
    for start in starts + list(links):
        if not links[start]:
            continue
        path = [start]
        while links[path[-1]]:
            p = path[-1]
            q = links[p].pop()
            links[q].remove(p)
            path.append(q)
        yield path


def terrain(days, end):
    active = [(end-timedelta(days=i), n) for i,n in enumerate(reversed(days)) if n][::-1]
    svg = label(30,298,'02   /   ACTIVITY TERRAIN',17,red,700)
    if not active:
        return svg+label(30,413,'No contributions in the past year',17,grey)
    peak_day, peak = max(active, key=lambda day:day[1])
    summary = f'PEAK  {peak_day:%d %b}  /  {peak}'.upper()
    svg += label(930-len(summary)*9.65,298,summary,16,grey)
    svg += """<defs>
<clipPath id="bounds"><rect width="900" height="216" rx="8"/></clipPath>
<pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse">
<path d="M0 36V0H36" fill="none" stroke="#27232d" stroke-width="1"/></pattern>
<style>
@keyframes tide {
  0%, 40%, 100% {stroke:#ed3049;stroke-opacity:.56}
  18% {stroke:#ff99a0;stroke-opacity:1}
}
@media (prefers-reduced-motion:no-preference) {
  .contour {animation:tide 6s ease-in-out infinite}
}
</style></defs>
<g transform="translate(30 319)" clip-path="url(#bounds)">
<rect width="900" height="216" fill="#0c0d12"/>
<rect width="900" height="216" fill="url(#grid)"/>"""
    # Horizontal distance counts active days. Monday is the top row.
    hills = []
    for i,(day,n) in enumerate(active):
        x = 450 if len(active)==1 else 42+816*i/(len(active)-1)
        hills.append((x,36+24*day.weekday(),n/peak))
    field = []
    for y in range(0,217,4):
        row = []
        for x in range(0,901,4):
            u = x + 7*sin(y/28+x/57) + 4*sin(x/19-y/36)
            v = y + 8*sin(x/39+y/43) + 3*cos(x/15+y/31)
            row.append(sum(h*exp(-((u-cx)**2+(v-cy)**2)/3450)
                           for cx,cy,h in hills))
        field.append(row)
    lowest, highest = min(map(min,field)), max(map(max,field))
    for k in range(1,33):
        level = lowest + (highest-lowest)*(k/33)**1.45
        paths = []
        for line in isolines(field,level):
            paths.append('M'+' '.join(f'{4*x:.1f},{4*y:.1f}' for x,y in line))
        width = 1.45 if k%5==0 else .9
        svg += (f'<path class="contour" fill="none" stroke="#fb4055" stroke-opacity=".8" '
                f'stroke-width="{width}" stroke-linejoin="round" style="animation-delay:{k*.14-6:.2f}s" '
                f'd="{"".join(paths)}"/>')
    svg += '</g>'
    return svg


def render(days, commits, stars, langs, date):
    langs = Counter({k:v for k,v in langs.items() if k.casefold() != "rust" and v > 0})
    svg = panel(630)+label(30,39,'01   /   GITHUB ACTIVITY',17,red,700)+label(635,39,f'365 DAYS   /   {date} UTC',16,grey)
    current,best = streaks(days)
    for i,(name,value) in enumerate(zip(['Contributions','Commits','Stars','Streak','Best streak'],[sum(days),commits,stars,current,best])):
        x = 30+i*183
        svg += label(x,82,name,17,grey)+label(x,123,f'{value:,}',34,white,700)
    weekly = [sum(days[i-6:i+1]) for i in range(7,365,7)]
    points = ' '.join(f'{30+i*900/51:.1f},{224-70*n/max(1,max(weekly)):.1f}' for i,n in enumerate(weekly))
    svg += f'<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="{red}" stop-opacity=".45"/><stop offset="1" stop-color="{red}" stop-opacity=".03"/></linearGradient></defs><polygon points="30,226 {points} 930,226" fill="url(#fade)"/><polyline points="{points}" stroke="{red}" stroke-width="2.5" fill="none"/>'
    for i in range(5):
        day = date-timedelta(days=357-round(i*357/4))
        svg += label(30+225*i-14*i,248,day.strftime('%d %b'),15,grey)
    svg += terrain(days, date)
    svg += label(30,569,'03   /   TOP LANGUAGES BY CODE SIZE',16,red,700)
    if not langs:
        svg += label(30,606,'No language data yet',17,grey)
    for i,(name,n) in enumerate(langs.most_common(4)):
        svg += label(30+227*i,606,f'{name[:12]} {100*n/sum(langs.values()):.1f}%',17)
    return svg+'</svg>'

if __name__ == '__main__':
    Path(__file__).with_name('assets').joinpath('activity.svg').write_text(render(*fetch()),encoding='utf8')
