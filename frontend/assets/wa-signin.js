// WhatsApp sign-in and "verify my WhatsApp number". Needs rc-auth.js: RightConnect's API makes, sends (WhatsApp) and
// checks the 6-digit code and issues the session (no Supabase Auth). `client` is the page's Supabase client, used only
// for a signed-in Google account's token when verifying a number.
// Usage: const session = await RCWhatsApp.signIn(client) / await RCWhatsApp.verify(client, { phone });
// Both resolve to the new session, or null if the person closes the dialog. Indian mobiles (+91) only.
(() => {
  'use strict';
  const CSS = `
    .rcwa-scrim { position:fixed; inset:0; z-index:9999; display:grid; place-items:center; padding:16px; background:rgba(8,12,28,.55); }
    .rcwa-card { width:min(100%,380px); padding:22px 20px 18px; border-radius:18px; background:#fff; color:#1a2238; box-shadow:0 24px 60px rgba(0,0,0,.28); font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif; }
    .rcwa-card h2 { display:flex; align-items:center; gap:8px; margin:0 0 6px; font-size:20px; }
    .rcwa-card p { margin:0 0 14px; color:#5b6478; font-size:13.5px; }
    .rcwa-card label { display:block; margin:0 0 6px; color:#33425e; font-size:12.5px; font-weight:700; }
    .rcwa-row { display:flex; align-items:center; border:1px solid #d8dde8; border-radius:12px; background:#fff; }
    .rcwa-row:focus-within { border-color:#128c4a; box-shadow:0 0 0 3px rgba(18,140,74,.15); }
    .rcwa-row span { padding:0 4px 0 12px; color:#5b6478; font-weight:700; }
    .rcwa-card input { width:100%; min-height:46px; padding:0 12px; border:0; border-radius:12px; outline:0; background:transparent; color:#1a2238; font-size:17px; letter-spacing:.02em; }
    .rcwa-card input.rcwa-code { text-align:center; font-size:24px; letter-spacing:.4em; font-weight:800; }
    .rcwa-go { width:100%; min-height:46px; margin-top:12px; border:0; border-radius:12px; background:#128c4a; color:#fff; font-weight:800; font-size:15px; cursor:pointer; }
    .rcwa-go[disabled] { opacity:.6; cursor:wait; }
    .rcwa-links { display:flex; justify-content:space-between; gap:10px; margin-top:12px; font-size:13px; }
    .rcwa-links button { padding:0; border:0; background:none; color:#128c4a; font-weight:700; cursor:pointer; }
    .rcwa-links button[disabled] { color:#9aa3b5; cursor:default; }
    .rcwa-error { margin:10px 0 0; color:#b42335; font-size:13px; font-weight:600; }
    .rcwa-note { margin-top:12px; color:#7a8296; font-size:11.5px; }
  `;
  const WA_ICON = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path fill="#25d366" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Z"/><path fill="#fff" d="M17.3 14.6c-.3-.1-1.7-.8-1.9-.9-.3-.1-.4-.1-.6.1l-.9 1.1c-.2.2-.3.2-.6.1a7.6 7.6 0 0 1-3.8-3.3c-.3-.5.3-.5.8-1.6.1-.2 0-.3 0-.5l-.9-2c-.2-.5-.4-.5-.6-.5h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.7 11.8 11.8 0 0 0 4.5 4c1.7.7 2.3.8 3.2.6.5-.1 1.6-.6 1.8-1.3.2-.6.2-1.2.2-1.3l-.2-.2Z"/></svg>';
  const RESEND_SECONDS = 30;
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // '+91 98765 43210', '098765 43210', '919876543210' -> '9876543210'.
  function mobileDigits(value) {
    let digits = String(value || '').replace(/\D/g, '');
    if (digits.length === 12 && digits.startsWith('91')) digits = digits.slice(2);
    else if (digits.length === 11 && digits.startsWith('0')) digits = digits.slice(1);
    return digits;
  }
  const validMobile = (digits) => /^[6-9]\d{9}$/.test(digits);
  // The session's WhatsApp-verified mobile (10 digits), or '' if it has none.
  function verifiedMobile(session) {
    const user = session?.user;
    if (!user?.phone || !user.phone_confirmed_at) return '';
    const digits = mobileDigits(user.phone);
    return validMobile(digits) ? digits : '';
  }
  function friendly(error) {
    const text = String(error?.message || error || '');
    // Our API's messages are written for the person signing in.
    if (error?.status && error.status < 500 && text) return text;
    if (error?.status === 503 && text) return text;
    if (/expired|invalid/i.test(text) && /otp|token|code/i.test(text)) return 'That code is wrong or has expired. Check WhatsApp or tap Send again.';
    if (/rate limit|too many|seconds/i.test(text)) return 'Too many tries. Please wait a minute and try again.';
    if (/already.*(registered|exists|used)/i.test(text)) return 'This number already has its own account. Sign out and use "Continue with WhatsApp" with it instead.';
    if (/phone.*(provider|signups).*disabled|unsupported phone/i.test(text)) return 'WhatsApp sign-in is not switched on yet. Please use Google for now.';
    return text || 'Something went wrong. Please try again.';
  }

  function run(client, { mode = 'signin', phone = '', title, text } = {}) {
    if (!document.getElementById('rcwa-style')) {
      const style = document.createElement('style');
      style.id = 'rcwa-style';
      style.textContent = CSS;
      document.head.append(style);
    }
    const verifying = mode === 'verify';
    return new Promise((resolve) => {
      const scrim = document.createElement('div');
      scrim.className = 'rcwa-scrim';
      scrim.setAttribute('role', 'dialog');
      scrim.setAttribute('aria-modal', 'true');
      scrim.setAttribute('aria-label', 'WhatsApp');
      document.body.append(scrim);
      let mobile = mobileDigits(phone);
      let timer = null;
      let done = false;
      const finish = (session) => {
        if (done) return;
        done = true;
        clearInterval(timer);
        document.removeEventListener('keydown', onKey);
        scrim.remove();
        resolve(session || null);
      };
      const onKey = (event) => { if (event.key === 'Escape') finish(null); };
      document.addEventListener('keydown', onKey);
      scrim.addEventListener('click', (event) => { if (event.target === scrim || event.target.closest('[data-rcwa-close]')) finish(null); });
      const fail = (message) => { const box = scrim.querySelector('.rcwa-error'); box.textContent = message; box.hidden = !message; };

      function phoneStep() {
        clearInterval(timer);
        scrim.innerHTML = `<form class="rcwa-card" novalidate>
          <h2>${WA_ICON} ${esc(title || (verifying ? 'Verify your WhatsApp number' : 'Continue with WhatsApp'))}</h2>
          <p>${esc(text || (verifying ? 'We send a 6-digit code on WhatsApp to confirm this number is yours.' : 'No password. We send a 6-digit code to your WhatsApp.'))}</p>
          <label for="rcwa-phone">WhatsApp number</label>
          <div class="rcwa-row"><span>+91</span><input id="rcwa-phone" name="phone" type="tel" inputmode="numeric" autocomplete="tel-national" maxlength="14" placeholder="98765 43210" value="${esc(mobile)}"></div>
          <p class="rcwa-error" hidden></p>
          <button class="rcwa-go" type="submit">Send code on WhatsApp</button>
          <div class="rcwa-links"><button type="button" data-rcwa-close>Cancel</button></div>
          <div class="rcwa-note">Indian WhatsApp numbers only. By continuing you agree to get this code on WhatsApp.</div></form>`;
        const form = scrim.querySelector('form');
        form.phone.focus();
        form.addEventListener('submit', async (event) => {
          event.preventDefault();
          const digits = mobileDigits(form.phone.value);
          if (!validMobile(digits)) { fail('Enter your 10-digit WhatsApp number (starts with 6, 7, 8 or 9).'); return; }
          mobile = digits;
          const button = form.querySelector('.rcwa-go');
          button.disabled = true; button.textContent = 'Sending…'; fail('');
          const error = await send();
          if (error) { button.disabled = false; button.textContent = 'Send code on WhatsApp'; fail(friendly(error)); return; }
          codeStep();
        });
      }
      async function send() {
        try {
          if (!window.RCAuth) throw new Error('WhatsApp sign-in is not available right now. Please sign in with Google.');
          await window.RCAuth.sendCode(client, mobile, verifying ? 'verify' : 'login');
          return null;
        } catch (problem) { return problem; }
      }
      function codeStep() {
        scrim.innerHTML = `<form class="rcwa-card" novalidate>
          <h2>${WA_ICON} Enter the code</h2>
          <p>We sent a 6-digit code on WhatsApp to <strong>+91 ${esc(mobile.slice(0, 5))} ${esc(mobile.slice(5))}</strong>.</p>
          <label for="rcwa-code">Code from WhatsApp</label>
          <div class="rcwa-row"><input id="rcwa-code" class="rcwa-code" name="code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]*"></div>
          <p class="rcwa-error" hidden></p>
          <button class="rcwa-go" type="submit">${verifying ? 'Verify' : 'Sign in'}</button>
          <div class="rcwa-links"><button type="button" data-rcwa-change>Change number</button><button type="button" data-rcwa-resend disabled></button></div></form>`;
        const form = scrim.querySelector('form');
        const resend = scrim.querySelector('[data-rcwa-resend]');
        let left = RESEND_SECONDS;
        const tick = () => {
          resend.disabled = left > 0;
          resend.textContent = left > 0 ? `Send again in ${left}s` : 'Send again';
          left -= 1;
        };
        tick();
        timer = setInterval(tick, 1000);
        form.code.focus();
        scrim.querySelector('[data-rcwa-change]').addEventListener('click', phoneStep);
        resend.addEventListener('click', async () => {
          resend.disabled = true; fail('');
          const error = await send();
          if (error) { fail(friendly(error)); resend.disabled = false; return; }
          left = RESEND_SECONDS; tick();
        });
        const verify = async () => {
          const token = form.code.value.replace(/\D/g, '');
          if (token.length !== 6) { fail('Enter the 6-digit code.'); return; }
          const button = form.querySelector('.rcwa-go');
          button.disabled = true; fail('');
          try {
            finish(await window.RCAuth.verifyCode(client, mobile, token, verifying ? 'verify' : 'login'));
          } catch (problem) { button.disabled = false; fail(friendly(problem)); }
        };
        form.addEventListener('submit', (event) => { event.preventDefault(); verify(); });
        form.code.addEventListener('input', () => { if (form.code.value.replace(/\D/g, '').length === 6) verify(); });
      }
      phoneStep();
    });
  }

  window.RCWhatsApp = {
    signIn: (client, options = {}) => run(client, { ...options, mode: 'signin' }),
    verify: (client, options = {}) => run(client, { ...options, mode: 'verify' }),
    verifiedMobile,
    mobileDigits,
    icon: WA_ICON,
  };
})();
