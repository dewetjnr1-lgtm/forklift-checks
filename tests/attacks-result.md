# Attacks on the live forklift API (anonymous caller)

| Result | Attack | Got |
|---|---|---|
| PASS | A direct table read /rest/v1/checks {} | 404 {"code":"PGRST205","details":null,"hint":null,"message":"Could not find the tabl |
| PASS | A direct table read /rest/v1/checks {'Accept-Profile': 'forklift'} | 406 {"code":"PGRST106","details":null,"hint":"Only the following schemas are exposed |
| PASS | A direct table read /rest/v1/operators {'Accept-Profile': 'forklift'} | 406 {"code":"PGRST106","details":null,"hint":"Only the following schemas are exposed |
| PASS | A direct table read /rest/v1/settings {'Accept-Profile': 'forklift'} | 406 {"code":"PGRST106","details":null,"hint":"Only the following schemas are exposed |
| PASS | F anon cannot call fl_sv_mint | 401 permission denied for function fl_sv_mint |
| PASS | F anon cannot call fl_sv_token_ok | 401 permission denied for function fl_sv_token_ok |
| PASS | F anon cannot call fl_sv_pk_list | 401 permission denied for function fl_sv_pk_list |
| PASS | F anon cannot call fl_sv_chal_take | 401 permission denied for function fl_sv_chal_take |
| PASS | F internal forklift.mint not exposed | 404 |
| PASS | F internal forklift.token_ok not exposed | 404 |
| PASS | G password under 8 characters refused | weak_password |
| PASS | G first password set ok (fresh) | {'ok': True} |
| PASS | G supervisor adds names | [{'n': 'ZZ Test A', 's': False}, {'n': 'ZZ Test B', 's': False}, {'n': 'ZZ Test  |
| PASS | N anonymous cannot create a name (unknown_name) | unknown_name |
| PASS | B enrol A ok | 200 |
| PASS | B enrol B ok | 200 |
| PASS | I enrol over existing without old PIN refused | bad_pin |
| PASS | I enrol over existing (other case) wrong old PIN refused | bad_pin |
| PASS | B submit empty token refused | auth_required |
| PASS | B submit null token refused | auth_required |
| PASS | B token of A used for B refused | auth_required |
| PASS | C tampered expiry refused | auth_required |
| PASS | C expired + forged mac refused | auth_required |
| PASS | B pipe in name refused | bad_name |
| PASS | L oversize payload refused | bad_payload |
| PASS | L oversize signature refused | bad_signature |
| PASS | L non-png signature refused | bad_signature |
| PASS | L short PIN refused | bad_pin_format |
| PASS | B valid submit ok | {'ok': True, 'operator': 'ZZ Test A'} |
| PASS | B second submit locked, first name returned | {'ok': False, 'error': 'already_checked', 'operator': 'ZZ Test A'} |
| PASS | H status never leaks signature/pin | ['today', 'branch', 'edited', 'checked', 'operator', 'has_issue', 'operators', 'forklift_id', 'open_faults', 'password_set', 'submitted_at'] |
| PASS | D PIN lock after 5 wrong tries | ['bad_pin', 'bad_pin', 'bad_pin', 'bad_pin', 'bad_pin', 'locked', 'locked'] |
| PASS | D correct PIN refused while locked | locked |
| PASS | D lock is per person (A still fine) | {'ok': True, 'token': 'ZZ Test A/1797259832/d0d88d4f9427af70f46917b8412749a7eb078147b6b06bef39d9ea7c668884c3'} |
| PASS | G takeover without old password refused | bad_password |
| PASS | E fl_admin_today wrong password refused | bad_password |
| PASS | E fl_admin_history wrong password refused | bad_password |
| PASS | E fl_admin_set_operators wrong password refused | bad_password |
| PASS | E fl_admin_reset_person wrong password refused | bad_password |
| PASS | E fl_admin_resolve wrong password refused | bad_password |
| PASS | E fl_admin_signoff wrong password refused | bad_password |
| PASS | E fl_admin_save wrong password refused | bad_password |
| PASS | E supervisor locked after repeated failures (correct pw refused) | locked |
| PASS | K wrong origin refused | 403 {"error":"origin"} |
| PASS | K no origin refused | 403 {"error":"origin"} |
| PASS | K register without token refused | 401 {"error":"auth_required"} |
| PASS | K register for B with A's token refused | 401 {"error":"auth_required"} |
| PASS | K auth-verify bogus refused | 400 {"error":"challenge"} |
| PASS | K auth-options with no passkey -> 404 | 404 {"error":"no_passkey"} |
