"""Chromium uses real Auth, PostgREST and Edge endpoints on the disposable CI stack."""
import json, os, threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright, expect

creds_path=Path(os.environ['RUNNER_TEMP'])/'hqm-fixtures.json'
accounts=json.loads(creds_path.read_text())
creds_path.unlink()
root=Path(__file__).resolve().parents[1]
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=srv.serve_forever,daemon=True).start()
site=f'http://127.0.0.1:{srv.server_port}'
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--no-sandbox'])
  def start(person):
   ctx=browser.new_context()
   ctx.route('**/staging-config.js',lambda r:r.fulfill(content_type='text/javascript',body='window.HQM_STAGING = '+json.dumps({'url':'http://127.0.0.1:54321','publishableKey':os.environ['ANON_KEY']})+';'))
   p=ctx.new_page();p.clock.install();p.goto(site)
   p.locator('#username').fill(person['username']);p.locator('#email').fill(person['email']);p.locator('#password').fill(person['password'])
   p.locator('#form button[type=submit]').click()
   expect(p.locator('#panel')).to_be_visible()
   expect(p.locator('#refresh')).to_be_enabled()
   p.locator('#realnav').get_by_text('Keamanan Akun',exact=True).click()
   return p
  adm=start(accounts['admin'])
  form=adm.locator('#editor form').filter(has_text='Email Auth personel')
  form.locator('select').select_option(accounts['ff']['id'])
  expect(form.locator('input')).to_have_value(accounts['ff']['email'])
  new='browser-'+accounts['ff']['email']
  form.locator('input').fill(new);form.get_by_text('Simpan Email Auth').click()
  expect(form.get_by_role('status')).to_contain_text('tersimpan')
  adm.reload();expect(adm.locator('#dashboardRole')).to_have_text('Keamanan Akun')
  form.locator('select').select_option(accounts['ff']['id']);expect(form.locator('input')).to_have_value(new)
  ff=start({**accounts['ff'],'email':new})
  expect(ff.get_by_text('Email Auth personel',exact=True)).to_have_count(0)
  ff.locator('#editor input').first.click()
  ff.clock.fast_forward(1799000);expect(ff.locator('#panel')).to_be_visible()
  ff.clock.fast_forward(1000);expect(ff.locator('#login')).to_be_visible()
  ff.reload();expect(ff.locator('#login')).to_be_visible()
  print('PASS live Chromium: Admin changes personnel email, refresh restores protected menu, FF signs in with changed email and original password, idle logout persists after reload')
finally:srv.shutdown()
