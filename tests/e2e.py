"""End-to-end on a 375x812 phone viewport, headless Chrome with a WebAuthn virtual authenticator.
The page under test is the LOCAL index.html served under the real GitHub Pages address (so rpID/origin match),
talking to the LIVE Supabase backend. Needs a clean forklift schema; wipe it afterwards (tests/wipe.sql).
Run:  python3 tests/e2e.py        (outputs: tests/out/*.png, register*.pdf, e2e-results.json)"""
import re, json, pathlib, sys, subprocess
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent; OUT=ROOT/"tests/out"; OUT.mkdir(exist_ok=True)
BASE="https://dewetjnr1-lgtm.github.io/forklift-checks/"; NAME="ZZ Test Face"; SUPPW="zz-e2e-pw"
TYPES={".html":"text/html",".svg":"image/svg+xml",".webp":"image/webp",".png":"image/png",".webmanifest":"application/manifest+json",".js":"text/javascript"}
results=[]
def ok(name,cond,info=""): results.append({"name":name,"ok":bool(cond),"info":str(info)}); print(("PASS " if cond else "FAIL ")+name+(" -> "+str(info) if info else ""))
def serve(route):
    path=route.request.url[len(BASE):].split("?")[0] or "index.html"; f=ROOT/path
    if f.is_file(): route.fulfill(path=str(f),content_type=TYPES.get(f.suffix,"application/octet-stream"))
    else: route.fulfill(status=404,body="no")
JS_AUDIT="""()=>{const W=innerWidth;const bad=[];
  document.querySelectorAll('button,input,select,textarea').forEach(e=>{const b=e.getBoundingClientRect();const cs=getComputedStyle(e);
    if(b.width<1||b.height<1||cs.visibility==='hidden'||cs.display==='none'||e.closest('.hidden'))return;
    if(b.height<43.5)bad.push((e.id||e.className||e.tagName)+':'+Math.round(b.height));
    if(b.height<28&&(e.closest('.tag')))bad.push('tag:'+Math.round(b.height));});
  const lum=c=>{const [r,g,b]=c.map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*r+.7152*g+.0722*b};
  const parse=s=>{const m=s.match(/rgba?\\(([^)]+)\\)/);if(!m)return null;const p=m[1].split(',').map(Number);return {rgb:p.slice(0,3),a:p.length>3?p[3]:1}};
  const bgOf=e=>{let x=e;while(x){const c=parse(getComputedStyle(x).backgroundColor);if(c&&c.a>0.9)return c.rgb;x=x.parentElement}return [255,255,255]};
  const low=[];
  document.querySelectorAll('body *').forEach(e=>{const t=[...e.childNodes].filter(n=>n.nodeType===3&&n.textContent.trim()).length;if(!t)return;const cs=getComputedStyle(e);const b=e.getBoundingClientRect();
    if(b.width<1||b.height<1||cs.visibility==='hidden'||e.closest('.hidden')||e.closest('.ov:not(.show)')||e.closest('.toast'))return;
    const fg=parse(cs.color);if(!fg)return;const bg=bgOf(e);const L1=lum(fg.rgb),L2=lum(bg);const cr=(Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
    const px=parseFloat(cs.fontSize),bold=parseInt(cs.fontWeight)>=700;const large=px>=24||(px>=18.66&&bold);
    if(cr<(large?3:4.5)){low.push((e.className||e.tagName)+' '+cr.toFixed(2)+' '+e.innerText.trim().slice(0,20))}});
  const sheet=document.querySelector('#sheet');const ovShown=document.querySelector('#ov').classList.contains('show');
  return {overflowX:document.documentElement.scrollWidth>W, sheetOverflowX:ovShown&&sheet.scrollWidth>sheet.clientWidth+1, small:bad.slice(0,8), lowContrast:[...new Set(low)].slice(0,10)}}"""
def audit(page,label):
    r=page.evaluate(JS_AUDIT)
    ok(f"layout {label}: no horizontal scroll", not r["overflowX"] and not r["sheetOverflowX"], r["overflowX"])
    ok(f"targets {label}: buttons/inputs >= 44px", not r["small"], r["small"])
    ok(f"contrast {label}: text >= WCAG AA", not r["lowContrast"], r["lowContrast"])
def shot(page,name): page.screenshot(path=str(OUT/f"{name}.png"))
def draw(page,sel):
    b=page.locator(sel).bounding_box(); x,y=b["x"],b["y"]
    page.mouse.move(x+25,y+95); page.mouse.down()
    for i in range(12): page.mouse.move(x+25+i*18,y+40+(i%3)*30)
    page.mouse.up()
def pdf_png(pdf):
    subprocess.run(["qlmanage","-t","-s","2200","-o",str(OUT),str(pdf)],capture_output=True)

