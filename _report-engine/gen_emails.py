#!/usr/bin/env python3
# Generate personalized December (full-year 2026) performance + strategy emails for each agent.
import re, json, sys, os

HTML=os.environ.get('DASH_HTML','/home/claude/repo3/team-dashboard-prov-a7f3k9.html')
OUT=os.environ.get('OUT_JSON','/home/claude/emails_december.json')
h=open(HTML,encoding='utf-8').read()
dd=json.loads(re.search(r'id="dash-data"[^>]*>(.*?)</script>',h,re.S).group(1))
DAILY=dd['daily']; DEALS=dd['deals']; ROSTER=dd['roster']; T=dd['config']['targets']
active=[r['name'] for r in ROSTER if r.get('active')]

# Recipient config (agents + CC + from) is provided at runtime — never hard-coded here.
# AGENTS_JSON points to a JSON file: {"agents":[["rosterKey","FirstName","email"],...],"cc":[...],"from":"..."}
_cfg=json.load(open(os.environ.get('AGENTS_JSON','/home/claude/agents_config.json'),encoding='utf-8'))
AGENTS=[tuple(a) for a in _cfg['agents']]
CC=_cfg['cc']
FROM=_cfg['from']

def agg(name):
    calls=sum(r['c'] for r in DAILY if r['n']==name)
    mtg=sum(r['m'] for r in DAILY if r['n']==name)
    dl=[d for d in DEALS if d['name']==name]
    return dict(calls=calls,mtg=mtg,deals=len(dl),rev=sum(d['aed'] for d in dl))
def months_active(name): return len(set(r['d'][:7] for r in DAILY if r['n']==name))
def has_act(name):
    a=agg(name); return a['calls']>0 or a['mtg']>0 or a['deals']>0
peers=[n for n in active if has_act(n)]
N=len(peers)
def tavg(k): 
    v=[agg(n)[k] for n in peers]; return sum(v)/len(v) if v else 0
TEAM={k:tavg(k) for k in ['calls','mtg','deals','rev']}
tc=sum(agg(n)['calls'] for n in peers); tm=sum(agg(n)['mtg'] for n in peers); td=sum(agg(n)['deals'] for n in peers)
teamC2M=tm/tc if tc else 0; teamM2D=td/tm if tm else 0
def rank(name,k):
    s=sorted(peers,key=lambda n:agg(n)[k],reverse=True)
    return (s.index(name)+1) if name in s else N

def aed(v):
    v=round(v)
    if v>=1_000_000: return 'AED %.2fM'%(v/1_000_000)
    if v>=1_000: return 'AED %dK'%round(v/1000)
    return 'AED %d'%v
def num(v): return format(int(round(v)),',')

def analyze(name):
    a=agg(name); mo=max(1,months_active(name))
    c2m=a['mtg']/a['calls'] if a['calls'] else 0
    m2d=a['deals']/a['mtg'] if a['mtg'] else 0
    ranks={k:rank(name,k) for k in ['calls','mtg','deals','rev']}
    pm={k:a[k]/mo for k in ['calls','mtg','rev']}
    tgt={'calls':2000,'mtg':40,'rev':1500000}  # 2027 monthly standard
    def ratio(x,y): return (x/y) if y>0 else (2 if x>0 else 1)
    S=[]; F=[]; R=[]
    inactive = a['calls']<10 and a['mtg']<2 and a['deals']==0
    LBL={'calls':('Calls','calls'),'mtg':('Meetings','meetings'),'rev':('Revenue','revenue')}
    if not inactive:
        for k in ['calls','mtg','rev']:
            r=ratio(a[k],TEAM[k]); vsT=pm[k]/tgt[k] if tgt[k] else None
            if ranks[k]<=3 or r>=1.2 or (vsT is not None and vsT>=1):
                S.append((k,'%s is a strength'%LBL[k][0], '#%d of %d'%(ranks[k],N)))
            elif r<=0.7 or (vsT is not None and vsT<0.6):
                F.append((k,'%s is low'%LBL[k][0]))
        if a['deals']==0: F.append(('deals','No closes yet'))
        elif ranks['deals']<=3: S.append(('deals','Closing is a strength','#%d of %d'%(ranks['deals'],N)))
        if a['calls']>150:
            rc=ratio(c2m,teamC2M)
            if rc>=1.2: S.append(('c2m','Strong call\u2192meeting conversion',''))
            elif rc<=0.7: F.append(('c2m','Calls aren\u2019t converting to meetings'))
        if a['mtg']>=5:
            if a['deals']==0: F.append(('m2d','Meetings aren\u2019t closing'))
            else:
                rm=ratio(m2d,teamM2D)
                if rm>=1.2: S.append(('m2d','Strong meeting\u2192deal conversion',''))
                elif rm<=0.7 and a['mtg']>=8: F.append(('m2d','Low meeting\u2192deal conversion'))
    return dict(name=name,a=a,mo=mo,c2m=c2m,m2d=m2d,ranks=ranks,pm=pm,tgt=tgt,S=S,F=F,inactive=inactive)

