"""Planted attacks against the LIVE forklift API as an anonymous caller.
Run: python3 tests/attacks.py   (writes attacks.md). Cleans its own data via the supervisor reset at the end
is NOT possible for the rows it makes, so the caller wipes the forklift tables afterwards (see README)."""
import json, sys, time, requests
URL="https://lzjbfxjqalnrpurttbld.supabase.co"; KEY="sb_publishable_ACJdeYXtkMsmZyuZjyNlkg_khVsRjH9"
H={"apikey":KEY,"Authorization":"Bearer "+KEY,"Content-Type":"application/json"}
PNG="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
res=[]
def rpc(fn,**a): 
    r=requests.post(f"{URL}/rest/v1/rpc/{fn}",headers=H,json=a,timeout=30); 
    try: j=r.json()
    except Exception: j=r.text
    return r.status_code,j
def err(j): return (j.get("fail") or j.get("message") or j.get("error") or str(j)) if isinstance(j,dict) else str(j)
def check(name, cond, got): 
    res.append((name,bool(cond),str(got)[:140])); print(("PASS " if cond else "FAIL ")+name+" -> "+str(got)[:140])

# A. direct table access
for path,hdr in [("/rest/v1/checks",{}),("/rest/v1/checks",{"Accept-Profile":"forklift"}),("/rest/v1/operators",{"Accept-Profile":"forklift"}),("/rest/v1/settings",{"Accept-Profile":"forklift"})]:
    r=requests.get(URL+path+"?select=*",headers={**H,**hdr},timeout=30)
    check(f"A direct table read {path} {hdr}", r.status_code>=400 or r.json()==[], f"{r.status_code} {r.text[:80]}")
# F. service-only functions callable by anon?
for fn,a in [("fl_sv_mint",{"p_op":"X"}),("fl_sv_token_ok",{"p_op":"X","p_token":"a"}),("fl_sv_pk_list",{"p_op":"X"}),("fl_sv_chal_take",{"p_sid":"x","p_kind":"reg"})]:
    s,j=rpc(fn,**a); check(f"F anon cannot call {fn}", s in (401,403,404) or "permission" in err(j).lower(), f"{s} {err(j)}")
for fn,a in [("mint",{"p_op":"X"}),("token_ok",{"p_op":"X","p_token":"a"})]:
    s,j=rpc("forklift."+fn,**a); check(f"F internal forklift.{fn} not exposed", s>=400, f"{s}")
# supervisor password + name list first (names are added by the supervisor only)
s,j=rpc("fl_set_password",p_old="",p_new="short"); check("G password under 8 characters refused", "weak_password" in json.dumps(j), err(j))
s,j=rpc("fl_set_password",p_old="",p_new="zz-attack-pw"); check("G first password set ok (fresh)", j.get("ok") is True, err(j))
s,j=rpc("fl_admin_set_operators",p_pw="zz-attack-pw",p_names=["ZZ Test A","ZZ Test B","ZZ Test C"]); check("G supervisor adds names", isinstance(j,list) and len(j)==3, str(j)[:80])
s,j=rpc("fl_enrol",p_operator="Invented Person",p_signature=PNG,p_pin="1234",p_old_pin=""); check("N anonymous cannot create a name (unknown_name)", "unknown_name" in json.dumps(j), err(j))
# enrol two people
sA,jA=rpc("fl_enrol",p_operator="ZZ Test A",p_signature=PNG,p_pin="1111",p_old_pin=""); check("B enrol A ok", sA==200 and jA.get("token"), sA)
sB,jB=rpc("fl_enrol",p_operator="ZZ Test B",p_signature=PNG,p_pin="2222",p_old_pin=""); check("B enrol B ok", sB==200 and jB.get("token"), sB)
tA,tB=jA["token"],jB["token"]
pl={"v":1}
# I. overwrite an existing signed person without the old PIN
s,j=rpc("fl_enrol",p_operator="ZZ Test A",p_signature=PNG,p_pin="9999",p_old_pin=""); check("I enrol over existing without old PIN refused", err(j)=="bad_pin", err(j))
s,j=rpc("fl_enrol",p_operator="zz test a",p_signature=PNG,p_pin="9999",p_old_pin="0000"); check("I enrol over existing (other case) wrong old PIN refused", err(j)=="bad_pin", err(j))
# B. submit attacks
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token="",p_payload=pl,p_has_issue=False); check("B submit empty token refused", err(j)=="auth_required", err(j))
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token=None,p_payload=pl,p_has_issue=False); check("B submit null token refused", err(j)=="auth_required", err(j))
s,j=rpc("fl_submit",p_operator="ZZ Test B",p_token=tA,p_payload=pl,p_has_issue=False); check("B token of A used for B refused", err(j)=="auth_required", err(j))
op,exp,sig=tA.split("|")
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token=f"{op}|{int(exp)+99999}|{sig}",p_payload=pl,p_has_issue=False); check("C tampered expiry refused", err(j)=="auth_required", err(j))
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token=f"{op}|{int(time.time())-5}|{sig}",p_payload=pl,p_has_issue=False); check("C expired + forged mac refused", err(j)=="auth_required", err(j))
s,j=rpc("fl_submit",p_operator="ZZ Test A|x",p_token=tA,p_payload=pl,p_has_issue=False); check("B pipe in name refused", err(j)=="bad_name", err(j))
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token=tA,p_payload={"v":1,"x":"y"*40000},p_has_issue=False); check("L oversize payload refused", err(j)=="bad_payload", err(j))
s,j=rpc("fl_enrol",p_operator="ZZ Test C",p_signature="data:image/png;base64,"+"A"*90000,p_pin="1234",p_old_pin=""); check("L oversize signature refused", err(j)=="bad_signature", err(j))
s,j=rpc("fl_enrol",p_operator="ZZ Test C",p_signature="javascript:alert(1)",p_pin="1234",p_old_pin=""); check("L non-png signature refused", err(j)=="bad_signature", err(j))
s,j=rpc("fl_enrol",p_operator="ZZ Test C",p_signature=PNG,p_pin="12",p_old_pin=""); check("L short PIN refused", err(j)=="bad_pin_format", err(j))
# valid submit then race
s,j=rpc("fl_submit",p_operator="ZZ Test A",p_token=tA,p_payload=pl,p_has_issue=False); check("B valid submit ok", j.get("ok") is True, j)
s,j=rpc("fl_submit",p_operator="ZZ Test B",p_token=tB,p_payload=pl,p_has_issue=False); check("B second submit locked, first name returned", j.get("error")=="already_checked" and j.get("operator")=="ZZ Test A", j)
s,j=rpc("fl_status"); st=j
check("H status never leaks signature/pin", "signature" not in json.dumps(st) and "pin" not in json.dumps(st).replace("password_set",""), list(st.keys()))
# D. PIN brute force
codes=[]
for i in range(7):
    s,j=rpc("fl_pin_auth",p_operator="ZZ Test B",p_pin=f"{i:04d}"); codes.append(err(j))
