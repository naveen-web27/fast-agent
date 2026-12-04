(function () {
  'use strict';

  if (document.getElementById('rightconnect-gtm')) return;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  window.dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' });
  const tag = document.createElement('script');
  tag.id = 'rightconnect-gtm';
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtm.js?id=GTM-WTKR3TM3';
  document.head.appendChild(tag);
}());