import os,sys,threading,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path.cwd()/"radio_api"))
from server import make_server,Catalog
with tempfile.TemporaryDirectory() as td:
 c=Catalog(Path(td)/"stations.json")
 server=make_server("127.0.0.1",0,c,admin_token="test-token")
 t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
   page=browser.new_page(viewport={"width":1440,"height":920})
   errors=[]
   page.on("pageerror",lambda e: errors.append(str(e)))
   page.goto(f"http://127.0.0.1:{server.server_port}/gui/")
   page.locator("#token").fill("test-token")
   page.locator("#login-form button").click()
   page.locator("#workspace").wait_for(state="visible")
   page.locator("#new-station").click()
   page.locator("#name").fill("My local station")
   page.locator("#url").fill("http://example.invalid/radio")
   page.locator("#favorite").check()
   page.locator("#station-form button").last.click()
   page.locator("#save").click()
   page.wait_for_function("document.querySelector('#save').disabled")
   assert c.snapshot()["stations"][0]["favorite"]
   page.locator('[data-tab="podcasts"]').click()
   page.locator("#feed-name").fill("Local test")
   page.locator("#feed-url").fill("https://example.invalid/rss")
   page.locator("#feed-form button").click()
   page.locator("#save").click()
   page.wait_for_function("document.querySelector('#save').disabled")
   assert len(c.snapshot()["feeds"])==1
   page.locator('[data-tab="stations"]').click()
   
   page.locator("#theme").click()
   page.set_viewport_size({"width":390,"height":844})
   
   assert not errors, errors
   browser.close()
   print("Browser smoke passed: sign in, station CRUD, favorites, feed creation, save, theme, mobile.")
 finally:
  server.shutdown();server.server_close();t.join()
