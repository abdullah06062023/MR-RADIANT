"""Run with Playwright and Chromium. The isolated HTTP fixture never calls a hosted project."""
import json, os, re, threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0), partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f'http://127.0.0.1:{server.server_port}'
admin=dict(id='00000000-0000-4000-8000-000000000001',code='QA-ADMIN',name='QA Administrator',role='ADMIN',username='qa-admin',active=True)
worker=dict(admin,id='00000000-0000-4000-8000-000000000002',code='QA-FF',name='QA Field Force',role='FF',username='qa-ff')
fixture={'logo':None,'email':'','refresh':0,'logout':0}
def install(context,account):
 def route(r):
  req=r.request
  if req.url.endswith('staging-config.js'):
   return r.fulfill(content_type='application/javascript',body=f'window.HQM_STAGING={{url:"{origin}/qa",publishableKey:"fixture"}};')
  if '/qa/' not in req.url:return r.continue_()
  path=req.url.split('/qa')[1];body=req.post_data_json if req.post_data else {};status=200
  if '/auth/v1/token?' in path:
   fixture['refresh']+=int('refresh_token' in path)
   data={'access_token':'qa','refresh_token':'qa-refresh','user':{'id':account['id']}}
  elif '/auth/v1/logout' in path:fixture['logout']+=1;data={}
  elif 'hqm_brand' in path:
   if req.method=='PATCH':fixture['logo']=body['logo']
   data=[{'id':1,'logo':fixture['logo']}]
  elif 'hqm_personnel?' in path:data=[account] if 'auth_id=' in path else [admin,worker]
  elif '/functions/' in path:
   if account['role']!='ADMIN':status=403;data={'error':'Hanya Administrator.'}
   elif body['action']=='read':data={'email':fixture['email']}
   elif body['email']=='duplicate@example.invalid':status=409;data={'error':'Email sudah digunakan akun lain.'}
   else:fixture['email']=body['email'];data={'ok':True}
  else:data=[]
  r.fulfill(status=status,content_type='application/json',body=json.dumps(data))
 context.route('**/*',route)
def login(page,account):
 page.goto(origin+'/index.html')
 page.locator('#username').fill(account['username']);page.locator('#email').fill('qa@example.invalid')
 page.locator('#password').fill('test-only-password');page.locator('#form button[type=submit]').click()
 page.locator('#realnav button').first.wait_for()
def menu(page,name):page.locator('#realnav').get_by_role('button',name=name,exact=True).click()
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
  ctx=b.new_context();install(ctx,admin);p=ctx.new_page();errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)));dialogs=[]
  p.on('dialog',lambda dialog:(dialogs.append(dialog.type),dialog.dismiss()))
  p.clock.install();login(p,admin);menu(p,'Keamanan Akun')
  form=p.locator('form').filter(has_text='Email Auth personel');address=form.locator('input')
  address.fill('new@example.invalid');form.get_by_text('Simpan Email Auth').click()
  form.get_by_text('Email Auth tersimpan',exact=False).wait_for()
  p.reload();form.get_by_text('Alamat saat ini ditampilkan.').wait_for();assert form.locator('input').input_value()=='new@example.invalid'
  address.fill('duplicate@example.invalid');form.get_by_text('Simpan Email Auth').click();form.get_by_text('Email sudah digunakan akun lain.').wait_for()
  menu(p,'Pengaturan Logo')
  import base64
  png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jG1sAAAAASUVORK5CYII=')
  p.locator('#logoFile').set_input_files({'name':'test.png','mimeType':'image/png','buffer':png});p.locator('#logoSave').click()
  p.get_by_text('Logo pusat tersimpan.').wait_for()
  ctx2=b.new_context();install(ctx2,worker);q=ctx2.new_page();login(q,worker)
  assert q.locator('.headerlogo').is_visible();menu(q,'Keamanan Akun');assert q.get_by_text('Email Auth personel').count()==0
  p.reload();p.locator('#logoRemove').click();p.get_by_text('Logo pusat dihapus.').wait_for()
  q.reload();q.locator('#panel').wait_for();assert not q.locator('.headerlogo').is_visible()
  menu(p,'Keamanan Akun')
  p.locator('#editor input').first.click()
  p.clock.fast_forward(29*60000+59000);assert p.locator('#panel').is_visible()
  p.clock.fast_forward(1000);p.locator('#login').wait_for();assert p.evaluate("sessionStorage.getItem('hqm-rc32-session')") is None
  assert not dialogs and not errors,(dialogs,errors)
  p.reload();assert p.locator('#login').is_visible()
  assert fixture['refresh']>=2 and fixture['logout']>=1
  print('PASS Chromium: simulated Admin/FF, email add/read/duplicate, session refresh and menu restore, cross-context logo save/read/remove, idle 29:59/30:00, no dialogs, no restored expired session')
finally:server.shutdown()
