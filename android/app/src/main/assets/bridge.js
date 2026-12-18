// Injected only into https://rightoffers.in pages by the RightOffers Android app.
// Adds what a WebView lacks compared with Chrome: saving generated files, the share sheet and status bar colours.
(() => {
  if (window.__rightOffersSave || !window.RightOffersAndroid) return;
  const bridge = window.RightOffersAndroid;
  const send = (message) => { try { bridge.postMessage(JSON.stringify(message)); } catch (_) { /* The app is closing. */ } };

  const toBase64 = (blob) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
  const save = async (href, name) => {
    try {
      const blob = await (await fetch(href)).blob();
      send({ type: 'download', name: name || 'download', mime: blob.type || 'application/octet-stream', data: await toBase64(blob) });
    } catch (_) {
      send({ type: 'downloadFailed' });
    }
  };
  window.__rightOffersSave = save;

  // Pages save posters, QR cards and CSVs with <a download href="blob:…">; WebView ignores those clicks.
  const savable = (link) => !!link && link.hasAttribute('download') && /^(blob|data):/i.test(link.href);
  const nativeClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function click() {
    if (savable(this)) { save(this.href, this.getAttribute('download') || ''); return; }
    return nativeClick.apply(this, arguments);
  };
  window.addEventListener('click', (event) => {
    const link = event.target instanceof Element ? event.target.closest('a') : null;
    if (event.defaultPrevented || !savable(link)) return;
    event.preventDefault();
    save(link.href, link.getAttribute('download') || '');
  });

  if (!navigator.share) {
    const hasFiles = (data) => !!(data && data.files && data.files.length);
    navigator.share = (data = {}) => {
      if (hasFiles(data)) return Promise.reject(new DOMException('Sharing files is not supported.', 'NotSupportedError'));
      send({ type: 'share', title: String(data.title || ''), text: String(data.text || ''), url: String(data.url || '') });
      return Promise.resolve();
    };
    if (!navigator.canShare) navigator.canShare = (data = {}) => !hasFiles(data);
  }

  let lastTheme = '';
  const sendTheme = () => {
    const meta = document.querySelector('meta[name="theme-color"]');
    const body = document.body ? getComputedStyle(document.body).backgroundColor : '';
    const page = body && !/rgba\(.*,\s*0\)$/.test(body) ? body : getComputedStyle(document.documentElement).backgroundColor;
    const theme = JSON.stringify({ type: 'theme', top: meta ? meta.content : '', bottom: page || '' });
    if (theme !== lastTheme) { lastTheme = theme; bridge.postMessage(theme); }
  };
  const watchTheme = () => {
    sendTheme();
    let queued = false;
    const queue = () => { if (!queued) { queued = true; setTimeout(() => { queued = false; sendTheme(); }, 150); } };
    const observer = new MutationObserver(queue);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class', 'style'] });
    observer.observe(document.head, { subtree: true, childList: true, attributes: true, attributeFilter: ['content'] });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchTheme); else watchTheme();

  // The visitor's chosen area (location.js), so the app can subscribe to "new offers near you" for that PIN district.
  let lastPin = '';
  const sendArea = (pincode) => {
    const pin = String(pincode || '').replace(/\s/g, '');
    if (!/^[1-9][0-9]{5}$/.test(pin) || pin === lastPin) return;
    lastPin = pin;
    send({ type: 'area', pincode: pin });
  };
  const storedArea = () => {
    try {
      const place = JSON.parse(localStorage.getItem('rightconnect-place') || 'null');
      return (place && place.pincode) || localStorage.getItem('rightconnect-pincode') || '';
    } catch (_) { return ''; }
  };
  window.addEventListener('rc-place-change', (event) => sendArea(event.detail && event.detail.pincode));
  sendArea(storedArea());
})();
