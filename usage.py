"""Read-only local Codex telemetry. Never send transcripts, paths or account IDs to a service."""
from pathlib import Path
from datetime import datetime
import sqlite3,json,re,time,os,collections
HOME=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
def localpath(s):return str(s).removeprefix('\\\\?\\')
def short(text,n=85):
    text=str(text or '')
    text=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',text)
    text=' '.join(re.sub(r'[*#_~'+chr(96)+']','',text).split())
    if re.search(r'密码|密钥|验证码|secret|password|api.?key|bearer |sk-|https?://|[a-z]:[\\/]|[\w.-]+@[\w.-]+|(?:\d+\.){3}\d+|[a-zA-Z0-9]{28}',text,re.I):return '内容已隐藏'
    return text[:n]
def excerpt(text):
    text=short(text,140)
    return ' · '.join(s for s in re.split(r'(?<=[。！？])',text)[:2] if s)[:92]
def num(v):
    return v if isinstance(v,(int,float)) and v>=0 and v<1e15 else None
def usage(info):
    total=info.get('total_token_usage') or {}
    last=info.get('last_token_usage') or {}
    return dict(total=num(total.get('total_tokens')),inp=num(total.get('input_tokens')),
                out=num(total.get('output_tokens')),cache=num(total.get('cached_input_tokens')),
                last=num(last.get('total_tokens')),window=num(info.get('model_context_window')))
def limits(data,now):
    result={}
    for k in ('primary','secondary'):
        obj=data.get(k) or {}
        mins=obj.get('window_minutes')
        used=num(obj.get('used_percent'));end=num(obj.get('resets_at'))
        if mins in (300,10080) and used is not None and used<=100 and end and end>now:
            result[mins]=(used,end)
    return result
def parse(lines,root):
    result={'files':[]}; seen=set()
    def file(raw,kind):
        raw=localpath(raw)
        if not raw or raw.startswith(('//','\\\\')) or '://' in raw:return
        p=Path(raw)
        if not p.is_absolute():p=root/p
        if any(s in p.parts for s in ('.git','.venv','.pio','__pycache__','node_modules')):return
        if p.name.startswith('.') or re.search('secret|password|credential|\\.pem$|\\.key$',p.name,re.I):return
        if str(p) not in seen and len(result['files'])<12:
            seen.add(str(p));result['files'].append((p,kind))
    for line in reversed(lines):
        if b'"event_msg"' not in line[:190]:continue
        try:r=json.loads(line);a=r['payload'];typ=a.get('type')
        except (ValueError,TypeError,KeyError,AttributeError):continue
        if typ=='token_count':
            if a.get('info') and 'total' not in result:result.update(usage(a['info']))
            lim=a.get('rate_limits') or {}
            if lim.get('limit_id')=='codex' and 'rates' not in result:
                result['rates']=lim
                result['stamp']=r.get('timestamp','')
        if typ=='task_complete':
            answer=a.get('last_agent_message') or ''
            if answer and not result.get('summary'):result['summary']=excerpt(answer)
            for link in re.findall(r'\]\(([^)\n]+)\)',answer):file(link,'link')
        if typ=='item_completed':
            item=a.get('item') or {}
            if item.get('type')=='FileChange' and item.get('status')=='completed':
                changes=item.get('changes') or {}
                if isinstance(changes,dict):
                    for k,v in changes.items():
                        if isinstance(v,dict) and str(v.get('type','')).lower() not in ('delete','deleted'):
                            file(v.get('move_path') or k,'edit')
            if item.get('type')=='AgentMessage' and not result.get('summary'):
                msg=item.get('content') or []
                if isinstance(msg,list):msg=' '.join(x.get('text','') for x in msg if isinstance(x,dict))
                if isinstance(msg,str):result['summary']=excerpt(msg)
    return result

class Feed:
    def __init__(self,home=HOME):
        self.home=home
        self.cache={}
        self.active=None
        self.account=None
    def read(self,row):
        p=Path(localpath(row['rollout_path']))
        try:
            if not p.resolve().is_relative_to((self.home/'sessions').resolve()):return {}
            st=p.stat(); key=(st.st_size,st.st_mtime_ns)
            if self.cache.get(p,(None,))[0]==key:return self.cache[p][1]
            with p.open('rb') as f:
                f.seek(max(0,st.st_size-4*1024*1024))
                v=parse(f.readlines(),Path(localpath(row['cwd'])))
            if len(self.cache)>18:self.cache.clear()
            self.cache[p]=(key,v)
            return v
        except (OSError,ValueError,TypeError):return {}
    def poll(self,title='',front=False):
        with sqlite3.connect((self.home/'state_5.sqlite').as_uri()+'?mode=ro',uri=True,timeout=.15) as db:
            db.row_factory=sqlite3.Row
            rows=list(db.execute("""SELECT id,rollout_path,name,updated_at,recency_at,tokens_used,cwd,creator_account_id
             FROM threads WHERE archived=0 AND thread_source='user' AND name IS NOT NULL AND name!=''
             ORDER BY coalesce(recency_at,updated_at) DESC,updated_at DESC"""))
        if not rows:return {}
        match=[r for r in rows if title and r['name']==title]
        if front:
            self.active=match[0]['id'] if len(match)==1 else ''
        if self.active is None:self.active=rows[0]['id']
        current=next((x for x in rows if x['id']==self.active),None)
        if current:self.account=current['creator_account_id']
        if self.account is None:self.account=rows[0]['creator_account_id']
        rows=[r for r in rows if r['creator_account_id']==self.account]
        counts=collections.Counter(x['name'] for x in rows)
        tasks=[(x['id'],x['name'],counts[x['name']]==1) for x in rows[:10]]
        v=dict(self.read(current)) if current else {}
        if current and v.get('total') is None and current['tokens_used']:v['total']=current['tokens_used']
        v.update(tasks=tasks,active=self.active,name=short(current['name']) if current else '未匹配会话')
        v['slot']=next((j+1 for j,r in enumerate(tasks) if r[0]==self.active),0)
        files=[]
        for p,kind in v.get('files',[]):
            try:
                if p.is_file():files.append((short(p.name),kind))
            except OSError:pass
        v['files']=files
        recent=[self.read(x) for x in sorted(rows,key=lambda x:x['updated_at'],reverse=True)[:4]]
        fresh=max(recent+[v],key=lambda x:x.get('stamp',''))
        v['limits']=limits(fresh.get('rates',{}),time.time())
        return v
if __name__=='__main__':
    s=Feed().poll()
    print({k:s.get(k) for k in ('total','inp','out','cache','last','window','limits','slot')})
    print('tasks',len(s['tasks']),'file count',len(s['files']),'summary length',len(s.get('summary','')))

