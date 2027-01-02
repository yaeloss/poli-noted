"""Resolve a bounded batch. Never log response bodies or authentication headers."""
import datetime as dt
import json, os, re, subprocess, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from refresh import LATEST, STATE, seed, load, assemble, DAILY_POST_LOOKUPS
from names import apply_display_names
from sync_fallback import sync_fallback
from congress import (
    LATEST_120, START_120, apply_pending_changes, assemble_congress, drop_departed_posts,
)

ACCOUNTS=Path('scripts/accounts.json')
BUDGET=Path('scripts/budget.json')
POST_LOOKUP_BATCH=100

def save(path,obj):
    path.parent.mkdir(exist_ok=True)
    options={'separators':(',',':')} if path in (LATEST, LATEST_120) else {'sort_keys':True,'indent':2}
    path.write_text(json.dumps(obj,ensure_ascii=False,**options)+'\n')

def push(message,*paths):
    def git(*args):
        return subprocess.run(['git',*args],check=True)
    git('add',*map(str,paths))
    git('commit','-m',message)
    git('push','origin','HEAD:main')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def lookup(endpoint,params):
    url='https://api.x.com/2/'+endpoint+'?'+urllib.parse.urlencode(params)
    token=os.environ.get('X_BEARER_TOKEN','').strip().removeprefix('Bearer ').strip()
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise LookupError('Missing or malformed bearer token')
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+token})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=45) as r:
            result=json.load(r)
    except urllib.error.HTTPError as e:
        if e.code==401:
            raise PermissionError('X authentication failed (HTTP 401)') from None
        raise LookupError(f'X lookup failed with HTTP {e.code}') from None
    if not isinstance(result.get('data',[]),list) or not ('data' in result or 'errors' in result):
        raise LookupError('Unexpected X response')
    return result.get('data',[])

def reserve(budget,key,value):
    # Push before spending. A failed push or a rerun cannot double the budget.
    budget[key]=value
    save(BUDGET,budget)
    push('Reserve X API lookup allowance',BUDGET)

def reserved_posts(budget,today):
    day=budget.get('postDay','')
    if day<today:
        return []
    if day>today:
        raise ValueError('Invalid post budget')
    # A same-day reservation from the previous one-shot cap has no ID list.
    if 'posts' not in budget:
        return None
    posts=budget['posts']
    if (not isinstance(posts,list) or len(posts)>DAILY_POST_LOOKUPS or len(set(posts))!=len(posts)
            or any(not isinstance(t,str) or not t.isdigit() for t in posts)):
        raise ValueError('Invalid post budget')
    return posts

def reserve_posts(budget,today,batch):
    posts=[] if budget.get('postDay')!=today else list(budget.get('posts') or [])
    if not batch or len(batch)>POST_LOOKUP_BATCH or len(posts)+len(batch)>DAILY_POST_LOOKUPS:
        raise ValueError('Daily post lookup budget exceeded')
    if any(t in posts for t in batch):
        raise ValueError('Daily post lookup budget exceeded')
    budget['postDay']=today
    budget['posts']=posts+batch
    save(BUDGET,budget)
    push('Reserve X API lookup allowance',BUDGET)

def map_accounts(accounts,budget):
    handles={h.lower():h for m in seed()['members'] for h in m['ac']}
    # Keep the original batch order across interruptions and never re-bill a successful batch.
    roster=budget.get('queue')
    if roster is None:
        roster=sorted(h for h in handles.values() if h not in accounts and ' (' not in h)
    if len(roster)>573 or any(not re.fullmatch('[a-zA-Z0-9_]{1,15}',h) for h in roster):
        raise ValueError('Check roster before mapping')
    budget['queue']=roster
    for i in range(budget.get('mapping',0),len(roster),100):
        batch=roster[i:i+100]
        reserve(budget,'mapping',i+len(batch))
        try:
            users=lookup('users/by',{'usernames':','.join(batch)})
        except PermissionError:
            budget['mapping']=i  # 401 returned no resources
            raise
        for user in users:
            h=handles.get(user['username'].lower())
            uid=user['id']
            if h in batch and uid.isdigit() and uid not in accounts.values():
                accounts[h]=uid
        if users:
            save(ACCOUNTS,accounts)
            push('Cache public congressional account IDs',ACCOUNTS)
    print('Mapped accounts:',len(accounts))

