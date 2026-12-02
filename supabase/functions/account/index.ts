// Bounty Board account helper (Supabase Edge Function "account").
//
// 1. Sign in with a username: looks up the email that goes with the username on the server and signs in,
//    so the app never learns (or shows) anyone's email from a username. Any failure gives the same
//    "wrong username or password" message.
//    "Forgot password" also works from a username, with the same no-leak rule.
// 2. Admin tools: only for accounts listed in public.admins. Search accounts, fix an email, set a temporary
//    password, change a username, delete an account.
//
// Deployed with verify_jwt off: signing in has no account yet. Admin actions check the caller themselves.
import { createClient } from "jsr:@supabase/supabase-js@2";

const BASE = Deno.env.get("SUPABASE_URL")!;
const SERVICE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ANON = Deno.env.get("SUPABASE_ANON_KEY")!;
const db = createClient(BASE, SERVICE, { auth: { persistSession: false, autoRefreshToken: false } });

const UNAME = /^[A-Za-z0-9_]{3,20}$/;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });
const fail = (error: string, status = 400) => reply({ error }, status);

async function userIdForUsername(name: string): Promise<string | null> {
  if (!UNAME.test(name)) return null;
  const { data } = await db.from("profiles").select("user_id, username").ilike("username", name.replace(/_/g, "\\_")).limit(5);
  const hit = (data || []).find((r) => r.username.toLowerCase() === name.toLowerCase());
  return hit ? hit.user_id : null;
}

async function login(body: Record<string, unknown>, req: Request) {
  const who = String(body.login || "").trim(), password = String(body.password || "");
  const WRONG = "Wrong username or password.";
  if (!who || !password) return fail(WRONG);
  let email = "";
  if (who.includes("@")) email = who.toLowerCase();
  else {
    const id = await userIdForUsername(who);
    if (!id) return fail(WRONG);
    const { data } = await db.auth.admin.getUserById(id);
    email = data?.user?.email || "";
    if (!email) return fail(WRONG);
  }
  const fwd = req.headers.get("x-forwarded-for") || "";
  const r = await fetch(`${BASE}/auth/v1/token?grant_type=password`, {
    method: "POST",
    headers: { apikey: ANON, "Content-Type": "application/json", ...(fwd ? { "X-Forwarded-For": fwd } : {}) },
    body: JSON.stringify({ email, password }),
  });
  const j = await r.json().catch(() => ({}));
  if (r.ok && j.access_token) return reply({ session: { access_token: j.access_token, refresh_token: j.refresh_token } });
  if (r.status === 429) return fail("Too many tries. Wait a minute and try again.", 429);
  if (j.error_code === "email_not_confirmed") return fail("This account's email isn't confirmed yet.");
  return fail(WRONG);
}

// Forgot password from a username or an email. Always answers the same way, so it can't be used to test
// which usernames or emails have accounts.
async function forgot(body: Record<string, unknown>) {
  const who = String(body.login || "").trim();
  const redirectTo = String(body.redirectTo || "");
  let email = "";
  if (who.includes("@")) email = who.toLowerCase();
  else {
    const id = await userIdForUsername(who);
    if (id) { const { data } = await db.auth.admin.getUserById(id); email = data?.user?.email || ""; }
  }
  if (email && EMAIL.test(email)) await db.auth.resetPasswordForEmail(email, redirectTo ? { redirectTo } : undefined);
  return reply({ ok: true });
}

async function requireAdmin(req: Request) {
  const token = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!token || token.startsWith("sb_")) return null;
  // Ask Supabase Auth who this sign-in belongs to (it checks the token's signature and that it's still valid).
  const r = await fetch(`${BASE}/auth/v1/user`, { headers: { apikey: ANON, Authorization: `Bearer ${token}` } });
  if (!r.ok) { console.log("admin check: token rejected", r.status, (await r.text()).slice(0, 200)); return null; }
  const user = await r.json().catch(() => null) as { id?: string } | null;
  if (!user?.id) return null;
  const { data: row, error } = await db.from("admins").select("user_id").eq("user_id", user.id).maybeSingle();
  if (error) console.log("admin check: lookup failed", error.message);
  return row ? { id: user.id } : null;
}

async function adminAction(action: string, body: Record<string, unknown>, req: Request) {
  const me = await requireAdmin(req);
  if (!me) return fail("Admins only.", 403);
  const id = String(body.id || "");

  if (action === "admin_search") {
    const q = String(body.q || "").trim().toLowerCase();
    const { data, error } = await db.auth.admin.listUsers({ page: 1, perPage: 1000 });
    if (error) return fail("Couldn't load accounts.", 500);
    const { data: profs } = await db.from("profiles").select("user_id, username");
    const { data: adm } = await db.from("admins").select("user_id");
    const names = new Map((profs || []).map((p) => [p.user_id, p.username]));
    const admins = new Set((adm || []).map((a) => a.user_id));
    const rows = data.users.map((u) => ({
      id: u.id, email: u.email || "", username: names.get(u.id) || "",
      created_at: u.created_at, last_sign_in_at: u.last_sign_in_at || null,
      confirmed: !!u.email_confirmed_at, admin: admins.has(u.id),
    }))
      .filter((u) => !q || u.email.toLowerCase().includes(q) || u.username.toLowerCase().includes(q))
      .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""))
      .slice(0, 100);
    return reply({ users: rows });
  }
  if (!/^[0-9a-f-]{36}$/i.test(id)) return fail("Pick an account first.");

  if (action === "admin_set_email") {
    const email = String(body.email || "").trim().toLowerCase();
    if (!EMAIL.test(email)) return fail("That doesn't look like an email address.");
    const { error } = await db.auth.admin.updateUserById(id, { email, email_confirm: true });
    if (error) return fail(/already|exists|registered/i.test(error.message) ? "Another account already uses that email." : "Couldn't change the email.");
    return reply({ ok: true });
  }
  if (action === "admin_set_password") {
    const password = String(body.password || "");
    if (password.length < 8) return fail("Use at least 8 characters.");
    const { error } = await db.auth.admin.updateUserById(id, { password });
    if (error) return fail("Couldn't set the password.");
    return reply({ ok: true });
  }
  if (action === "admin_set_username") {
    const username = String(body.username || "").trim();
    if (!UNAME.test(username)) return fail("Usernames are 3–20 letters, numbers or _.");
    const taken = await userIdForUsername(username);
    if (taken && taken !== id) return fail("That username is taken.");
    const { error } = await db.from("profiles").upsert({ user_id: id, username, updated_at: new Date().toISOString() });
    if (error) return fail("Couldn't change the username.");
    return reply({ ok: true });
  }
  if (action === "admin_delete") {
    if (id === me.id) return fail("You can't delete your own admin account here.");
    const { error } = await db.auth.admin.deleteUser(id);
    if (error) return fail("Couldn't delete the account.");
    return reply({ ok: true });
  }
  return fail("Unknown action.");
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: cors });
  if (req.method !== "POST") return fail("POST only.", 405);
  let body: Record<string, unknown> = {};
  try { body = await req.json(); } catch { return fail("Bad request."); }
  const action = String(body.action || "");
  try {
    if (action === "login") return await login(body, req);
    if (action === "forgot") return await forgot(body);
    if (action.startsWith("admin_")) return await adminAction(action, body, req);
    return fail("Unknown action.");
  } catch (_e) {
    return fail("Something went wrong. Try again.", 500);
  }
});
