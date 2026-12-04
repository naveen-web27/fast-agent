(function () {
  'use strict';

  const publisher = 'ca-pub-7523962811462929';
  const slot = '7942384716';

  function loadPublisher() {
    if (document.getElementById('rightconnect-adsense')) return;
    const script = document.createElement('script');
    script.id = 'rightconnect-adsense';
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + publisher;
    document.head.appendChild(script);
  }

  window.createMarketplaceAd = function () {
    const container = document.createElement('aside');
    container.className = 'marketplace-ad';
    container.setAttribute('aria-label', 'Advertisement');
    const label = document.createElement('p');
    label.textContent = 'Advertisement';
    const unit = document.createElement('ins');
    unit.className = 'adsbygoogle';
    unit.style.display = 'block';
    unit.dataset.adClient = publisher;
    unit.dataset.adSlot = slot;
    unit.dataset.adFormat = 'auto';
    unit.dataset.fullWidthResponsive = 'true';
    container.append(label, unit);

    const observer = new IntersectionObserver(function (entries) {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      if (!container.isConnected) { observer.disconnect(); return; }
      if (!container.clientWidth) return;
      observer.disconnect();
      loadPublisher();
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    });
    container.disposeMarketplaceAd = function () { observer.disconnect(); };
    observer.observe(container);
    return container;
  };
}());