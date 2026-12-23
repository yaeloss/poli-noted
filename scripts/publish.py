"""Resolve a bounded batch. Never log response bodies or authentication headers."""
import datetime as dt
import json, os, re, subprocess, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from refresh import LATEST, STATE, seed, load, assemble
from names import apply_display_names

ACCOUNTS=Path('scripts/accounts.json')
BUDGET=Path('scripts/budget.json')

def save(path,obj):
    path.parent.mkdir(exist_ok=True)
    options={'separators':(',',':')} if path==LATEST else {'sort_keys':True,'indent':2}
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
    if len(targets)>100 or any(not t.isdigit() for t in targets):
        raise ValueError('Invalid batch')
    if targets and not budget.get('paused') and budget.get('postDay','')<today:
        reserve(budget,'postDay',today)
        try:
            results=lookup('tweets',{'ids':','.join(targets),'tweet.fields':'author_id'})
        except (OSError,LookupError) as error:
            print('::warning::X unavailable. Publishing free matches only.',type(error).__name__)
            reserve(budget,'paused',True)
            results=None
        users={uid:h for h,uid in accounts.items()}
        for p in results or []:
            if p['id'] in targets and p['author_id'] in users:
                state['matched'][p['id']]=users[p['author_id']]
        if results is not None:
            state['checked']=sorted(set(state.get('checked',[]))|set(targets))
    assemble(data,work['notes'],state['matched'])
    apply_display_names(data)
    data['meta']['mappedAccounts']=len(accounts)
    save(STATE,state)
    save(LATEST,data)
    push('Refresh Community Notes for '+data['meta']['dataDate'],STATE,LATEST)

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
    if budget.get('paused') and os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch':
        raise SystemExit('X authorization or lookup failed. Check the bearer token and credits.')
