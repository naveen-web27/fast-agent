// Replaces the Supabase JS SDK (loaded from cdn.jsdelivr.net) in mocked UI tests.
// The test sets window.__E2E_AUTH__ = { id, email, token } before the page loads to be "signed in" as that role;
// leaving it unset means a signed-out visitor. Google sign-in clicks are recorded instead of leaving the page.
(() => {
  const listeners = [];
  const sessionFor = (auth) => (auth ? { access_token: auth.token, token_type: 'bearer', user: { id: auth.id, email: auth.email } } : null);
  let session = sessionFor(window.__E2E_AUTH__);
  window.__E2E_OAUTH_CALLS__ = [];
  const auth = {
    async getSession() { return { data: { session }, error: null }; },
    onAuthStateChange(callback) {
      listeners.push(callback);
      return { data: { subscription: { unsubscribe() { listeners.splice(listeners.indexOf(callback), 1); } } } };
    },
    async signInWithOAuth(options) { window.__E2E_OAUTH_CALLS__.push(options); return { data: {}, error: null }; },
    async signOut() {
      session = null;
      listeners.forEach((callback) => callback('SIGNED_OUT', null));
      return { error: null };
    },
  };
  window.supabase = { createClient: () => ({ auth }) };
})();