with sync_playwright() as p:
    br=p.chromium.launch(channel="chrome")
    ctx=br.new_context(viewport={"width":375,"height":812},device_scale_factor=2,is_mobile=True,has_touch=True,accept_downloads=True,timezone_id="Australia/Perth",locale="en-AU",service_workers="block")
    ctx.route(re.compile(r"^"+re.escape(BASE)+r".*$"),serve)
    page=ctx.new_page(); errs=[]
    page.on("pageerror",lambda e:errs.append(str(e))); page.on("console",lambda m: errs.append(m.text) if m.type=="error" and "ERR_BLOCKED" not in m.text and "favicon" not in m.text and "status of 400" not in m.text and "offline" not in m.text.lower() and "ERR_INTERNET" not in m.text else None)
    cdp=ctx.new_cdp_session(page); cdp.send("WebAuthn.enable")
    cdp.send("WebAuthn.addVirtualAuthenticator",{"options":{"protocol":"ctap2","transport":"internal","hasResidentKey":True,"hasUserVerification":True,"isUserVerified":True,"automaticPresenceSimulation":True}})
    page.goto(BASE); page.wait_for_selector("#who"); shot(page,"01-form-empty"); audit(page,"form")
    # manifest + icons reachable
    m=page.evaluate("fetch('manifest.webmanifest').then(r=>r.json())"); ok("manifest has 3 icons + standalone", len(m["icons"])==3 and m["display"]=="standalone")
    ok("icons served", all(page.evaluate(f"fetch('{i['src']}').then(r=>r.status)")==200 for i in m["icons"]))
    # a11y basics
    ok("ribbons have aria-expanded", page.evaluate("[...document.querySelectorAll('.rib')].every(b=>b.hasAttribute('aria-expanded'))"))
    ok("name select has a label", page.evaluate("!!document.querySelector('label[for=who]')"))
    # ---- first-time supervisor setup through the UI: password, then the names list (only the supervisor can add names)
    page.click("button.link:has-text('Supervisor')"); page.wait_for_selector("#np"); shot(page,"09a-set-password"); audit(page,"first-time password")
    page.fill("#np","short"); page.click("#pg"); page.wait_for_function("document.querySelector('#perr').innerText.length>0")
    ok("password under 8 characters refused with plain message", "8" in page.inner_text("#perr"), page.inner_text("#perr"))
    page.fill("#np",SUPPW); page.click("#pg"); page.wait_for_selector("[data-tab=people]")
    page.click("[data-tab=people]"); page.wait_for_selector("#names"); page.fill("#names",NAME); page.click("#sv"); page.wait_for_selector("text=Names saved"); page.click("#cl")
    page.goto(BASE); page.wait_for_selector("#who")
    ok("name list has no 'Someone else' for operators", page.evaluate("![...document.querySelectorAll('#who option')].some(o=>o.value==='__other')"))
    # fill form with one failed item
    page.select_option("#who",NAME)
    page.click("#allOk")
    page.click("[data-rib=tynes]"); page.click("[data-set='tynes:x']"); page.select_option("[data-fault=tynes]","Crack")
    page.click("[data-tag=yes]")
    page.fill("#cPct","82"); page.fill("#cHrs","1234.5")
    page.click("[data-rib=_leak]"); page.click("[data-leak='oil:Weep']"); page.fill("[data-loc=oil]","left lift ram")
    page.evaluate("window.scrollTo(0,0)"); shot(page,"02-failed-form"); audit(page,"failed form")
    ok("submit enabled when complete", page.is_enabled("#submitBtn"), page.inner_text("#bnote"))
    # ---- OFFLINE: entries must survive, message must be plain
    ctx.set_offline(True)
    page.click("#submitBtn"); page.wait_for_selector("#pad"); draw(page,"#pad"); page.fill("#pin1","1234"); page.fill("#pin2","1234"); page.click("#pg")
    page.wait_for_function("document.querySelector('#perr').innerText.length>0")
    ok("offline: plain message shown", "signal" in page.inner_text("#perr").lower(), page.inner_text("#perr"))
    shot(page,"03a-offline"); page.click("#pc"); ctx.set_offline(False)
    ok("offline: form entries kept", page.evaluate("missing().length===0 && whoName()==='ZZ Test Face' && F.items.tynes.faults[0]==='Crack'"))
    page.goto(BASE); page.wait_for_selector("#who")
    ok("reload restores the entries (draft saved on the phone)", page.evaluate("missing().length===0 && whoName()==='ZZ Test Face' && F.items.tynes.faults[0]==='Crack'"), page.evaluate("missing().join(',')"))
    ok("a leak alone (or charger action needed) counts as a failure with tag-out question", page.evaluate("(()=>{const a=F.leaks.brake.l,c=F.charge.charger;F.leaks.brake.l='Major';const r1=isFail()&&buildPayload().payload.failure!==null;F.leaks.brake.l=a;F.charge.charger='x';const r2=isFail()&&buildPayload().payload.issues.some(x=>x.startsWith('Charger'));F.charge.charger=c;return r1&&r2})()"))
    ok("battery 999 and hours -5 refused", page.evaluate("(()=>{const a=F.charge.pct,b=F.charge.hours;F.charge.pct='999';F.charge.hours='-5';const m=missing().length>0;F.charge.pct=a;F.charge.hours=b;return m})()"))
    # ---- DAY ROLLOVER + someone-else-finished (client reacts when the phone wakes up)
    def fake(day=None,checked=None):
        def h(route):
            r=route.fetch(); j=r.json()
            if day: j["today"]=day
            if checked is not None: j["checked"]=checked; j["operator"]="Someone Else"; j["submitted_at"]="2026-12-14T23:00:00Z"
            route.fulfill(response=r,json=j)
        return h
    page.route("**/rpc/fl_status",fake(day="2026-12-15")); page.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); page.wait_for_timeout(1500)
    ok("rollover: date line updates, entries kept", "15 December" in page.inner_text("#dateLine") and page.evaluate("missing().length===0"), page.inner_text("#dateLine"))
    page.unroute("**/rpc/fl_status"); page.route("**/rpc/fl_status",fake(checked=True)); page.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); page.wait_for_selector(".big",timeout=8000)
    ok("someone else finished: lock screen shown with their name", "Someone Else" in page.inner_text(".who"), page.inner_text(".who"))
    page.unroute("**/rpc/fl_status"); page.evaluate("store.set('fl_draft','')"); page.goto(BASE); page.wait_for_selector("#who")   # reload for the real flow
    page.select_option("#who",NAME); page.click("#allOk")
    page.click("[data-rib=tynes]"); page.click("[data-set='tynes:x']"); page.select_option("[data-fault=tynes]","Crack"); page.click("[data-tag=yes]")
    page.fill("#cPct","82"); page.fill("#cHrs","1234.5"); page.click("[data-rib=_leak]"); page.click("[data-leak='oil:Weep']"); page.fill("[data-loc=oil]","left lift ram")
    page.click("#submitBtn"); page.wait_for_selector("#pad"); shot(page,"03-enrol"); audit(page,"enrol sheet")
    page.click("#pg"); ok("empty signature refused with message", "signature" in page.inner_text("#perr").lower(), page.inner_text("#perr"))
    draw(page,"#pad"); page.fill("#pin1","1234"); page.fill("#pin2","1235"); page.click("#pg"); ok("PIN mismatch refused", "match" in page.inner_text("#perr").lower(), page.inner_text("#perr"))
    page.fill("#pin2","1234"); page.click("#pg"); page.wait_for_selector("#yes:not([disabled])"); shot(page,"04-face-offer"); audit(page,"face offer")
    page.click("#yes"); page.wait_for_function("document.querySelector('.big')&&/submitted/i.test(document.querySelector('.big').innerText)",timeout=20000)
    ok("Face ID registered through edge function", page.evaluate(f"hasFace({json.dumps(NAME)})"))
    shot(page,"05-submitted"); audit(page,"submitted")
    page.reload(); page.wait_for_selector(".big"); big=page.inner_text(".big").lower().replace("\n"," ")
    ok("lock screen says already checked + name", "already checked" in big and NAME in page.inner_text(".who"), big)
    ok("open fault banner visible on lock screen", "open fault" in page.inner_text("#app").lower())
    shot(page,"06-already-checked"); audit(page,"already checked")
    # Face ID: tap the button (what Safari needs), token accepted by server
    page.evaluate(f"(()=>{{window.__tok=null; signAs({json.dumps(NAME)}).then(t=>window.__tok=t)}})()")
    page.wait_for_selector("#face:not([disabled])"); shot(page,"07a-face-sheet"); audit(page,"face sheet")
    ok("Face ID is NOT auto-triggered (needs a tap)", page.evaluate("window.__tok")==None)
    page.click("#face"); page.wait_for_function("window.__tok",timeout=20000)
    r=page.evaluate(f"rpc('fl_submit',{{p_operator:{json.dumps(NAME)},p_token:window.__tok,p_payload:{{v:1}},p_has_issue:false}})")
    ok("Face ID token accepted by server (reaches already_checked, not auth_required)", r.get("error")=="already_checked", r)
    # PIN path: wrong then right
    page.evaluate(f"(()=>{{store.set(faceKey({json.dumps(NAME)}),'0'); window.__tok=null; signAs({json.dumps(NAME)}).then(t=>window.__tok=t)}})()"); page.wait_for_selector("#pin")
    shot(page,"07-pin-sheet"); audit(page,"pin sheet")
    page.fill("#pin","0000"); page.click("#pg"); page.wait_for_function("document.querySelector('#perr').innerText.length>0")
    ok("wrong PIN shows plain message", page.inner_text("#perr")=="Wrong PIN.", page.inner_text("#perr")); shot(page,"08-wrong-pin")
    page.fill("#pin","1234"); page.click("#pg"); page.wait_for_selector("#no"); page.click("#no"); page.wait_for_function("window.__tok")
    ok("correct PIN returns token", bool(page.evaluate("window.__tok")))
    # Supervisor
    page.click("text=Supervisor: change today"); page.wait_for_selector("#pw"); shot(page,"09-supervisor-login"); audit(page,"supervisor login")
    page.fill("#pw",SUPPW); page.click("#pg"); page.wait_for_selector("#cancelEdit"); shot(page,"09b-edit-mode"); audit(page,"edit mode")
    page.click("#cancelEdit"); page.wait_for_selector(".big")
    ok("supervisor can leave edit mode without saving", page.evaluate("editMode===false"))
    page.click("button[onclick=\"adminOpen('menu')\"]"); page.wait_for_selector("[data-res]")
    shot(page,"10-alerts"); audit(page,"alerts")
    page.fill("[data-by]","Brad"); page.fill("[data-rn]","Replaced tyne"); page.click("[data-res]"); page.wait_for_selector("text=No open faults"); shot(page,"11-alerts-cleared")
    page.click("[data-tab=details]"); page.wait_for_selector("#spad"); page.fill("#sn","Brad"); draw(page,"#spad"); page.click("#ss"); page.wait_for_selector(".stamp"); shot(page,"12-details"); audit(page,"details")
    page.click("[data-tab=people]"); page.wait_for_selector("text=Signatures"); shot(page,"13-people"); audit(page,"people")
    page.click("[data-tab=register]"); page.wait_for_selector("[data-so]"); shot(page,"14-register"); audit(page,"register")
    ok("empty weeks have no sign-off button", page.locator("[data-so]").count()==1, page.locator("[data-so]").count())
    page.click("[data-so]"); page.wait_for_selector("text=Signed off"); page.click("[data-h]"); shot(page,"15-register-open")
    with page.expect_download(timeout=60000) as d: page.click("#rp")
    pdf=OUT/"register.pdf"; d.value.save_as(str(pdf)); ok("PDF (4 weeks, first page empty) downloaded", pdf.stat().st_size>5000, pdf.stat().st_size); pdf_png(pdf)
    page.fill("#rf","2026-12-14"); page.fill("#rt","2026-12-14"); page.click("#rl"); page.wait_for_selector("#rp")
    with page.expect_download(timeout=60000) as d: page.click("#rp")
    pdf1=OUT/"register-week.pdf"; d.value.save_as(str(pdf1)); ok("PDF (failure week) downloaded", pdf1.stat().st_size>5000, pdf1.stat().st_size); pdf_png(pdf1)
    with page.expect_download(timeout=60000) as d: page.click("#rx")
    ex=OUT/"records.json"; d.value.save_as(str(ex)); j=json.loads(ex.read_text())
    ok("export has the check, its signature and the sign-off", len(j["checks"])==1 and j["checks"][0]["signature"].startswith("data:image/png") and len(j["signoffs"])==1 and j["checks"][0]["resolved_by"]=="Brad", {k:(len(v) if isinstance(v,list) else v) for k,v in j.items() if k!="people"})
    # ---- supervisor edit must drop the operator's signature and keep the old answers in the trail (judge finding F1)
    r=page.evaluate("""(async()=>{ const t=await rpc("fl_admin_today",{p_pw:adminPw}); const p=JSON.parse(JSON.stringify(t.payload)); p.items.tynes={s:"ok",faults:[],note:""}; p.issues=[]; p.failure=null;
      await rpc("fl_admin_save",{p_pw:adminPw,p_operator:t.operator,p_payload:p,p_has_issue:false,p_reason:"e2e edit"});
      const h=await rpc("fl_admin_history",{p_pw:adminPw,p_from:S.today,p_to:S.today,p_sig:true}); return h[0]; })()""")
    ok("supervisor edit drops operator signature", r["signature"] is None and r["signed"] is False, r.get("signed"))
    ok("edit trail keeps the old answers and says it was signed", len(r["edits"])==1 and r["edits"][0]["was_signed"] is True and r["edits"][0]["was_payload"]["items"]["tynes"]["s"]=="x", str(r["edits"])[:80])
    ok("no page errors", not errs, errs[:3])
    br.close()
json.dump(results,open(OUT/"e2e-results.json","w"),indent=1)
bad=[r for r in results if not r["ok"]]; print(f"\n{len(results)-len(bad)}/{len(results)} passed"); sys.exit(1 if bad else 0)
