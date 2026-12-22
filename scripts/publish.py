"""Resolve a bounded batch. Never log response bodies or authentication headers."""
import datetime as dt
import json, os, re, subprocess, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from refresh import LATEST, STATE, seed, load, assemble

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
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['X_BEARER_TOKEN']})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=45) as r:
            result=json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f'X lookup failed with HTTP {e.code}. No automatic paid retry.') from None
    if not isinstance(result.get('data',[]),list) or not ('data' in result or 'errors' in result):
        raise SystemExit('Unexpected X response')
    return result.get('data',[])

def reserve(budget,key,value):
    # Push before spending. A failed push or a rerun cannot double the budget.
    budget[key]=value
    save(BUDGET,budget)
    push('Reserve X API lookup allowance',BUDGET)

def map_accounts(accounts,budget):
    if 'mapping' in budget:
        return
    handles={h.lower():h for m in seed()['members'] for h in m['ac']}
    missing=sorted(h for h in handles.values() if h not in accounts and ' (' not in h)
    if len(missing)>576 or any(not re.fullmatch('[a-zA-Z0-9_]{1,15}',h) for h in missing):
        raise ValueError('Check roster before mapping')
    reserve(budget,'mapping',len(missing))
    for i in range(0,len(missing),100):
        batch=missing[i:i+100]
        for user in lookup('users/by',{'usernames':','.join(batch)}):
            h=handles.get(user['username'].lower())
            uid=user['id']
            if h in batch and uid.isdigit() and uid not in accounts.values():
                accounts[h]=uid
        save(ACCOUNTS,accounts)
    print('Mapped accounts:',len(accounts))
    push('Cache public congressional account IDs',ACCOUNTS)

def publish(work,accounts,budget):
    data,state=work['data'],work['state']
    targets=work['targets']
    today=dt.datetime.now(dt.timezone.utc).date().isoformat()
    if len(targets)>100 or any(not t.isdigit() for t in targets):
        raise ValueError('Invalid batch')
    if targets and budget.get('postDay','')<today:
        reserve(budget,'postDay',today)
        results=lookup('tweets',{'ids':','.join(targets),'tweet.fields':'author_id'})
        users={uid:h for h,uid in accounts.items()}
        for p in results:
            if p['id'] in targets and p['author_id'] in users:
                state['matched'][p['id']]=users[p['author_id']]
        state['checked']=sorted(set(state.get('checked',[]))|set(targets))
    assemble(data,work['notes'],state['matched'])
    data['meta']['mappedAccounts']=len(accounts)
    save(STATE,state)
    save(LATEST,data)
    push('Refresh Community Notes for '+data['meta']['dataDate'],STATE,LATEST)

if __name__=='__main__':
    if not os.environ.get('X_BEARER_TOKEN'):
        raise SystemExit('Missing X_BEARER_TOKEN')
    accounts=load(ACCOUNTS,{})
    budget=load(BUDGET,{})
    map_accounts(accounts,budget)
    batch=Path(os.environ['RUNNER_TEMP'])/'batch.json'
    if batch.exists():
        publish(load(batch,{}),accounts,budget)
