"""Run only against the ephemeral Supabase CLI stack at loopback."""
import os, json, uuid, secrets, base64
from urllib.request import urlopen, Request
from urllib.error import HTTPError
base='http://127.0.0.1:54321'
anon=os.environ['ANON_KEY'];service=os.environ['SERVICE_ROLE_KEY']
def api(path,method='GET',body=None,token='',admin=False,expect=None):
 headers={'apikey':service if admin else anon,'Content-Type':'application/json','Prefer':'return=representation'}
 if token or admin:headers['Authorization']='Bearer '+(token or service)
 request=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
 try:
  with urlopen(request,timeout=15) as r:code=r.status;raw=r.read()
 except HTTPError as e:code=e.code;raw=e.read()
 assert (code==expect if expect else code in (200,201,204)),(path,code,raw[:200])
 return json.loads(raw) if raw else None
def provision(role):
 suffix=uuid.uuid4().hex[:10];email=f'qa-{suffix}@example.invalid';password=secrets.token_urlsafe(32)
 a=api('/auth/v1/admin/users','POST',dict(email=email,password=password,email_confirm=True,app_metadata={'fixture_role':role}),admin=True)
 p=api('/rest/v1/hqm_personnel','POST',dict(auth_id=a['id'],code=suffix,name='QA '+role,username=suffix,role=role),admin=True)[0]
 t=signin(email,password)
 return p,t,email,password
def signin(email,password):
 return api('/auth/v1/token?grant_type=password','POST',dict(email=email,password=password))['access_token']
def emailop(token,person,address=None,expect=200):
 return api('/functions/v1/hqm-personnel-email','POST',dict(action='read' if address is None else 'save',personnel_id=person,email=address),token=token,expect=expect)
admin,at,admin_email,admin_password=provision('ADMIN');ff,ft,old,password=provision('FF')
new='qa-change-'+uuid.uuid4().hex+'@example.invalid'
emailop('',ff['id'],new,401);emailop(ft,ff['id'],new,403)
emailop(at,ff['id'],admin_email,409);assert emailop(at,ff['id'])['email']==old
emailop(at,ff['id'],new);assert emailop(at,ff['id'])['email']==new
assert signin(new,password);assert emailop(at,ff['id'],new)['unchanged']
unlinked=api('/rest/v1/hqm_personnel','POST',dict(code='QA-new',name='QA unlinked',username='qa-new',role='FF'),admin=True)[0]
added='qa-add-'+uuid.uuid4().hex+'@example.invalid';emailop(at,unlinked['id'],added)
linked=api('/rest/v1/hqm_personnel?id=eq.'+unlinked['id'],admin=True)[0]
assert linked['auth_id'] and emailop(at,linked['id'])['email']==added
audit=api('/rest/v1/hqm_audit?event=in.(auth_email_changed,auth_email_added)',admin=True)
assert len(audit)==2 and all(r['person_id']==admin['id'] for r in audit)
assert {(r['event'],r['details']['new_email']) for r in audit}=={('auth_email_changed',new),('auth_email_added',added)}
assert {r['event']:r['details']['previous_email'] for r in audit}=={'auth_email_changed':old,'auth_email_added':None}
logo='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jG1sAAAAASUVORK5CYII='
path='/rest/v1/hqm_brand?id=eq.1'
api(path,'PATCH',{'logo':logo},token=at);assert api(path)[0]['logo']==logo
api(path,'PATCH',{'logo':None},token=ft);assert api(path)[0]['logo']==logo
api(path,'PATCH',{'logo':None},token=at);assert api(path)[0]['logo'] is None
print('PASS real Auth/Edge/RLS: anonymous denial, FF denial, duplicate, change, original password login, unchanged retry, create and link, audit and central logo')

if os.getenv('RUNNER_TEMP'):
 path=os.path.join(os.environ['RUNNER_TEMP'],'hqm-fixtures.json')
 with os.fdopen(os.open(path,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600),'w') as f:
  json.dump({'admin':dict(username=admin['username'],email=admin_email,password=admin_password),'ff':dict(id=ff['id'],username=ff['username'],email=new,password=password)},f)