def publish(work,accounts,budget):
    data,state=work['data'],work['state']
    targets=work['targets']
    today=dt.datetime.now(dt.timezone.utc).date().isoformat()
    if len(targets)>DAILY_POST_LOOKUPS or any(not t.isdigit() for t in targets):
        raise ValueError('Invalid batch')
    if targets and not budget.get('paused'):
        reserved=reserved_posts(budget,today)
        if reserved is not None:
            remaining=DAILY_POST_LOOKUPS-len(reserved)
            seen=set(reserved)
            todo=[t for t in targets if t not in seen][:remaining]
            users={uid:h for h,uid in accounts.items()}
            checked=set(state.get('checked',[]))
            for i in range(0,len(todo),POST_LOOKUP_BATCH):
                batch=todo[i:i+POST_LOOKUP_BATCH]
                reserve_posts(budget,today,batch)
                try:
                    results=lookup('tweets',{'ids':','.join(batch),'tweet.fields':'author_id'})
                except (OSError,LookupError) as error:
                    print('::warning::X unavailable. Publishing free matches only.',type(error).__name__)
                    reserve(budget,'paused',True)
                    break
                for p in results or []:
                    if p['id'] in batch and p['author_id'] in users:
                        state['matched'][p['id']]=users[p['author_id']]
                checked.update(batch)
            state['checked']=sorted(checked)
    assemble(data,work['notes'],state['matched'],post_cutoff=START_120)
    apply_display_names(data)
    data['meta']['mappedAccounts']=len(accounts)
    save(STATE,state)
    save(LATEST,data)
    published=[STATE,LATEST]
    current=load(LATEST_120,None)
    if current and len(data.get('members') or [])==533:
        apply_pending_changes(current,today)
        assemble_congress(current,work['notes'],state['matched'],archive=data,congress=120)
        apply_display_names(current)
        current['meta']['dataDate']=data['meta']['dataDate']
        current['meta']['xTotalNotes']=data['meta'].get('xTotalNotes')
        current['meta']['xTotalCrhNotes']=data['meta'].get('xTotalCrhNotes')
        current['meta']['mappedAccounts']=len(accounts)
        save(LATEST_120,current)
        published.extend([LATEST_120,sync_fallback(current)])
    push('Refresh Community Notes for '+data['meta']['dataDate'],*published)

if __name__=='__main__':
    accounts=load(ACCOUNTS,{})
    budget=load(BUDGET,{})
    if os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch':
        if budget.get('paused'):
            reserve(budget,'paused',False)
    if not budget.get('paused'):
        try:
            map_accounts(accounts,budget)
        except (LookupError,OSError) as error:
            print('::warning::X mapping paused.',type(error).__name__)
            reserve(budget,'paused',True)
    batch=Path(os.environ['RUNNER_TEMP'])/'batch.json'
    if batch.exists():
        publish(load(batch,{}),accounts,budget)
    else:
        current=load(LATEST_120,None)
        if current:
            today=dt.datetime.now(dt.timezone.utc).date().isoformat()
            pending_before=list(current.get('pendingChanges') or [])
            apply_pending_changes(current,today)
            if current.get('pendingChanges')!=pending_before:
                drop_departed_posts(current)
                apply_display_names(current)
                save(LATEST_120,current)
                push('Apply dated 120th Congress roster change',LATEST_120,sync_fallback(current))
    if budget.get('paused') and os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch':
        raise SystemExit('X authorization or lookup failed. Check the bearer token and credits.')
