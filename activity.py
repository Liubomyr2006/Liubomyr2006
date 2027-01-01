import os
import json
from collections import Counter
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

def render(days, commits, stars, langs, date):
    langs = Counter({k:v for k,v in langs.items() if k.casefold() != "rust" and v > 0})
    svg = panel(600)+label(30,39,'01   /   GITHUB ACTIVITY',17,red,700)+label(635,39,f'365 DAYS   /   {date} UTC',16,grey)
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
    svg += label(30,298,'02   /   CONTRIBUTION CITY',17,red,700)+label(737,298,'1 BLOCK = 1 DAY',16,grey)
    peak = max(1,max(days))
    for i,n in enumerate(days):
        week,row = divmod(i+6,7)
        x,y = 119+15.2*week-13*row, 429+0.69*week+6*row
        h = round(2+104*(n/peak)**.65, 1)
        colors = ('#c42d42','#72172c','#ff6572') if n else ('#30323d','#21232d','#414452')
        svg += f'<g transform="translate({x:.1f} {y:.1f})"><path fill="{colors[0]}" d="M-12 5l14 .7v-{h}l-14 -.7Z"/><path fill="{colors[1]}" d="M2 5.7l12 -5v-{h}l-12 5Z"/><path fill="{colors[2]}" d="M0 -{h}l14 .7 -12 5 -14 -.7Z"/></g>'
    svg += label(30,539,'03   /   TOP LANGUAGES BY CODE SIZE',16,red,700)
    if not langs:
        svg += label(30,576,'No language data yet',17,grey)
    for i,(name,n) in enumerate(langs.most_common(4)):
        svg += label(30+227*i,576,f'{name[:12]} {100*n/sum(langs.values()):.1f}%',17)
    return svg+'</svg>'

if __name__ == '__main__':
    Path(__file__).with_name('assets').joinpath('activity.svg').write_text(render(*fetch()),encoding='utf8')
