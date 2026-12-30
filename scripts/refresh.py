"""Daily public snapshot importer. Standard library only, no API credentials."""
import collections, csv, datetime as dt, json, os, shutil, tempfile, time
from pathlib import Path
import urllib.request, urllib.error, zipfile
from names import apply_display_names

BASE = '2026-12-22'
LATEST = Path('data/latest.json')
STATE = Path('scripts/state.json')
DAILY_POST_LOOKUPS = 500
def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default

def seed():
    return apply_display_names(json.loads(Path('index.html').read_text().split('id="congress-data" type="application/json">')[1].split('</script>')[0]))

def download(url, dest):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=100) as response, dest.open('wb') as out:
                shutil.copyfileobj(response,out)
            return True
        except urllib.error.HTTPError as e:
            if e.code==404:
                return False
            if attempt==2:
                raise
        except OSError:
            if attempt==2:
                raise
        time.sleep(3)
    raise RuntimeError('Download failed')

def fetch(root, previous):
    today = dt.datetime.now(dt.timezone.utc).date()
    for delta in range(8):
        day=today-dt.timedelta(days=delta)
        if day.isoformat()<=previous:
            return None
        base=f'https://ton.twimg.com/birdwatch-public-data/{day:%Y/%m/%d}'
        for kind in ('noteStatusHistory','notes'):
            for i in range(100):
                name=f'{kind}-{i:05}.zip'
                if not download(f'{base}/{kind}/{name}',root/name):
                    break
            if i==0:
                if kind=='notes':
                    raise RuntimeError('Snapshot missing notes')
                break
        else:
            return day.isoformat()
    return None

def records(root,kind,fields):
    files=sorted(root.glob(kind+'-*.zip'))
    if not files:
        raise ValueError('Missing '+kind)
    for path in files:
        with zipfile.ZipFile(path) as archive:
            with archive.open(path.stem+'.tsv') as data:
                headers=data.readline().decode('utf-8-sig').strip().split('\t')
                idx=[headers.index(k) for k in fields]
                for line in data:
                    row=line.rstrip(b'\r\n').split(b'\t')
                    if len(row)!=len(headers):
                        raise ValueError('Malformed row in '+path.name)
                    yield tuple(row[i] for i in idx)

def day(ms):
    return dt.datetime.fromtimestamp(int(ms)/1000,dt.timezone.utc).date().isoformat()

def scan(root,meta):
    helpful={}
    for nid,status,changed in records(root,'noteStatusHistory',['noteId','currentStatus','timestampMillisOfCurrentStatus']):
        if status==b'CURRENTLY_RATED_HELPFUL':
            helpful[nid]=int(changed or 0)
    bypost=collections.defaultdict(list)
    total=0
    fields=['noteId','tweetId','classification','createdAtMillis','summary']
    for nid,tid,category,created,text in records(root,'notes',fields):
        total+=1
        if nid in helpful and category==b'MISINFORMED_OR_POTENTIALLY_MISLEADING' and tid.isdigit():
            bypost[tid.decode()].append((helpful[nid],nid.decode(),day(created),text.decode()))
    print('Notes:',total,'Helpful:',len(helpful),'Distinct posts:',len(bypost))
    if total < meta['xTotalNotes']*.999 or len(helpful)<meta['xTotalCrhNotes']*.95:
        raise ValueError('Incomplete archive, refusing to publish')
    return bypost, total, len(helpful)

def free_authors(root,targets,users):
    matches={}
    months={n[2][:7] for tid in targets for n in targets[tid]}
    for month in sorted(months):
        path=root/(month+'.csv')
        url='https://raw.githubusercontent.com/travisbrown/birdwatch/main/data/notes/'+month+'.csv'
        if not path.exists() and not download(url,path):
            continue
        with path.open() as f:
            for row in csv.DictReader(f):
                tid,uid=row['Tweet ID'],row['User ID']
                if tid in targets and uid.isdigit():
                    matches[tid]=users.get(uid)
    return matches

def assemble(data,by_post,known,post_cutoff=None):
    roster={h:m for m in data['members'] for h in m['ac']}
    posts=[]
    for tid,h in known.items():
        if tid not in by_post or h not in roster:
            continue
        m=roster[h]
        notes=[dict(id=nid,d=d,s=text) for _,nid,d,text in sorted(by_post[tid],key=lambda x:x[1])]
        first=notes[0]
        post_date=day((int(tid)>>22)+1288834974657)
        if post_cutoff and post_date>=post_cutoff:
            continue
        post={k:m[k] for k in ('b','p','st','c')}
        post.update(tid=tid,h=h,d=post_date,nd=first['d'],
                    nid=first['id'],s=first['s'],n=len(notes))
        if len(notes)>1:
            post['allNotes']=notes
        posts.append(post)
    if len(posts)<len(data['posts'])*.95:
        raise ValueError('Unexpected drop in matched posts')
    data['posts']=sorted(posts,key=lambda p:int(p['tid']),reverse=True)
    for m in data['members']:
        group=[p for p in posts if p['b']==m['b']]
        m.update(np=len(group),cn=sum(p['n'] for p in group),ld=max((p['d'] for p in group),default=''))

def prepare(root,work):
    data=apply_display_names(load(LATEST,seed()))
    meta=data['meta']
    date=fetch(root,meta['dataDate'])
    if not date:
        print('No newer snapshot available')
        return
    by_post,total,count=scan(root,meta)
    state=load(STATE,{})
    known=state.setdefault('matched',{})
    known.update({p['tid']:p['h'] for p in data['posts']})
    seen=set(state.get('checked',[]))
    # Revisit pending IDs when the monthly attribution archive catches up.
    candidates={tid:notes for tid,notes in by_post.items() if tid not in known and
                max(day(n[0]) for n in notes)>='2026-12-20'}
    accounts=load(Path('scripts/accounts.json'),{})
    free=free_authors(root,candidates,{uid:h for h,uid in accounts.items()})
    known.update({t:h for t,h in free.items() if h})
    pending=sorted(set(candidates)-set(free)-seen,key=int,reverse=True)
    targets=pending[:DAILY_POST_LOOKUPS]
    relevant=set(known)|set(targets)
    meta.update(dataDate=date,xTotalNotes=total,xTotalCrhNotes=count)
    work.write_text(json.dumps(dict(data=data,state=state,targets=targets,pending=len(pending),
                                    notes={t:by_post[t] for t in relevant if t in by_post})))
    print('Unresolved candidates:',len(pending),'Selected:',len(targets))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        prepare(Path(tmp),Path(os.environ['RUNNER_TEMP'])/'batch.json')
