from playwright.sync_api import sync_playwright
U="https://dewetjnr1-lgtm.github.io/forklift-checks/"
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome"); c=b.new_context(viewport={"width":375,"height":812})
    pg=c.new_page(); pg.goto(U); pg.wait_for_selector("#who")
    pg.wait_for_function("navigator.serviceWorker.controller||navigator.serviceWorker.ready.then(()=>true)")
    pg.reload(); pg.wait_for_selector("#who")
    print("controlled:", pg.evaluate("!!navigator.serviceWorker.controller"))
    print("manifest:", pg.evaluate("fetch('manifest.webmanifest').then(r=>r.status)"))
    c.set_offline(True); pg.reload(); pg.wait_for_timeout(2500)
    print("offline shell loads:", "FORKLIFT" in pg.inner_text("body").upper(), "|", pg.inner_text("body")[:120].replace("\n"," "))
    b.close()