# ---- email prose ----
def recommendations(an):
    ft=[f[1] for f in an['F']]; R=[]
    if 'Calls aren\u2019t converting to meetings' in ft:
        R.append(("Win the call-to-meeting ask","The volume is there; the yield isn\u2019t. Tighten your opening and qualification, and make a direct meeting-ask on every qualified call \u2014 let\u2019s review three of your recorded calls together."))
    if 'Meetings aren\u2019t closing' in ft or 'Low meeting\u2192deal conversion' in ft:
        R.append(("Sharpen the close","Work discovery depth and objection handling. Role-play your top three objections with me and shadow one of our top closers on two live meetings."))
    if 'Calls is low' in ft:
        R.append(("Lift daily activity","Rebuild the top of the funnel \u2014 set a daily call target toward the %s/month pace and track it on the board every day."%num(an['tgt']['calls'])))
    if 'No closes yet' in ft:
        R.append(("Convert the pipeline","Pick your three warmest live opportunities and build a dated action plan for each \u2014 we\u2019ll pair on the next close."))
    if 'Meetings is low' in ft:
        R.append(("Book more meetings","Meetings are where deals are made. Lift booked meetings toward the %d/month target by asking for the meeting earlier in the call."%an['tgt']['mtg']))
    if 'Revenue is low' in ft and not any(x[0] in ('Win the call-to-meeting ask','Sharpen the close') for x in R):
        R.append(("Turn activity into revenue","The effort is landing; now convert it. Focus every week on moving two live opportunities to a signed deal."))
    if not R:
        R.append(("Stretch the ceiling","You\u2019re performing at or above the team on every tracked metric \u2014 take on stretch targets and premium accounts, and help lift a newer teammate."))
    return R[:3]

