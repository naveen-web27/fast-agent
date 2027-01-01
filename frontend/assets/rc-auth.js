// RightConnect's own sign-in session (WhatsApp login on our API) alongside Supabase's (Google login, for now).
// Load right after supabase-js: it wraps window.supabase.createClient so every page's existing
// client.auth.getSession / onAuthStateChange / signOut / refreshSession calls also see WhatsApp sessions, without
// changing the pages. A WhatsApp session has the same shape as a Supabase one (access_token, user.id, user.phone…).
// Google accounts that verified a WhatsApp number get user.phone / phone_confirmed_at filled in from our API.
(() => {
  'use strict';
  const API = '/api/v1';
  const KEY = 'rc-wa-session';
  const LINK_KEY = 'rc-wa-linked';
  const EARLY = 60;
  const listeners = new Set();
  const linkChecks = new Map();
  let refreshing = null;

  const nowSec = () => Math.floor(Date.now() / 1000);
  function read() {
    try { const value = JSON.parse(localStorage.getItem(KEY) || 'null'); return value && value.access_token && value.refresh_token ? value : null; }
    catch (_) { return null; }
  }
  function write(session) {
    try { if (session) localStorage.setItem(KEY, JSON.stringify(session)); else localStorage.removeItem(KEY); } catch (_) { /* private mode */ }
  }
  function emit(event, session) { listeners.forEach((callback) => { try { callback(event, session); } catch (_) { /* page handler */ } }); }

  async function call(path, { body, token, method = 'POST' } = {}) {
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(`${API}${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const data = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      const detail = typeof data?.detail === 'string' ? data.detail
        : Array.isArray(data?.detail) && data.detail[0] ? String(data.detail[0].msg || '').replace(/^Value error, /, '') : '';
      throw Object.assign(new Error(detail || 'Something went wrong. Please try again.'), { status: response.status });
    }
    return data;
  }

  // The WhatsApp session, refreshed shortly before it expires (once at a time, and re-read in case another tab did it).
  function ownSession({ force = false } = {}) {
    const current = read();
    if (!current) return Promise.resolve(null);
    if (!force && current.expires_at - EARLY > nowSec()) return Promise.resolve(current);
    if (!refreshing) {
      refreshing = (async () => {
        const latest = read();
        if (!latest) return null;
        if (!force && latest.expires_at - EARLY > nowSec()) return latest;
        try {
          const fresh = await call('/auth/session/refresh', { body: { refresh_token: latest.refresh_token } });
          write(fresh);
          emit('TOKEN_REFRESHED', fresh);
          return fresh;
        } catch (problem) {
          if (problem.status === 401 || problem.status === 403) { write(null); emit('SIGNED_OUT', null); return null; }
          return latest; // Offline for now: keep the session; the API answers 401 if the token has expired.
        }
      })().finally(() => { refreshing = null; });
    }
    return refreshing;
  }

  function readLink() { try { return JSON.parse(localStorage.getItem(LINK_KEY) || 'null'); } catch (_) { return null; } }
  function writeLink(userId, mobile) { try { localStorage.setItem(LINK_KEY, JSON.stringify({ id: userId, mobile: mobile || null })); } catch (_) { /* private mode */ } }
  // A Google (Supabase) session with the WhatsApp number this account verified on our API, if any. Only our API's answer
  // counts (it is what the server checks); a phone stored in Supabase is ignored.
  async function withLinkedMobile(session, recheck = false) {
    const user = session?.user;
    if (!user?.id) return session;
    const cached = readLink();
    let mobile = cached && cached.id === user.id && !recheck ? cached.mobile : undefined;
    if (mobile === undefined) {
      if (recheck) linkChecks.delete(user.id);
      if (!linkChecks.has(user.id)) {
        linkChecks.set(user.id, call('/auth/whatsapp/me', { method: 'GET', token: session.access_token })
          .then((data) => { writeLink(user.id, data?.mobile); return data?.mobile || null; })
          .catch(() => null));
      }
      mobile = await linkChecks.get(user.id);
    }
    if (!mobile) return user.phone || user.phone_confirmed_at ? { ...session, user: { ...user, phone: '', phone_confirmed_at: null } } : session;
    return { ...session, user: { ...user, phone: `91${mobile}`, phone_confirmed_at: user.phone_confirmed_at || new Date().toISOString() } };
  }

  function wrap(client) {
    const auth = client?.auth;
    if (!auth || auth.__rcWrapped) return client;
    auth.__rcWrapped = true;
    const original = (name) => (typeof auth[name] === 'function' ? auth[name].bind(auth) : null);
    const getSession = original('getSession');
    const signOut = original('signOut');
    const onChange = original('onAuthStateChange');
    const refresh = original('refreshSession');
    const oauth = original('signInWithOAuth');
    const password = original('signInWithPassword');

    auth.getSession = async () => {
      const own = await ownSession();
      if (own) return { data: { session: own }, error: null };
      const result = getSession ? await getSession() : { data: { session: null }, error: null };
      if (result?.data?.session) result.data.session = await withLinkedMobile(result.data.session);
      return result;
    };
    auth.refreshSession = async (...args) => {
      if (read()) {
        const session = await ownSession({ force: true });
        return { data: { session, user: session?.user || null }, error: session ? null : new Error('Please sign in again.') };
      }
      const result = refresh ? await refresh(...args) : await auth.getSession();
      if (result?.data?.session) result.data.session = await withLinkedMobile(result.data.session, true);
      return result;
    };
    auth.signOut = async (...args) => {
      const own = read();
      if (own) {
        write(null);
        call('/auth/session/logout', { body: { refresh_token: own.refresh_token } }).catch(() => {});
        emit('SIGNED_OUT', null);
      }
      return signOut ? signOut(...args) : { error: null };
    };
    // Google sign-in replaces a WhatsApp session on this device.
    if (oauth) auth.signInWithOAuth = (...args) => { write(null); return oauth(...args); };
    if (password) auth.signInWithPassword = (...args) => { write(null); return password(...args); };
    auth.onAuthStateChange = (callback) => {
      listeners.add(callback);
      // Supabase reports "no session" while a WhatsApp session is active; those events are not passed on.
      const result = onChange ? onChange((event, session) => {
        if (read()) return;
        if (!session) { callback(event, session); return; }
        withLinkedMobile(session).then((decorated) => callback(event, decorated));
      }) : { data: { subscription: { unsubscribe() {} } } };
      const subscription = result?.data?.subscription;
      if (subscription) {
        const stop = subscription.unsubscribe?.bind(subscription);
        subscription.unsubscribe = () => { listeners.delete(callback); stop?.(); };
      }
      return result;
    };
    return client;
  }

  // Signed in or out in another tab.
  window.addEventListener('storage', (event) => {
    if (event.key !== KEY) return;
    const session = read();
    emit(session ? 'SIGNED_IN' : 'SIGNED_OUT', session);
  });

  async function bearer(client) {
    const own = await ownSession();
    if (own) return own.access_token;
    return client ? (await client.auth.getSession()).data.session?.access_token || null : null;
  }

  window.RCAuth = {
    wrap,
    session: () => ownSession(),
    // True for a RightConnect WhatsApp session (not a Google/Supabase one).
    isOwn: (session) => Boolean(session?.access_token && read()?.access_token === session.access_token),
    // purpose 'login' (no account needed) or 'verify' (link the number to the signed-in account).
    async sendCode(client, mobile, purpose = 'login') {
      await call('/auth/whatsapp/code', { body: { mobile, purpose }, token: purpose === 'verify' ? await bearer(client) : null });
    },
    // 'login' resolves to the new session; 'verify' to the signed-in session with the number filled in.
    async verifyCode(client, mobile, code, purpose = 'login') {
      if (purpose === 'verify') {
        const token = await bearer(client);
        const data = await call('/auth/whatsapp/verify', { body: { mobile, code, purpose }, token });
        const own = read();
        if (own) return own;
        const result = client ? await client.auth.getSession() : null;
        const session = result?.data?.session || null;
        if (session?.user?.id) writeLink(session.user.id, data.mobile);
        return session ? withLinkedMobile(session) : null;
      }
      const session = await call('/auth/whatsapp/verify', { body: { mobile, code, purpose } });
      write(session);
      emit('SIGNED_IN', session);
      return session;
    },
  };

  if (window.supabase && typeof window.supabase.createClient === 'function' && !window.supabase.__rcWrapped) {
    const create = window.supabase.createClient.bind(window.supabase);
    window.supabase.createClient = (...args) => wrap(create(...args));
    window.supabase.__rcWrapped = true;
  }
})();
