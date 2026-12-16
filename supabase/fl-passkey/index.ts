import { createClient } from "npm:@supabase/supabase-js@2";
import { generateRegistrationOptions, verifyRegistrationResponse, generateAuthenticationOptions, verifyAuthenticationResponse } from "npm:@simplewebauthn/server@13";

// Add the new address here if the app moves to another domain (passkeys must be set up again after a move).
const ORIGINS = ["https://dewetjnr1-lgtm.github.io", "https://concretehire.fourcoins.com.au"];

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { ...cors, "Content-Type": "application/json" } });

const b64u = (u: Uint8Array) => btoa(String.fromCharCode(...u)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const fromB64u = (s: string) => {
  s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  return Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  try {
    const origin = req.headers.get("origin") || "";
    if (!ORIGINS.includes(origin)) return json({ error: "origin" }, 403);
    const rpID = new URL(origin).hostname;
    const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
    const rpc = async (fn: string, args: Record<string, unknown>) => {
      const { data, error } = await sb.rpc(fn, args);
      if (error) throw new Error(error.message);
      return data;
    };
    const body = await req.json();
    const op = String(body.operator || "");
    if (!op || op.length > 40) return json({ error: "bad_name" }, 400);

    switch (body.action) {
      case "reg-options": {
        if (!(await rpc("fl_sv_token_ok", { p_op: op, p_token: body.token }))) return json({ error: "auth_required" }, 401);
        const existing = await rpc("fl_sv_pk_list", { p_op: op });
        const options = await generateRegistrationOptions({
          rpName: "Concrete Hire Forklift", rpID, userName: op, userID: new TextEncoder().encode(op),
          attestationType: "none",
          authenticatorSelection: { authenticatorAttachment: "platform", userVerification: "required", residentKey: "discouraged" },
          excludeCredentials: existing.map((c: any) => ({ id: c.id, transports: c.transports })),
        });
        const sid = crypto.randomUUID();
        await rpc("fl_sv_chal_put", { p_sid: sid, p_challenge: options.challenge, p_op: op, p_kind: "reg" });
        return json({ sid, options });
      }
      case "reg-verify": {
        if (!(await rpc("fl_sv_token_ok", { p_op: op, p_token: body.token }))) return json({ error: "auth_required" }, 401);
        const ch = await rpc("fl_sv_chal_take", { p_sid: body.sid, p_kind: "reg" });
        if (!ch || ch.operator !== op) return json({ error: "challenge" }, 400);
        const v = await verifyRegistrationResponse({ response: body.response, expectedChallenge: ch.challenge, expectedOrigin: origin, expectedRPID: rpID, requireUserVerification: true });
        if (!v.verified || !v.registrationInfo) return json({ error: "not_verified" }, 400);
        const c = v.registrationInfo.credential;
        await rpc("fl_sv_pk_add", { p_op: op, p_id: c.id, p_key: b64u(c.publicKey), p_counter: c.counter, p_transports: body.response?.response?.transports ?? [] });
        return json({ ok: true, id: c.id });
      }
      case "auth-options": {
        const list = await rpc("fl_sv_pk_list", { p_op: op });
        if (!list.length) return json({ error: "no_passkey" }, 404);
        const options = await generateAuthenticationOptions({ rpID, userVerification: "required", allowCredentials: list.map((c: any) => ({ id: c.id, transports: c.transports })) });
        const sid = crypto.randomUUID();
        await rpc("fl_sv_chal_put", { p_sid: sid, p_challenge: options.challenge, p_op: op, p_kind: "auth" });
        return json({ sid, options });
      }
      case "auth-verify": {
        const ch = await rpc("fl_sv_chal_take", { p_sid: body.sid, p_kind: "auth" });
        if (!ch || ch.operator !== op) return json({ error: "challenge" }, 400);
        const list = await rpc("fl_sv_pk_list", { p_op: op });
        const cred = list.find((c: any) => c.id === body.response?.id);
        if (!cred) return json({ error: "no_passkey" }, 404);
        const v = await verifyAuthenticationResponse({
          response: body.response, expectedChallenge: ch.challenge, expectedOrigin: origin, expectedRPID: rpID,
          credential: { id: cred.id, publicKey: fromB64u(cred.public_key), counter: Number(cred.counter), transports: cred.transports },
          requireUserVerification: true,
        });
        if (!v.verified) return json({ error: "not_verified" }, 400);
        await rpc("fl_sv_pk_counter", { p_id: cred.id, p_counter: v.authenticationInfo.newCounter });
        const token = await rpc("fl_sv_mint", { p_op: op });
        return json({ ok: true, token });
      }
      default:
        return json({ error: "bad_action" }, 400);
    }
  } catch (e) {
    return json({ error: String((e as Error).message || e) }, 400);
  }
});