def build(first,an):
    a=an['a']; name=an['name']
    is_closer=(not an['inactive']) and an['ranks']['rev']<=3 and a['rev']>0 and a['calls']<TEAM['calls']*0.4
    deals_txt='%d deal%s'%(a['deals'],'' if a['deals']==1 else 's')
    # recognition
    strong=[s for s in an['S']]
    if an['inactive']:
        rec="You\u2019re just getting started with us, and this is your baseline to build from. The whole desk is behind you \u2014 let\u2019s get you on the board in January."
        gap=None
        subj="Welcome + your January 2027 game plan \u2014 %s"%first
    else:
        tops=[]
        for k,title,extra in strong[:2]:
            if k=='calls': tops.append("**#%s on the team for calls** (%s)"%(an['ranks']['calls'],num(a['calls'])))
            elif k=='mtg': tops.append("**#%s for meetings booked** (%s)"%(an['ranks']['mtg'],num(a['mtg'])))
            elif k=='rev': tops.append("**%s in revenue** (ranked #%s)"%(aed(a['rev']),an['ranks']['rev']))
            elif k=='deals': tops.append("**%d closed deals** (#%s)"%(a['deals'],an['ranks']['deals']))
            elif k=='c2m': tops.append("one of the **best call-to-meeting conversion rates** on the floor")
            elif k=='m2d': tops.append("a **strong closing rate** on the meetings you take")
        if tops:
            rec="First, real credit for 2026: "+(" and ".join(tops))+". That\u2019s the kind of contribution that moves the whole desk."
        else:
            rec="First, thank you for the work you put in across 2026 \u2014 a full year on the floor is no small thing."
        # gap
        ft=an['F']
        gap=None
        if is_closer:
            gap="And here\u2019s the thing \u2014 you\u2019re a closer. %s from a fraction of the team\u2019s call volume means your conversion is elite. The lever for you isn\u2019t more dialling; it\u2019s feeding that ability more qualified at-bats."%aed(a['rev'])
        elif ft:
            f0=ft[0][1]
            if 'converting to meetings' in f0:
                gap="Here\u2019s the one gap that turns effort into income: **conversion.** About %.1f%% of your calls become meetings (team runs ~%.1f%%). The activity is there \u2014 we just need more of it to convert."%(an['c2m']*100,teamC2M*100)
            elif 'Meetings aren\u2019t closing' in f0 or 'meeting\u2192deal' in f0:
                gap="The one area to attack next: **the close.** You\u2019re getting in the room (%d meetings), but only %.1f%% are converting vs ~%.1f%% for the team. Tighten that and your numbers jump."%(a['mtg'],an['m2d']*100,teamM2D*100)
            elif 'Revenue is low' in f0:
                gap="The focus for next month is simple: **turn activity into revenue.** The groundwork is there \u2014 now it\u2019s about converting it into signed deals."
            elif 'Calls is low' in f0 or 'Meetings is low' in f0:
                gap="The lever for next month is **activity.** Deals start at the top of the funnel \u2014 lifting your daily calls and booked meetings is the fastest way to grow your pipeline."
            elif 'No closes yet' in f0:
                gap="The one milestone to chase in January: **your first close.** The activity is building \u2014 now let\u2019s convert a live opportunity into a signed deal."
        subj="Your 2026 performance review + January game plan \u2014 %s"%first
    if an['inactive']:
        recs=[
          ("Get on the board","Set a first-week baseline \u2014 a daily call target and your first booked meetings. Shadow a top performer on live calls from day one."),
          ("Lean on the team","Use the desk around you \u2014 ask for help early and often. Everyone here closed their first deal once."),
        ]
    elif is_closer:
        recs=[
          ("Scale your pipeline","Your close rate is your superpower \u2014 the only constraint is the volume of qualified opportunities. Double down on referrals, repeat clients and investor introductions to keep the funnel full."),
          ("Go bigger","With conversion like yours, aim up \u2014 prioritise higher-ticket listings and investor clients where each close moves the needle more."),
          ("Share the playbook","Spend time with our high-activity agents on how you close \u2014 it lifts the whole desk and marks you as a leader."),
        ]
    else:
        recs=recommendations(an)
    body=[]
    body.append("Hi %s,"%first)
    body.append("Think of this as our one-on-one in writing \u2014 your full 2026 performance review is attached.")
    body.append(rec)
    if gap: body.append(gap)
    body.append("So here\u2019s your game plan for January, built around what moves your numbers most:")
    for i,(t,d) in enumerate(recs,1):
        body.append("**%d. %s.** %s"%(i,t,d))
    if an['inactive']:
        body.append("Your charts and baseline are in the attached report. I\u2019ve also attached the 2027 targets so the standard we\u2019re all working to is clear from day one. Excited to have you \u2014 let\u2019s make January count.")
    else:
        body.append("Your full breakdown \u2014 charts, the monthly KPI tracker, and where you rank \u2014 is in the attached report, with each month flagged green where you hit target and red where you fell short. I\u2019ve also attached the 2027 targets so the bar we\u2019re all working to is crystal clear. Proud of the year \u2014 now let\u2019s make 2027 bigger.")
    body.append("Abdelrahman Rashwan\nDirector of Sales \u00b7 Provident Estate")
    return subj,"\n\n".join(body)

def esc_html(s): return s.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
def to_html(body):
    ph=[]
    for p in [x.strip() for x in body.split('\n\n') if x.strip()]:
        e=esc_html(p)
        e=re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', e)
        e=e.replace('\n','<br>')
        ph.append('<p style="margin:0 0 13px;line-height:1.6">%s</p>'%e)
    return '<div style="font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;font-size:14px;color:#1a2230;max-width:620px">'+''.join(ph)+'</div>'

out=[]
for key,first,email in AGENTS:
    an=analyze(key)
    subj,body=build(first,an)
    safe=re.sub(r'[^A-Za-z0-9]+','_',key)
    out.append(dict(roster=key,first=first,to=email,cc=CC,**{'from':FROM},subject=subj,body=body,html=to_html(body),
                    report=safe+'.pdf',
                    stats=dict(calls=an['a']['calls'],mtg=an['a']['mtg'],deals=an['a']['deals'],rev=an['a']['rev'])))
json.dump(out,open(OUT,'w'),indent=1,ensure_ascii=False)
print('generated',len(out),'emails ->',OUT)
# print a few samples
for want in ['Suzan','Abisola','Assila']:
    e=next(x for x in out if x['roster']==want)
    print('\n==================== %s  (deals=%d rev=%s) ===================='%(want,e['stats']['deals'],aed(e['stats']['rev'])))
    print('Subject:',e['subject'])
    print(e['body'])
