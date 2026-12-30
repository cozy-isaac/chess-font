"""Play on the page in Chrome at two sizes and save screenshots. Serve the page first (make serve).
usage: python3 tools/try_page.py http://localhost:8000/ shots
setup: pip install playwright && playwright install chromium"""
import os
import sys,time
from playwright.sync_api import sync_playwright
url,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get("CHROME"))
    for n,w,h,sch in (("d",1200,860,"light"),("p",390,800,"dark")):
        t=b.new_page(viewport={"width":w,"height":h},color_scheme=sch); log=[]; t.on("console",lambda m:log.append(m.text)); t.on("pageerror",lambda e:log.append(str(e))); t.goto(url)
        t.wait_for_selector("form.wasm",timeout=15000); t.screenshot(path=f"{out}/{n}0.png")
        say=lambda:t.evaluate("document.getElementById('live').textContent")
        def typed(s):
            t.keyboard.type(s); a=time.time(); t.wait_for_timeout(60)
            t.wait_for_function("v=>window.__v!==v&&document.getElementById('live').textContent&&!document.getElementById('live').textContent.includes('thinking')",arg=None); t.wait_for_timeout(700); return say()
        t.locator("#game").focus(); print(n,"e2e4:",typed("e2e4")); print("  g1f3:",typed("g1f3")); t.keyboard.type("f1"); t.wait_for_timeout(400); t.screenshot(path=f"{out}/{n}1.png",full_page=True)
        t.keyboard.press("Backspace"); t.keyboard.press("Backspace"); t.locator("#strength").fill("10"); t.wait_for_timeout(300); print("  slider clears:",repr(t.locator("#game").input_value()),t.evaluate("document.getElementById('axis').textContent"),say()); t.locator("#game").focus(); print("  at 10:",typed("e2e4")); print("  trap:",typed("e1e3"))
        print("  sideways:",t.evaluate("document.documentElement.scrollWidth-innerWidth"),"errors:",log)