check("D PIN lock after 5 wrong tries", codes[:5]==["bad_pin"]*5 and codes[5]=="locked", codes)
s,j=rpc("fl_pin_auth",p_operator="ZZ Test B",p_pin="2222"); check("D correct PIN refused while locked", err(j)=="locked", err(j))
s,j=rpc("fl_pin_auth",p_operator="ZZ Test A",p_pin="1111"); check("D lock is per person (A still fine)", j.get("ok") is True, err(j))
# G/E. supervisor
s,j=rpc("fl_set_password",p_old="",p_new="evil-evil-evil"); check("G takeover without old password refused", err(j)=="bad_password", err(j))
for fn,a in [("fl_admin_today",{}),("fl_admin_history",{"p_from":"2026-01-01","p_to":"2026-12-31","p_sig":True}),("fl_admin_set_operators",{"p_names":["x"]}),("fl_admin_reset_person",{"p_name":"ZZ Test A"}),("fl_admin_resolve",{"p_date":"2026-12-14","p_by":"x","p_note":""}),("fl_admin_signoff",{"p_week":"2026-12-14"}),("fl_admin_save",{"p_operator":"x","p_payload":pl,"p_has_issue":False,"p_reason":""})]:
    s,j=rpc(fn,p_pw="wrong-guess",**a); check(f"E {fn} wrong password refused", err(j) in ("bad_password","locked"), err(j))
time.sleep(1)
s,j=rpc("fl_admin_login",p_pw="zz-attack-pw"); check("E supervisor locked after repeated failures (correct pw refused)", err(j)=="locked", err(j))
# K. edge function
FN=URL+"/functions/v1/fl-passkey"
def edge(origin,body):
    h={"apikey":KEY,"Content-Type":"application/json"}
    if origin: h["Origin"]=origin
    r=requests.post(FN,headers=h,json=body,timeout=30); return r.status_code,r.text[:120]
ORI="https://dewetjnr1-lgtm.github.io"
s,t=edge("https://evil.example",{"action":"auth-options","operator":"ZZ Test A"}); check("K wrong origin refused", s==403, f"{s} {t}")
s,t=edge(None,{"action":"auth-options","operator":"ZZ Test A"}); check("K no origin refused", s==403, f"{s} {t}")
s,t=edge(ORI,{"action":"reg-options","operator":"ZZ Test A","token":"nope"}); check("K register without token refused", s==401, f"{s} {t}")
s,t=edge(ORI,{"action":"reg-options","operator":"ZZ Test B","token":tA}); check("K register for B with A's token refused", s==401, f"{s} {t}")
s,t=edge(ORI,{"action":"auth-verify","operator":"ZZ Test A","sid":"x","response":{"id":"bogus"}}); check("K auth-verify bogus refused", s in (400,404), f"{s} {t}")
s,t=edge(ORI,{"action":"auth-options","operator":"ZZ Test A"}); check("K auth-options with no passkey -> 404", s==404, f"{s} {t}")
fails=[r for r in res if not r[1]]
with open(sys.argv[1] if len(sys.argv)>1 else "attacks.md","w") as f:
    f.write("# Attacks on the live forklift API (anonymous caller)\n\n| Result | Attack | Got |\n|---|---|---|\n")
    for n,ok,g in res: f.write(f"| {'PASS' if ok else 'FAIL'} | {n} | {g.replace('|','/')} |\n")
print(f"\n{len(res)-len(fails)}/{len(res)} passed"); sys.exit(1 if fails else 0)
