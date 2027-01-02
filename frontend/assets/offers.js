// RightOffers: local shop offer posters by PIN code, video showcases, shops & menu cards, and the
// shop-owner dashboard (₹99 poster packs, ₹49 boosts via Razorpay). Browsing needs no login; liking, reporting and
// publishing use Google sign-in (Supabase). Dislike counts are never shown here; only admins see them.
(() => {
  'use strict';
  const API = '/api/v1';
  const RAZORPAY_CHECKOUT = 'https://checkout.razorpay.com/v1/checkout.js';
  const SEEN_KEY = 'oor-offers-seen';
  const MEMBER_KEY = 'oor-offers-member-asked';
  const RETURN_KEY = 'oor-offers-return';
  const PAGE_SIZE = 12;
  const VIDEO_EVERY = 8;

  const STRINGS = {
    en: {
      skip: 'Skip to content', brand: 'RightOffers', viewOffer: 'View offer →', login: 'Sign in', logout: 'Sign out',
      navOffers: 'Offers', navPosterShort: 'Poster', navVideosShort: 'Videos', navShopsShort: 'Shops', navBusinessShort: 'Owners', navVideos: 'Offer videos', navShops: 'Shops & menus', navBusiness: 'Shop owners', tabLive: '🟢 Live now', stLive: 'Live now', stCrowded: 'Crowded now', stEnding: 'Ending soon — hurry', stStarts: 'Starts {t}', stClosed: 'Closed · back tomorrow {t}', stClosedDay: 'Closed for today', stOut: 'Out of stock today', stOutBack: 'Out of stock · back tomorrow {t}', hoursAllDay: 'Open all day', hoursRange: '{a} – {b}', todayLabel: 'Today:', setLive: '🟢 Live', setOut: '❌ Out of stock', setCrowded: '👥 Crowded', setEnding: '⏳ Ending soon', setStarts: '⏰ Starts at…', startsTitle: 'When does this offer go live today?', startsHelp: 'Shown as “Starts …” until then. Resets automatically tomorrow.', startsIn: 'In {n} h', startsAtLabel: 'Or pick a time (India time)', todayReset: 'Today’s status resets automatically tomorrow.', hoursLabel: 'Offer time (India time)', allDay: 'All day', setHours: 'Set hours', hoursPreset: '12 PM – 10 PM', opensAt: 'Opens', closesAt: 'Closes', statusSaved: 'Status updated ✓', endsSoonFlag: 'Ends today', endsIn: 'Ends in', swipe: '← Swipe for more offers →', liveCount: '{n} live offers', nearLabel: 'Near {p}', locPromptText: '📍 Choose your area to see offers from shops near you first.', locPromptBtn: 'Set my area', nightMode: 'Night mode', lightMode: 'Light mode',
      kicker: "Today's offers in your town", kickerIn: "Today's offers in {p}", heroTown: 'Namma Oorula Offers', heroTownIn: 'Namma {p}-la Offers', heroSmall: 'Deals from shops near you',
      heroText: 'Discounts, coupons and new offers from local shops — no login needed to browse.',
      searchHint: 'Search shops and offers', shopSearchHint: 'Search shop name', more: 'Show more',
      videosTitle: 'Offer videos', videosText: 'Short offer videos from shops near you.', sponsored: 'Sponsored', viewShopBtn: 'View shop →', adminTitle: '🛠 Admin: manage shops', adminHelp: 'Search by shop name, owner email, phone, PIN code or shop code. Shops you add for an owner move to them when they sign in with that Google email.', adminSearch: 'Search shops', adminAdd: '+ Add shop for an owner', ownerEmail: 'Owner\u2019s Google (Gmail) email', ownerEmailHelp: 'The shop moves to this owner automatically when they sign in with this email. Changing it hands the shop to the new email.', claimedBadge: '✅ Owner signed in', waitingBadge: '⏳ Waiting for owner to sign in', ownSelf: 'Your own shop', grantPack: '🎁 Give pack', grantTitle: 'Give a poster pack', grantHelp: 'Use when the owner paid you by cash or UPI. Leave counts empty for the normal pack.', grantAmount: 'Amount collected (₹)', grantNote: 'Note (receipt no., UPI ref…)', grantSlots: 'Offer slots', grantVideos: 'Video slots', grantDays: 'Days', packGiven: 'Pack added ✓', bannerBtn: '📣 Big banner', bannerTitle: 'Show in the big banner', bannerHelp: 'Paid placement for one PIN code. It shows first in that area’s banner (marked Sponsored) until the end date or the offer ends.', bannerPin: 'PIN code', bannerDays: 'Days', bannerAmount: 'Amount collected (₹)', bannerPosition: 'Order (0 = first)', bannerAdded: 'Banner added ✓', bannerLine: '📣 Banner {p} till {d}', removeBanner: 'Remove banner', claimedToast: '{n} shop(s) added by RightConnect are now in your account ✓', videosTitleOwner: '🎬 Offer videos', videosHelp: 'YouTube Shorts or Instagram Reels. {n} live videos per pack; each runs 15 days by default (max 30).', addVideo: '+ Add video', videoLocked: 'Offer videos come with a poster pack ({n} per pack).', videoSlotsFull: 'All video slots are in use. Delete a video or buy a new pack.', videoLink: 'YouTube Shorts / Instagram Reel link', videoTitle: 'Video title', videoDesc: 'Short description (optional)', videoCover: 'Cover image (needed for Instagram; optional for YouTube)', newVideo: 'Add offer video', editVideo: 'Edit offer video', videoSlotsLine: '{f} video slots free', playsLabel: '{n} plays',
      shopsTitle: 'Shops & menu cards', shopsText: 'Phone, directions and menu cards — all in one place.',
      marketplace: 'Marketplace', privacy: 'Privacy',
      tabTrending: '🔥 Trending', tabNew: '✨ New', tabEnding: '⏳ Ending soon', tabLiked: '❤️ Most liked', tabFestival: '🎉 Festival',
      allTypes: 'All types', productTypes: 'Product types (optional)', productTypesHelp: 'Tap what this offer is for, so customers who filter by it find you first. Up to {n}.',
      productOwn: 'Other types, comma separated (e.g. mutton biryani, grill)', tooManyTags: 'Choose up to {n} product types.',
      redeemTitle: '🎯 First customers offer (optional)', redeemToggle: 'Only for the first', redeemCustomers: 'customers',
      redeemHelp: 'Each time a customer gets this offer, add their mobile under 🎯 Customers. Visitors see how many spots are left.',
      redeemVisit: '🏪 First to come to the shop', redeemWhatsapp: '📲 Booked on WhatsApp', redeemNeedLimit: 'Enter how many customers get this offer.',
      redeemLeft: '🎯 {n} left', stSoldOut: 'All {n} claimed', redeemProgress: '{c} of {n} claimed · {l} left', redeemFull: 'All {n} spots are taken. Check the shop for other offers.',
      redeemHowVisit: 'Only the first {n} customers at the shop get this offer. Show it at the counter.',
      redeemHowWhatsapp: 'Only the first {n} customers who book get this offer. Book your spot on WhatsApp.',
      redeemBook: '📲 Book my spot on WhatsApp', redeemBookText: 'Hi {s}, I want to book a spot for your offer "{o}" (first {n} customers). I saw it on RightOffers.',
      redeemOwnerLine: '🎯 {c} of {n} claimed · {l} left', redeemOwnerOff: '🎯 {c} customers recorded (limit off)', redeemBtn: '🎯 Customers',
      redeemSheet: '🎯 First {n} customers', redeemSheetHelp: 'Add each customer who gets this offer. One entry per mobile; the count updates on the offer at once.',
      redeemMobile: 'Customer mobile', redeemEmail: 'Email (optional)', redeemAdd: '+ Add customer', redeemAdded: 'Added ✓ {l} left',
      redeemRemove: 'Remove', redeemConfirmRemove: 'Remove {m} from this offer? The count goes down by 1.', redeemRemoved: 'Removed',
      redeemEmpty: 'No customers yet.', redeemNoMatch: 'No customer with this number.', redeemSearch: 'Search mobile (last 4 digits)',
      redeemFullOwner: 'All {n} spots are taken. Raise the limit in ✎ Edit to add more.',
      all: 'All', near: 'Near you', setLocation: 'Choose your area — shops near you come first.',
      locTitle: 'Your town / PIN', locHint: 'Offers from shops in your area are shown first.',
      endsToday: 'Ends today', endsHours: 'Ends in {n} h', endsDays: '{n} days left', endsOn: 'Till {d}',
      ended: 'Ended', boosted: 'Featured', fresh: 'New', video: 'Video',
      like: 'Like', dislike: 'Dislike', share: 'Share', report: 'Report', copy: 'Copy',
      linkCopied: 'Link copied ✓ Opening WhatsApp…', copied: 'Copied ✓',
      coupon: 'Coupon code — tap to copy', orderOnline: 'Order online', viewShop: 'Shop, contact & menu',
      call: 'Call', whatsapp: 'WhatsApp', maps: 'Directions', menu: 'Menu card', offers: 'Offers', videos: 'Videos',
      noOffers: 'No offers yet', noOffersText: 'No offers here yet. Try another area or category.',
      ownShop: 'Own a shop? Post your offer poster here →',
      noVideos: 'No videos yet', noShops: 'No shops yet', noMenu: 'No menu card added yet.',
      videoStrip: '▶ Offer videos near you', seeAll: 'See all →', liveOffers: '{n} offers', noLive: 'No live offers',
      signInTitle: 'Sign in', signInLike: 'Sign in to like or report. This stops fake likes.',
      signInOwner: 'Sign in to manage your shop and offers.', google: 'Continue with Google', waContinue: 'Continue with WhatsApp', signInChoose: 'Sign in with Google or with a code on WhatsApp.',
      waNeedTitle: 'Verify your WhatsApp number', verifiedShop: '✅ Verified shop', verifiedShopHelp: 'The phone or WhatsApp of this shop is its owner\'s verified WhatsApp number.',
      shopVerifyHelp: 'Get the ✅ Verified shop badge: verify your WhatsApp number. It must be this shop\'s phone or WhatsApp number.', shopVerifyBtn: '✅ Verify my WhatsApp',
      shopVerifyOther: 'Your verified WhatsApp (+91 {m}) is not this shop\'s phone or WhatsApp. Change it in ✎ Edit shop details to get the badge.',
      loyVerifiedUse: '📱 Your card uses your WhatsApp-verified number{m}.', luckyVerifiedUse: 'Lucky draw entries use your WhatsApp-verified number (we send a code on WhatsApp the first time).',
      redeemGetCode: '🎯 Get my code', redeemCodeTitle: 'Your code', redeemCodeHelp: 'Show this code at the counter. It counts when the shop enters it.',
      redeemCodeHelpWa: 'Send this code to the shop on WhatsApp to book your spot. Show it again when you visit.', redeemCodeDone: '✅ Used — you got this offer.',
      redeemBookCode: 'Hi {s}, I want to book a spot for your offer "{o}" (first {n} customers). My RightOffers code: {c}',
      redeemCodeLabel: 'Customer\'s 6-digit code', redeemCodeAdd: '✓ Confirm code', redeemByMobile: 'No code? Add the customer\'s mobile instead', redeemVerifiedTag: '✅ code', waVerified: 'WhatsApp number verified ✓', waVerifyBtn: '✅ Verify my WhatsApp number', waVerifiedLine: '✅ WhatsApp verified · +91 {m}', cancel: 'Cancel',
      memberAsk: '📱 Mobile number for new offer alerts (optional)', save: 'Save', later: 'Later', saved: 'Saved ✓',
      reportTitle: 'Report this offer', reportNote: 'Details (optional)', send: 'Send', reported: 'Thank you. Our team will check it.',
      rAdult: 'Adult content', rAbusive: 'Abusive words', rFake: 'Fake offer', rWrong: 'Wrong information', rOther: 'Other',
      error: 'Something went wrong. Please try again.', loading: 'Loading…', notFound: 'This offer has ended or was removed.',
      back: '← Back', close: 'Close',
      bizTitle: "Show your shop's offers to the whole town", bizText: 'Post posters, collect likes and get more calls.',
      perk1: '🖼️ 1 offer card with up to 3 swipe images', perk2: '📅 {d} days — each offer runs {x} days by default, up to {m}',
      perk3: '📋 Menu card free', perk4: '📊 Views, likes and calls stats', perk5: '🚀 Boost to the top for {bd} days at ₹{b}',
      perPack: '1 offer · 3 images · {d} days', createShop: 'Add your shop', addShop: '+ Another shop', editShop: 'Edit shop details',
      buyPack: 'Pay ₹{p} · 1 offer', renew: 'Renew — ₹{p}', addOffer: '+ New offer poster', viewPublic: 'Public page',
      shareShop: 'Share shop', slotsFree: '{f}/{t} slots free', planUntil: 'Plan till {d}', noPlan: 'No active plan',
      planExpired: 'Your plan has ended. Create a new offer — you pay ₹{p} only when you publish.', payAtPublish: 'Fill everything first — you pay ₹{p} only when you tap Publish.', howTitle: 'How it works', how1: '🏪 Add your shop — free', how2: '🎨 Upload or make your poster', how3: '👀 Check it & publish — first {n} offers free, then ₹{p}', reviewTitle: '👀 Check your offer', reviewHelp: 'This is how people will see it. Swipe the images.', reviewImages: '🖼️ {n} image(s)', reviewTill: '⏳ Runs till {d}', reviewCoupon: '🏷️ Coupon {c}', reviewOrder: '🛒 Online order link added', reviewVideo: '▶ Video link added', payIncludes: '1 offer · up to 3 images · {v} offer videos · {d} days', payPublish: '💳 Pay ₹{p} & publish', publishNow: '✅ Publish now', giveAndPublish: '🎁 Give pack & publish', backToEdit: '← Edit', discardDraft: 'Discard', payNote: 'Secure payment by Razorpay — UPI, cards or net banking. Your offer goes live right after payment.', payOffline: 'Online payment is not available yet. Call or WhatsApp us on 63825 95243 and we will activate your offer.', paidLive: '🎉 Payment received — your offer is live!', liveNow: '🎉 Your offer is live!', draftSaved: 'Your offer is saved on this phone. Finish it from your shop page.', draftNote: '📝 Your offer “{t}” is saved and ready.', draftPaidNote: '✅ Payment received — your saved offer “{t}” is ready to publish.', draftResume: 'Continue', confirmDiscard: 'Discard this saved offer?', hiddenShop: 'This shop is hidden by RightConnect: ',
      perkFree: '🎁 First {n} offers free — see your results, then pay', firstFree: 'First {n} offers free',
      freeLeft: '🎁 Your first {n} offers are free — {l} left. Each free offer runs up to {d} days. No payment needed.',
      freeRunning: '🎁 Your free offer is running. The next free one ({l} left) can start when it ends — or pay ₹{p} to add one now.',
      publishFree: '🎁 Publish free (offer {i} of {n})', freeIncludes: '1 offer · up to 3 images · {v} offer video · up to {d} days',
      freeNote: 'No payment needed. After your {n} free offers it is ₹{p} per offer for {pd} days.', liveFree: '🎉 Your free offer is live!',
      freeGone: 'Your free offer is not available now — you can pay to publish.',
      proofTitle: '📊 Your results so far', proofText: 'This is what your free offers brought you. Only you can see these numbers.',
      proofCalls: 'Calls & WhatsApp', proofCta: '💳 Continue for ₹{p} · {d} days', proofFreeCta: '🎁 Post your next free offer',
      proofHelp: 'Happy with the results? Keep your shop on top for ₹{p} per offer.',
      contactUs: 'Contact us', contactTitle: '🙋 Need help?', contactText: 'Call or WhatsApp us — we can make your poster and set up your offer for you.',
      contactCall: '📞 63825 95243', contactWa: '💬 WhatsApp us', contactPay: 'Payment problem? Call or WhatsApp 63825 95243.',
      statViews: 'Views', statLikes: 'Likes', statShares: 'Shares', statCalls: 'Calls', statWa: 'WhatsApp', statMaps: 'Directions', statClicks: 'Clicks', statShopViews: 'Shop views',
      yourOffers: 'Your offers', live: 'Live', hidden: 'Hidden', edit: 'Edit', remove: 'Delete', boost: '🚀 Boost ₹{p}',
      runAgain: 'Run again', boostedUntil: 'Featured till {d}', confirmDelete: 'Delete this offer? The poster disappears at once.',
      menuTitle: 'Menu card / price list', menuLocked: 'Menu cards are free after your first offer or the table QR free trial.',
      menuHelp: 'Up to {n} menu photos, or a PDF. Big photos and big PDFs are made smaller automatically.',
      addMenuImage: '+ Menu image', addMenuPdf: '+ PDF menu',
      shopName: 'Shop name', category: 'Category', phone: 'Phone number', whatsappNo: 'WhatsApp number (optional)', address: 'Address',
      place: 'Area / PIN code', placeHelp: 'Type your town or PIN and pick it from the list.', mapsUrl: 'Google Maps link (optional)',
      orderUrl: 'Online order link (optional)', about: 'About the shop (optional)', profileLink: 'RightConnect profile link (optional — shows your videos)',
      offerTitle: 'Offer title', discountLabel: 'Discount (e.g. 50% OFF, Only ₹99)', details: 'Details', couponCode: 'Coupon code (for online orders, optional)',
      videoUrl: 'YouTube Shorts / Instagram Reel link (optional)', festival: 'Festival offer (optional)', none: '— None —',
      endsOnLabel: 'End date', endsHelp: 'Leave empty for {x} days. Latest {d}.', poster: 'Offer poster',
      navPoster: 'Create poster', posterKicker: '✨ Free poster maker', posterHeadline: 'Make an eye-catching offer poster in 1 minute', posterSub: 'Type your offer, pick a style and download — free. Or let ChatGPT or Gemini design it for you.', posterPerk1: '🎨 6 festive styles', posterPerk2: '📱 Ready for WhatsApp status & printing', posterPerk3: '🤖 Ready-made ChatGPT / Gemini prompt', yourShop: 'Your shop', shopNameLabel: 'Shop name', shopPhoneLabel: 'Phone / WhatsApp', shopAreaLabel: 'Area / town', shopCatLabel: 'Shop type', yourShopName: 'Your shop name', publishThis: '📣 Publish this offer', posterCtaTitle: 'Show this offer to people near you', posterCtaText: 'Put your poster on RightOffers — customers in your area see it, like it and call you. ₹{p} for {d} days.', signInDownload: 'Sign in to download your poster — it is free. Your design is kept.', posterReadyOne: 'Your poster is ready — finish the offer details and publish.', posterReadyMany: 'Your poster is ready — tap “+ New offer poster” on the shop you want.', posterNeedShop: 'Add your shop first — your poster is kept and opens right after.', noPosterTitle: 'No poster? Make one in a minute', makeHere: '🎨 Make a poster here', makeAi: '🤖 Make with ChatGPT / Gemini', posterMakerBtn: '🎨 Poster maker', useForOffer: '📣 Use for new offer',
      analyticsBtn: '📊 Analytics', anTitle: '📊 Analytics', anDays: 'Last {n} days', anLoading: 'Loading your numbers…',
      anViews: 'Offer card views', anOpens: 'Offers opened', anShopViews: 'Shop page visits', anContacts: 'Calls, WhatsApp & directions',
      anVsPrev: 'vs previous {n} days', anNew: 'new', anDaily: 'Day by day', anLegendViews: 'Card views', anLegendOpens: 'Opened',
      anLegendContacts: 'Calls/WhatsApp/directions', anFunnel: 'From a glance to a customer', anFunnelViews: 'Saw your offer card',
      anFunnelOpens: 'Opened the offer', anFunnelShop: 'Visited your shop page', anFunnelContact: 'Called, WhatsApped or took directions',
      anHours: 'When people look at your offers (India time)', anPeak: 'Busiest time: {h}. Start offers and post on WhatsApp status just before it.',
      anAreas: 'Where your viewers are', anNoAreas: 'Viewers who choose their area show here.', anOffers: 'Every offer\'s results (running and past)',
      anNoOffers: 'No offers yet.', anOpenRate: '{p}% opened', anInPeriod: '{v} views · {o} opens in this period',
      anEmpty: 'No activity in this period yet. Share your shop link on WhatsApp to get your first views.',
      anSt_live: 'Live', anSt_paused: 'Turned off', anSt_ended: 'Ended', anSt_hidden: 'Hidden', anSt_deleted: 'Deleted',
      anBest: '🏆 Best offer', anTip: 'Tip: offers with a clear price in the title (e.g. "Biryani ₹99") get opened more.', makerTitle: 'Poster maker', makerHelp: 'Pick a colour and an icon (or your product photo). The poster updates as you type the offer title, discount and details.', makerTheme: 'Colour', makerIcon: 'Icon', makerPhoto: 'Product photo (optional — replaces the icon)', makerPhone: 'Show phone number', useThisPoster: '✅ Use this poster', downloadPoster: '⬇ Download', posterAdded: 'Poster added ✓ You can add 2 more images.', aiTitle: 'Make a poster with ChatGPT or Gemini', aiHelp: 'Free to use with a Google or ChatGPT account. AI posters look great, but check the spelling of prices and your phone number.', aiStyle: 'Style', aiLanguage: 'Text on poster', copyPrompt: '📋 Copy prompt', openChatgpt: 'Open ChatGPT ↗', openGemini: 'Open Gemini ↗', promptCopied: 'Prompt copied ✓ Paste it in the chat (long-press → Paste).', step1: 'Copy the prompt', step2: 'Open ChatGPT or Gemini and sign in', step3: 'Paste the prompt and send', step4: 'Open the image and tap Download', step5: 'Come back here and tap “Choose poster”', aiTip: 'Tip: if a word or price is wrong, reply “Fix the spelling: …” in the same chat.', makerTextTitle: 'Offer title', makerTextDiscount: 'Big text (e.g. 50% OFF, Buy 1 Get 1)', makerTextDetails: 'Details', makerTextCoupon: 'Coupon code', makerTextEnds: 'Valid till', specialOffer: 'SPECIAL OFFER', yourOffer: 'Your offer title', posterHelp: 'Choose up to 3 images — people swipe through them. Each is fitted to 4:5 automatically.', turnOff: '⏸ Turn off', turnOn: '▶ Turn on', offLabel: 'Turned off', offHelp: 'Hidden from visitors. The end date keeps running.', addImage: '+ Add image', imagesLabel: 'Images ({n}/3)', removeImage: 'Delete image', confirmImage: 'Delete this image?', swipePhotos: '← Swipe for more photos →', uploadingImages: 'Uploading images…', extraImageFailed: 'Offer published, but an extra image could not be added — use ＋ on the offer to try again.', choosePoster: '📷 Choose poster',
      publish: 'Publish', publishing: 'Publishing…', saving: 'Saving…', newOffer: 'New offer', editOffer: 'Edit offer',
      payOpening: 'Opening payment…', payVerifying: 'Checking payment…', paid: 'Payment received ✓ You can post your posters now!',
      boostPaid: 'Boost is live ✓', payPending: 'Payment is being confirmed. Do not pay again; refresh in a few minutes.',
      payCancelled: 'Payment cancelled.', payFailed: 'Payment failed. Please try again.',
      payUnavailable: 'Online payment is not available right now.', imageTooBig: 'Could not compress this image. Please choose a smaller one.',
      pdfTooBig: 'This PDF is too large to open on this device. Please upload photos of the menu pages.', pdfReading: '📄 Reading your PDF menu…', pdfPage: '📄 Making page {n} of {c} smaller…', pdfDone: '✓ Menu added — {n} page(s) as photos.', pdfPickTitle: '📄 Choose the menu pages to add', pdfPickHelp: 'Choose how to save it, then tick the pages you want.', pdfSaveAs: 'Save as', pdfModePhotos: '🖼️ Save as photos (best for phones)', pdfModePhotosHelp: 'Opens instantly on the shop page. You can add {l} more menu photos.', pdfModeOne: '📄 Save as one small PDF (under {k})', pdfModeOneHelp: 'All ticked pages in one PDF, up to {p} pages. Menu text becomes a picture.', pdfReplaces: 'Replaces your current PDF menu.', pdfSummaryOne: '{n} of {c} pages selected · {from} → under {k} as one PDF', pdfSaveOne: '✓ Make & save PDF ({n} pages)', pdfMaking: 'Making PDF — page {n} of {c}…', pdfSavingOne: 'Saving PDF…', menuPdfOpen: '📖 Open full menu', qrTitle: '📱 Table QR — menu, reviews & lucky draw', qrHelp: 'Print this QR and keep it on every table. Customers scan it to see your menu, send you private feedback and enter your lucky draw.', qrOn: '✅ Reviews on till {d}', qrOff: '⏸ Reviews off', qrTrialTag: '🎁 First {d} days free', qrStats: '📷 {s} scans', qrReviewsBtn: '⭐ Reviews ({n})', qrNew: '{n} new', qrDownload: '⬇️ Download table QR', qrOpenPage: '👁 Open QR page', qrTrialBtn: '🎁 Start {d} days free', qrBuyBtn: '💳 ₹{p} · {d} days', qrRenewBtn: '💳 Renew ₹{p} · {d} days', qrGrant: '🎁 Give QR plan', qrMenuAlways: 'Your menu QR always works. Reviews and lucky draws need the QR plan.', qrGoogleHint: 'Tip: add your Google review link in ✎ Edit shop details — happy customers will also be asked to review you on Google.', qrTrialStarted: '🎉 Reviews are on for {d} days. Download your table QR!', qrPaid: '🎉 QR plan active — reviews are on.', qrPerPack: 'Table QR · {d} days', qrWelcome: 'Welcome! 🙏 What would you like to do?', qrSeeMenu: 'See menu', qrMenuPages: '{n} page(s)', qrNoMenuYet: 'Menu coming soon', qrRate: 'Rate & review', qrRateSmall: 'Only the shop owner sees it', qrOffersToday: '🔥 {n} offer(s) running today', qrMoreOffers: '🔥 More offers near you · RightOffers', qrNotActive: 'This QR code is not active.', qrMenuEmpty: 'The shop has not added its menu yet. Please ask at the counter.', qrMenuPage: 'Menu page {n}', qrTapZoom: 'Tap a page to zoom', rateTitle: '⭐ How was your experience?', rateLabels: 'Poor|Okay|Good|Very good|Excellent!', rateTags: '😋 Tasty food|⚡ Quick service|🧼 Clean place|💰 Good price|😊 Friendly staff', rateComment: 'Anything to tell the owner? (optional)', rateName: 'Your name (optional)', rateSend: 'Send feedback', rateSending: 'Sending…', rateChoose: 'Tap the stars to rate first.', ratePrivate: '🔒 Only the shop owner sees this.', rateThanks: 'Thank you! Your feedback reached {s}.', rateGoogle: '⭐ Also review us on Google', rateGoogleHelp: 'It helps this shop a lot — it takes 10 seconds.', reviewsTitle: '⭐ Customer reviews', reviewsEmpty: 'No reviews yet. Keep your table QR where customers can see it.', reviewsAvg: '{a} ★ from {n} review(s)', reviewsMore: 'Show more', reviewsNewTag: 'NEW', reviewsPrivate: 'Only you can see these reviews.', confirmReview: 'Delete this review?', anonymous: 'Customer', qrCardTitle: '⬇️ Table QR card', qrCardHelp: 'Print it and keep it on each table, the counter and the door. It always opens your latest menu.', qrStyle: 'Style', qrFormat: 'Size', qrFormatTable: 'Table card (A6)', qrFormatSticker: 'Square sticker', qrHeadline: 'Headline', qrHeadlineDefault: 'Scan for Menu', qrSubDefault: '& share your feedback', qrShowPhone: 'Show shop phone number', qrDownloadPng: '⬇️ Download PNG', qrDownloadPdf: '🖨️ Download PDF (print)', qrMaking: 'Making…', qrThemeMidnight: 'Midnight gold', qrThemeFestive: 'Festive red', qrThemeClean: 'Clean white', qrChipMenu: '📖 Menu', qrChipReview: '⭐ Review', qrChipOffers: '🔥 Offers', qrFailed: 'Could not make the QR code. Please check your internet and try again.', googleReviewUrl: 'Google review link (optional)', qrTrialAuto: '🎁 Free {d} days — starts with your first review or lucky draw', drawTitle: '🎁 Lucky draw', drawHelp: 'Customers enter with their bill number and mobile from the table QR. You pick the winner here.', drawStart: '🎁 Start a lucky draw', drawNone: 'No lucky draw running.', drawRunning: 'Running · ends {d}', drawEnded: 'Entries closed {d} · pick the winner', drawEntries: '👥 Entries ({n})', drawPick: '🏆 Pick winner', drawCancel: 'Cancel draw', drawRedraw: '🔁 Pick another', drawCall: '📞 Call winner', drawWinnerIs: '🏆 Winner: {n} · Bill {b}', drawWinnerHelp: 'Check the bill number on your shop bill before giving the prize.', drawPast: 'Past draws', drawFormTitle: '🎁 Start a lucky draw', drawPrize: 'Prize', drawPrizePh: 'e.g. Free family biryani', drawDetails: 'Rules (optional)', drawDetailsPh: 'e.g. Bills above ₹300. Winner announced on Sunday.', drawEnds: 'Last day for entries', drawEndsHelp: 'Up to {m} days. Entries close at midnight (India time).', drawCreate: 'Start draw', drawStarted: '🎉 Lucky draw started. Customers can enter from your table QR.', drawConfirmPick: 'Pick a winner now? Entries will close.', drawConfirmRedraw: 'The current winner will be marked not valid and a new winner picked. Continue?', drawConfirmCancel: 'Cancel this lucky draw? Customers can no longer enter.', drawPicked: '🏆 Winner picked!', drawEntriesTitle: '👥 Lucky draw entries', drawNoEntries: 'No entries yet.', drawMasked: 'Mobile numbers are hidden. Only the winner\'s number is shown.', drawNotValid: 'Not valid', qrDraw: 'Lucky draw', qrDrawSmall: 'Win: {p}', qrWinner: '🏆 {p} — won by {n} (bill {b})', qrWinnerAnon: 'a customer', luckyTitle: '🎁 Lucky draw', luckyEnds: 'Entries close {d}', luckyBill: 'Bill number', luckyBillPh: 'As printed on your bill', luckyMobile: 'Mobile number', luckyName: 'Your name (optional)', luckyConsent: 'The shop may call me on this number if I win. My number is used only for this lucky draw.', luckySend: '🎁 Enter lucky draw', luckySending: 'Entering…', luckyDone: '🎉 You\'re in! Bill {b} is entered.', luckyDoneMore: 'Bills entered from this number: {n}. Keep your bill safe — the shop will call the winner.', luckyConsentNeeded: 'Please tick the box to agree.', luckyNeedBill: 'Enter the bill number printed on your bill.', luckyNeedMobile: 'Enter a valid 10-digit mobile number.', luckyAlso: '🎁 Also enter the lucky draw — {p}', luckyRateToo: '⭐ Rate us too', luckyReviewOk: 'Feedback sent. ', contactsBtn: '📲 Customers ({n})', contactsTitle: '📲 Your customers', contactsHelp: 'People who left their mobile on your table QR and agreed to hear about your offers. Share offers with them on WhatsApp — please do not spam.', contactsCsv: '⬇️ Download CSV', contactsCount: '{n} customer(s)', contactsVisits: '{n} visit(s)', contactsEmpty: 'No customers yet. They join when they leave their mobile with a review.', contactsConfirmDelete: 'Remove this customer from your list?', contactsWaText: 'Hi! This is {s}. ', qrDrawBanner: 'Lucky draw — win {p}!', qrDrawBannerHelp: 'Rate & review with your bill number to enter · closes {d}', qrRateDraw: 'Review + bill = lucky draw entry', rateDrawTitle: 'Join the lucky draw — win {p}', rateDrawHelp: 'Give stars, write a short review, then add your bill number and mobile. One entry per mobile. Closes {d}.', rateOffersTitle: 'Get offers from {s} (optional)', rateOffersHelp: 'Leave your mobile to hear about new offers, discounts and lucky draws first.', rateConsent: '{s} may contact me on this number about offers and the lucky draw.', rateCommentDraw: 'Your review (needed for the lucky draw)', rateDrawNeedReview: 'Write a short review (at least 10 letters) to join the lucky draw.', rateEntered: '🎁 You are in the lucky draw with bill {b}!', rateEnteredHelp: 'Keep your bill safe. The winner is picked after {d} and the shop will call you.', rateContactSaved: '📲 Done! {s} will share new offers and lucky draws with you.', optional: '(optional)', googleReviewHelp: 'From Google Business Profile → Ask for reviews. Shown to happy customers after a 4–5 star review.', menuCoverKicker: 'Menu card', menuCoverCta: 'Tap to open menu →', pdfOneDone: '✓ Menu PDF saved — {from} → {to}.', pdfTooManyPages: 'Too many pages to fit in one small PDF. Untick some pages or save as photos.', pdfMany: 'This PDF has {c} pages — showing the first {s}.', pdfPageLabel: 'Page {n}', pdfSummary: '{n} of {c} pages selected · {from} → {to} after compressing · {l} more allowed', pdfSave: '✓ Save {n} page(s)', pdfSaving: 'Saving {n} of {c}…', pdfSavedSome: '{n} page(s) saved.', pdfFailed: 'Could not read this PDF. Please upload photos of the menu pages instead.', menuFull: 'You already have {m} menu photos. Delete one to add more.', menuPhotoMany: '📋 Adding menu photo {n} of {c}…', choosePosterFirst: 'Choose a poster first.',
      ownerMemberPhone: 'Your account', loginNeeded: 'Sign in to see your shop dashboard here.',
      cat_food: 'Restaurant', cat_bakery: 'Bakery & sweets', cat_grocery: 'Grocery', cat_textiles: 'Textiles', cat_fashion: 'Fashion & footwear', cat_jewellery: 'Jewellery',
      cat_mobile: 'Mobiles', cat_electronics: 'Electronics', cat_home: 'Home needs', cat_beauty: 'Beauty & salon', cat_health: 'Health & pharmacy',
      cat_education: 'Education & coaching', cat_auto: 'Automobile', cat_hardware: 'Hardware', cat_services: 'Services', cat_other: 'Other',
      fest_pongal: 'Pongal', fest_tamil_new_year: 'Tamil New Year', fest_aadi: 'Aadi sale', fest_vinayagar: 'Vinayagar Chathurthi', fest_ayudha_pooja: 'Ayudha Pooja',
      fest_diwali: 'Diwali', fest_christmas: 'Christmas', fest_ramzan: 'Ramzan', fest_new_year: 'New Year', fest_other: 'Festival',
      orderBtn: 'Order on WhatsApp', orderTitle: 'Order from {s}', orderHelp: 'Your order goes straight to the shop on WhatsApp. RightOffers takes no commission.',
      orderPickup: '🥡 Pick up', orderDelivery: '🛵 Home delivery', orderTable: '🍽️ Book a table', orderType: 'How?',
      orderWhat: 'What would you like?', orderWhatPh: 'e.g. 2 × Chicken biryani, 1 × Parotta', orderTableNote: 'Anything to tell the shop? (optional)',
      orderSeeMenu: '📋 See menu', orderWhen: 'When? (optional)', orderDate: 'Date', orderTime: 'Time', orderPeople: 'People',
      orderName: 'Your name', orderAddress: 'Delivery address', orderAddressPh: 'House no., street, landmark',
      orderSend: 'Send on WhatsApp', orderNeedItems: 'Type what you want to order.', orderNeedAddress: 'Add your delivery address.',
      orderNeedTime: 'Choose the date and time for the table.',
      orderPrivacy: 'RightOffers does not save your order. WhatsApp opens with the message — tap Send there. Your name and address are remembered on this phone only.',
      orderMsgOrder: '🛍️ New order (via RightOffers)', orderMsgTable: '🍽️ Table booking (via RightOffers)', orderMsgItems: 'Order', orderMsgWhen: 'Time',
      orderMsgName: 'Name', orderMsgAddress: 'Address', orderMsgDate: 'Date', orderMsgPeople: 'People', orderMsgNote: 'Note', orderAsap: 'As soon as possible',
      orderSettings: '🛍️ Orders on WhatsApp — 0% commission', orderTakes: 'Take orders on WhatsApp (customers pick up)',
      orderHomeDelivery: 'I do home delivery', orderTableBooking: 'Customers can book a table', orderNote: 'Note for customers (optional)',
      orderNotePh: 'e.g. Free delivery within 3 km · Minimum order ₹200', statOrders: 'WhatsApp orders',
      loyaltyTitle: '🎟️ Loyalty card', loyaltyHelp: 'Reward regular customers. They create their card by signing in with their WhatsApp-verified mobile; at the counter you search the mobile and add the visit or the bill amount. When they reach a reward, give it and tap Give.',
      loyaltySetup: 'Set up', loyaltyEdit: 'Edit', loyaltyCards: 'Customer cards ({n})', loyaltyNeedsQr: 'Works while the table QR plan (or its free trial) runs, like reviews and lucky draws.',
      loyaltyPerVisit: 'Per visit', loyaltyPerSpend: 'Per spend (₹)', loyaltyHow: 'How do customers earn?',
      loyaltyPerVisitHelp: 'Each visit adds 1. Good for cafés and salons.', loyaltyPerSpendHelp: 'Each bill adds its amount. Fair when bills are very different.',
      loyaltyRewards: 'Rewards (up to 3)', loyaltyNeedVisits: 'Visits', loyaltyNeedSpend: 'Spend ₹', loyaltyReward: 'Reward', loyaltyRewardPh: 'e.g. Free dessert',
      loyaltyExpiry: 'Each visit or bill counts for 6 months. A reward given is taken off the total.', loyaltyTurnOff: 'Turn off', loyaltyOffDone: 'Loyalty card turned off',
      loyaltyNeedOne: 'Add at least one reward with its amount.',
      loyaltyListTitle: 'Loyalty cards', loyaltyListHelp: 'Search the customer\'s mobile, then add their visit or bill. Give a reward only when it shows 🎉.',
      loyaltySearch: 'Mobile number or last 4 digits', loyaltyNoMatch: 'No card for this number. Ask the customer to tap "Get loyalty card" on your shop page or table QR.',
      loyaltyEmpty: 'No cards yet. Customers get one from your shop page or table QR.', loyaltyAddVisit: '+1 visit', loyaltyAmountPh: 'Bill ₹', loyaltyBillNoPh: 'Bill no. (optional)',
      loyaltyAdd: 'Add', loyaltyAdded: 'Added ✓', loyaltyGive: '🎁 Give {r}', loyaltyConfirmGive: 'Give "{r}" to {m}? {n} will be taken off the card.', loyaltyGiven: 'Reward given ✓',
      loyaltyUndo: 'Undo', loyaltyUndone: 'Removed', loyaltyRemoveCard: 'Remove card', loyaltyConfirmRemove: 'Remove the card of {m}? Use this only if it was made with a wrong number.',
      loyaltyLastGiven: '🎁 Last reward given {d}', loyaltyGivenToday: '⚠️ A reward was already given today ({d})', loyaltyNeedAmount: 'Enter the bill amount.',
      loyVisits: '{n} visits', loyVisit1: '1 visit', loyReadyNow: '🎉 Ready: {r}', loyMore: '{n} more to get {r}', loyAllDone: 'All rewards reached 🎉',
      loyEarnVisit: '+1 visit', loyEarnSpend: '+₹{n}', loyClaim: '🎁 {r}', loyBill: 'bill {b}',
      loyGetCard: '🎟️ Get loyalty card', loyCardBtn: '🎟️ Loyalty card', loyJoinTitle: '🎟️ {s} loyalty card', loyJoinHelp: 'Earn rewards every time you visit. The shop finds your card by your mobile number.',
      loySignIn: 'Sign in to get your card', loySignInHelp: 'Your card is saved to your account and your WhatsApp-verified mobile, so only you can use it.',
      loyMobile: 'Your mobile number', loyName: 'Your name', loyConsent: 'I agree {s} can see my name, mobile and visits for this loyalty card.',
      loyJoin: 'Get my card', loyJoining: 'Creating your card…', loyJoined: 'Your card is ready! Tell the shop your mobile number when you pay.',
      loyShowAtCounter: 'At the counter, tell them your mobile number.', loyClosed: 'This shop\'s loyalty card is paused. Your balance is kept.',
      loyLeave: 'Delete this card', loyConfirmLeave: 'Delete your card at {s}? Your balance there will be lost.', loyLeft: 'Card deleted',
      loyMyTitle: '🎟️ My loyalty cards', loyMySub: 'All your shop loyalty cards in one place.', loyMyEmpty: 'No cards yet. Open a shop with 🎟️ Loyalty card and tap "Get loyalty card".',
      loyMyReady: '{n} reward(s) ready to claim', loyMySignIn: 'Sign in to see your loyalty cards.', loyMonthly: 'Last 6 months', loyRecent: 'Recent', loyOpenShop: 'Open shop',
      loyTotalSpend: 'spent (last 6 months)', loyTotalVisits: 'visits (last 6 months)', loyBalanceSpend: 'on your card', loyBalanceVisits: 'on your card',
      deal_bogo: 'Buy 1 Get 1', deal_b2g1: 'Buy 2 Get 1', deal_buy_get: 'Buy more, get free', deal_percent: '% off', deal_flat: 'Flat ₹ off',
      deal_combo: 'Combo', deal_free_gift: 'Free gift', deal_special_price: 'Special price', allDeals: 'All deals', discountAtLeast: '{p}%+ off', discountOff: '{p}% off',
      dealAutoNote: 'Detected automatically from the offer text — may not be exact. Please check with the shop.',
      dealAutoShort: 'auto', dealLabel: 'Deal type', dealAutoOption: '✨ Detect automatically from my text', dealHelp: 'Pick it so shoppers can find your offer under the right deal. If you leave it on automatic, we guess from your text and show “may not be exact”.',
      discountPctLabel: 'Discount % (optional)', discountPctHelp: 'Helps shoppers who filter by 10%+, 25%+ or 50%+ off.', dealDetected: 'Deal: {d} (detected automatically — edit to change)', dealOwner: 'Deal: {d}',
      topRated: '4+ rated', ratingHelp: 'Average of {n} customer reviews from the shop\'s table QR',
      showRating: '⭐ Show my star rating to customers', showRatingHelp: 'Shows the average stars from your table-QR reviews on your shop and offers once you have 3 or more. Review text stays private.',
      chatOpen: 'Ask us', chatTitle: '🤖 Offers assistant', chatSub: 'Ask for offers, deals or a shop\'s menu', chatHuman: 'Talk to our team on WhatsApp · 63825 95243',
      chatPlaceholder: 'e.g. biryani, 636101, buy 1 get 1', chatSend: 'Send', chatError: 'Sorry, I could not answer just now. Please try again.',
      navForShops: 'For shops', pitchFold: 'ℹ️ How RightOffers works & pricing', navMyCards: 'My cards', accountLabel: 'Your account', menuCards: 'My loyalty cards', menuShops: 'My shops & offers',
      menuVerify: 'Verify my WhatsApp', viaGoogle: 'Signed in with Google', viaWhatsApp: 'Signed in with WhatsApp', accountUser: 'RightOffers user',
      videoCardFlag: '▶ Video', videoWatch: 'Watch video', videoShareText: '▶ {t} — {s}', videoMoreOffers: 'Videos from shops near you',
      endsPlanNote: 'Your plan ends {d}, so this cannot run longer. Buy a new pack to extend it into the next month.',
      sharesLabel: '{n} shares', likesLabel: '{n} likes',
      extendBtn: '⏩ Extend {d} days · ₹{p}', extendTitle: 'Extend offer · {d} days',
      extendConfirm: 'Extend "{o}" for {d} more days from today for ₹{p}? Likes, views and the share link stay the same.',
      extendPaid: 'Offer extended till {d} ✓', endsPlanNoteOffer: 'Your plan ends {d}. Use ⏩ Extend on this offer to run it {n} more days.',
    },
  };
  // Deal types: keys match rules.DEAL_TYPES in the API (test_offers.py fails if they differ).
  const DEAL_TYPES = { bogo: '🎁', b2g1: '🛍️', buy_get: '🛒', percent: '🏷️', flat: '💸', combo: '🍱', free_gift: '🎀', special_price: '💰' };
  const DISCOUNT_FILTERS = [10, 25, 50];
  const CATEGORY_ICONS = { food: '🍛', bakery: '🍰', grocery: '🛒', textiles: '🧵', fashion: '👟', jewellery: '💍', mobile: '📱', electronics: '📺', home: '🏠', beauty: '💇', health: '💊', education: '📚', auto: '🚗', hardware: '🔧', services: '🛠️', other: '✨' };
  const THEME_KEY = 'oor-offers-theme';
  const CATEGORIES = ['food', 'bakery', 'grocery', 'textiles', 'fashion', 'jewellery', 'mobile', 'electronics', 'home', 'beauty', 'health', 'education', 'auto', 'hardware', 'services', 'other'];
  const FESTIVALS = ['pongal', 'tamil_new_year', 'aadi', 'vinayagar', 'ayudha_pooja', 'diwali', 'christmas', 'ramzan', 'new_year', 'other'];
  // Same keys and order as rules.PRODUCT_TYPES in the backend (feed product chips and the owner's suggested tags).
  const PRODUCT_TYPES = {
    food: ['biryani', 'chicken', 'grill', 'shawarma', 'pizza', 'burger', 'parotta', 'meals', 'tiffin', 'seafood', 'juice', 'ice cream'],
    bakery: ['cake', 'sweets', 'snacks', 'bread', 'cookies', 'coffee'],
    grocery: ['rice', 'oil', 'dal', 'vegetables', 'fruits', 'dairy', 'masala'],
    textiles: ['sarees', 'silk', 'cotton', 'churidar', 'dhoti', 'kids wear', 'bedsheets'],
    fashion: ['footwear', 'shirts', 'jeans', 'kurtis', 'kids wear', 'bags', 'watches'],
    jewellery: ['gold', 'silver', 'diamond', 'bridal', 'chains', 'earrings', 'bangles'],
    mobile: ['smartphones', 'iphone', 'accessories', 'repair', 'recharge'],
    electronics: ['tv', 'ac', 'fridge', 'washing machine', 'laptop', 'appliances'],
    home: ['furniture', 'kitchenware', 'decor', 'mattress'],
    beauty: ['haircut', 'facial', 'makeup', 'spa', 'cosmetics', 'mehendi'],
    health: ['medicines', 'checkup', 'dental', 'eye care', 'gym', 'ayurveda'],
    education: ['tuition', 'computer course', 'spoken english', 'music', 'dance', 'exams'],
    auto: ['bike', 'car', 'tyres', 'car wash', 'spares', 'helmets'],
    hardware: ['paints', 'electricals', 'plumbing', 'tools', 'tiles', 'cement'],
    services: ['repair', 'cleaning', 'tailoring', 'laundry', 'photography', 'travel', 'printing', 'events'],
    other: [],
  };
  const MAX_TAGS = 8;
  const UPPER_TAGS = ['tv', 'ac'];
  const tagLabel = (key) => (UPPER_TAGS.includes(key) ? key.toUpperCase() : key.charAt(0).toUpperCase() + key.slice(1));
  const cleanTag = (value) => String(value || '').trim().replace(/^#+/, '').replace(/\s+/g, ' ').trim().toLowerCase();
  const TABS = [['trending', 'tabTrending'], ['live', 'tabLive'], ['new', 'tabNew'], ['ending', 'tabEnding'], ['liked', 'tabLiked'], ['festival', 'tabFestival']];

  const state = {
    lang: 'en',
    view: 'offers', tab: 'trending', category: '', product: '', deal: '', minDiscount: 0, q: '', page: 1, total: 0, offers: [], loading: false,
    videos: [], videoPage: 1, videoTotal: 0, shops: [], shopPage: 1, shopTotal: 0, shopCategory: '', shopQ: '',
    votes: {}, client: null, session: null, waSignin: false, config: null, dashboard: null, viewer: null, shop: null, spotTimer: null, myCards: null, videoLikes: new Set(),
  };

  // ---------- helpers ----------
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = (url) => (typeof url === 'string' && (/^https:\/\//i.test(url) || /^\/(?!\/)/.test(url)) ? url : '');
  function t(key, vars = {}) {
    let text = (STRINGS[state.lang] && STRINGS[state.lang][key]) || STRINGS.en[key] || key;
    for (const [name, value] of Object.entries(vars)) text = text.split(`{${name}}`).join(String(value));
    return text;
  }
  const rupees = (paise) => Math.round((paise || 0) / 100);
  const place = () => (window.RCLocation ? window.RCLocation.place(null) : null);
  const placeLabel = () => { const p = place(); return p ? (window.RCLocation.label(p) || p.pincode) : ''; };
  // The front-page title follows the visitor's place: "Namma Oorula Offers" until a location is set, then "Namma Idappadi-la Offers".
  function renderHeroTown() {
    const p = place();
    const town = (p?.area || p?.district || '').trim();
    const short = town.length > 18 && p?.district ? p.district : town;
    const title = $('#hero-town');
    if (title) title.textContent = short ? t('heroTownIn', { p: short }) : t('heroTown');
    const kicker = $('#hero-kicker');
    if (kicker) kicker.textContent = short ? t('kickerIn', { p: placeLabel() }) : t('kicker');
    document.title = short ? `${t('heroTownIn', { p: short })} · RightOffers` : 'RightOffers · Namma Oorula Offers from local shops | RightConnect';
  }
  function fmtDate(value) {
    try { return new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }); } catch (_) { return ''; }
  }
  function endsText(value) {
    const ms = new Date(value).getTime() - Date.now();
    if (ms <= 0) return t('ended');
    const hours = Math.ceil(ms / 3_600_000);
    if (hours <= 12) return t('endsHours', { n: hours });
    const end = new Date(value);
    const today = new Date();
    if (end.toDateString() === today.toDateString()) return t('endsToday');
    const days = Math.ceil(ms / 86_400_000);
    return days <= 7 ? t('endsDays', { n: days }) : t('endsOn', { d: fmtDate(value) });
  }
  const endsWithinDay = (offer) => { const left = new Date(offer.ends_at).getTime() - Date.now(); return left > 0 && left <= 86_400_000; };
  function countdownText(value) {
    const left = Math.max(0, new Date(value).getTime() - Date.now());
    const pad = (n) => String(n).padStart(2, '0');
    return `${pad(Math.floor(left / 3_600_000))}:${pad(Math.floor(left / 60_000) % 60)}:${pad(Math.floor(left / 1000) % 60)}`;
  }
  function fmtTime(value) {
    const match = /^(\d{2}):(\d{2})/.exec(value || '');
    if (!match) return '';
    const hour = Number(match[1]);
    return `${hour % 12 || 12}:${match[2]} ${hour < 12 ? 'AM' : 'PM'}`;
  }
  const CLOSED_STATES = ['starts_at', 'closed', 'out_of_stock', 'sold_out'];
  const STATE_ICONS = { live: '', crowded: '👥', ending_soon: '⏳', starts_at: '⏰', closed: '🌙', out_of_stock: '❌', sold_out: '🎯' };
  const verifiedBadge = (shop) => (shop?.verified ? ` <span class="verified-badge" title="${esc(t('verifiedShopHelp'))}">${esc(t('verifiedShop'))}</span>` : '');
  // Public stars: only sent by the API when the owner shows them and there are 3+ reviews.
  const ratingHtml = (shop) => (shop?.rating ? ` <span class="rating-badge" title="${esc(t('ratingHelp', { n: shop.rating_count }))}">★ ${esc(Number(shop.rating).toFixed(1))} <small>(${esc(shop.rating_count)})</small></span>` : '');
  const redeemLeft = (offer) => Math.max(0, (offer.redeem_limit || 0) - (offer.redeem_count || 0));
  function stateText(offer) {
    const at = fmtTime(offer.live_time);
    switch (offer.live_state) {
      case 'crowded': return t('stCrowded');
      case 'ending_soon': return t('stEnding');
      case 'starts_at': return t('stStarts', { t: at });
      case 'closed': return at ? t('stClosed', { t: at }) : t('stClosedDay');
      case 'out_of_stock': return at ? t('stOutBack', { t: at }) : t('stOut');
      case 'sold_out': return t('stSoldOut', { n: offer.redeem_limit });
      default: return t('stLive');
    }
  }
  const stateHtml = (offer) => `<span class="state ${esc(offer.live_state || 'live')}">${STATE_ICONS[offer.live_state] ? `${STATE_ICONS[offer.live_state]} ` : ''}${esc(stateText(offer))}</span>`;
  // "First N customers" offers: progress, how to get it, and a WhatsApp booking button when the owner takes bookings.
  function redeemBoxHtml(offer) {
    if (!offer.redeem_limit) return '';
    const n = offer.redeem_limit;
    const left = redeemLeft(offer);
    const pct = Math.min(100, Math.round(((offer.redeem_count || 0) / n) * 100));
    const mine = state.redeemCodes?.[offer.id];
    const canBook = offer.redeem_mode === 'whatsapp' && /^\d{10}$/.test(offer.book_whatsapp || '');
    const bookLink = (text) => `<a class="pill-btn glow" href="https://wa.me/91${esc(offer.book_whatsapp)}?text=${encodeURIComponent(text)}" target="_blank" rel="noopener" data-book>${esc(t('redeemBook'))}</a>`;
    let book = '';
    if (mine) {
      // A claim code from the customer's WhatsApp-verified account: show it, and send it when booking on WhatsApp.
      book = `<div class="redeem-code"><small>${esc(t('redeemCodeTitle'))}</small><strong>${esc(mine.code)}</strong>
        <small>${esc(mine.confirmed ? t('redeemCodeDone') : t(canBook ? 'redeemCodeHelpWa' : 'redeemCodeHelp'))}</small></div>
        ${canBook && !mine.confirmed ? bookLink(t('redeemBookCode', { s: offer.shop?.name || '', o: offer.title, n, c: mine.code })) : ''}`;
    } else if (left && state.waSignin) {
      book = `<button class="pill-btn glow" type="button" data-redeem-code="${esc(offer.id)}">${esc(t('redeemGetCode'))}</button>`;
    } else if (left && canBook) {
      book = bookLink(t('redeemBookText', { s: offer.shop?.name || '', o: offer.title, n }));
    }
    return `<div class="redeem-box${left ? '' : ' full'}">
      <div class="redeem-top"><strong>${esc(left ? t('redeemProgress', { c: offer.redeem_count || 0, n, l: left }) : t('stSoldOut', { n }))}</strong></div>
      <div class="redeem-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${n}" aria-valuenow="${offer.redeem_count || 0}"><i style="width:${pct}%"></i></div>
      <small>${esc(left ? t(offer.redeem_mode === 'whatsapp' ? 'redeemHowWhatsapp' : 'redeemHowVisit', { n }) : t('redeemFull', { n }))}</small>
      ${book ? `<div class="actions">${book}</div>` : ''}</div>`;
  }
  async function getRedeemCode(offerId, button) {
    button.disabled = true;
    if (state.waSignin && !verifiedMobile() && !(await ensureMobile('signInLike'))) { button.disabled = false; return; }
    try {
      const mine = await api(`/offers/${offerId}/redeem-code`, { method: 'POST', auth: true });
      state.redeemCodes = { ...(state.redeemCodes || {}), [offerId]: mine };
      const box = button.closest('.redeem-box');
      const offer = state.viewer?.offer?.id === offerId ? state.viewer.offer : findOffer(offerId);
      if (box && offer) box.outerHTML = redeemBoxHtml({ ...offer, redeem_count: mine.count });
    } catch (problem) {
      button.disabled = false;
      if (problem.needsLogin) askLogin('signInLike'); else toast(errorText(problem), true);
    }
  }
  const hoursText = (offer) => (offer.open_time && offer.close_time ? t('hoursRange', { a: fmtTime(offer.open_time), b: fmtTime(offer.close_time) }) : t('hoursAllDay'));
  const isFresh = (offer) => Date.now() - new Date(offer.starts_at).getTime() < 48 * 3_600_000;
  const initial = (name) => esc((String(name || '?').trim()[0] || '?').toUpperCase());
  function toast(message, bad = false, ms = 3200) {
    $$('.toast').forEach((node) => node.remove());
    const node = document.createElement('div');
    node.className = `toast${bad ? ' bad' : ''}`;
    node.setAttribute('role', 'status');
    node.textContent = message;
    document.body.append(node);
    setTimeout(() => node.remove(), ms);
  }
  const CONTACT_TEL = 'tel:+916382595243';
  const CONTACT_WA = `https://wa.me/916382595243?text=${encodeURIComponent('Hi, I need help with RightOffers')}`;
  const contactLinksHtml = () => `<a class="pill-btn small" href="${CONTACT_TEL}">${esc(t('contactCall'))}</a>
    <a class="pill-btn small wa" href="${CONTACT_WA}" target="_blank" rel="noopener">${esc(t('contactWa'))}</a>`;
  // A new offer with no paid slot can still go out free (first few offers, one at a time).
  const freeReady = (shop) => !state.dashboard?.is_admin && shop.free_slots <= 0 && shop.free_left > 0 && !shop.free_running;
  function errorText(problem) { return (problem && problem.message) || t('error'); }
  function loadScript(src) {
    return new Promise((resolve, reject) => {
      if ($(`script[src="${src}"]`)) { resolve(); return; }
      const script = document.createElement('script');
      script.src = src; script.async = true; script.onload = resolve; script.onerror = () => reject(new Error(t('payUnavailable')));
      document.head.append(script);
    });
  }
  async function api(path, { method = 'GET', body, auth = false, raw = null, contentType, retried = false } = {}) {
    const headers = {};
    if (auth || state.session) {
      const token = state.client ? (await state.client.auth.getSession()).data.session?.access_token : null;
      if (token) headers.Authorization = `Bearer ${token}`;
      else if (auth) throw Object.assign(new Error(t('signInLike')), { needsLogin: true });
    }
    let payload;
    if (raw) { payload = raw; headers['Content-Type'] = contentType || 'application/octet-stream'; }
    else if (body !== undefined) { payload = JSON.stringify(body); headers['Content-Type'] = 'application/json'; }
    const response = await fetch(`${API}${path}`, { method, headers, body: payload });
    // 428: this needs a WhatsApp-verified mobile. Verify it (signing in with WhatsApp if needed), then try once more.
    if (response.status === 428 && !retried && state.waSignin) {
      if (await ensureMobile('signInLike', body?.mobile || '')) return api(path, { method, body, auth, raw, contentType, retried: true });
    }
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      const detail = typeof data.detail === 'string' ? data.detail
        : Array.isArray(data.detail) && data.detail[0] ? String(data.detail[0].msg || '').replace(/^Value error, /, '') : '';
      throw Object.assign(new Error(detail || t('error')), { status: response.status, needsLogin: response.status === 401 });
    }
    return response.status === 204 ? null : response.json();
  }
  // ---------- text ----------
  function applyLanguage() {
    $$('[data-t]').forEach((node) => { node.textContent = t(node.dataset.t); });
    $$('[data-tp]').forEach((node) => { node.placeholder = t(node.dataset.tp); });
    $$('[data-ta]').forEach((node) => { node.setAttribute('aria-label', t(node.dataset.ta)); });
  }

  // ---------- sheets ----------
  function openSheet(html, { onClose } = {}) {
    closeSheet();
    const scrim = document.createElement('div');
    scrim.className = 'scrim';
    scrim.innerHTML = `<div class="sheet" role="dialog" aria-modal="true">${html}</div>`;
    const close = () => { scrim.remove(); document.removeEventListener('keydown', onKey); if (!$('.viewer')) document.body.classList.remove('locked'); onClose?.(); };
    const onKey = (event) => { if (event.key === 'Escape') close(); };
    scrim.addEventListener('click', (event) => { if (event.target === scrim) close(); });
    scrim.addEventListener('click', (event) => { if (event.target.closest('[data-close]')) close(); });
    document.addEventListener('keydown', onKey);
    document.body.append(scrim);
    document.body.classList.add('locked');
    scrim.closeSheet = close;
    $('input, select, textarea, button', scrim)?.focus();
    return scrim;
  }
  function closeSheet() { $$('.scrim').forEach((node) => node.closeSheet ? node.closeSheet() : node.remove()); }
  function askLogin(reason = 'signInLike') {
    // WhatsApp first when it is on: most shoppers have WhatsApp, fewer use Gmail.
    const sheet = openSheet(`<h2>${esc(t('signInTitle'))}</h2><p>${esc(t(reason))}</p>
      <div class="login-choices">
      ${state.waSignin ? `<button type="button" class="pill-btn wa-btn" data-wa-signin>${window.RCWhatsApp.icon} ${esc(t('waContinue'))}</button>` : ''}
      <button type="button" class="pill-btn ${state.waSignin ? '' : 'glow'}" data-google>${esc(t('google'))}</button>
      <button type="button" class="pill-btn ghost" data-close>${esc(t('cancel'))}</button></div>`);
    $('[data-google]', sheet).addEventListener('click', () => googleSignIn());
    $('[data-wa-signin]', sheet)?.addEventListener('click', () => { sheet.closeSheet(); whatsAppSignIn(); });
  }

  // ---------- auth ----------
  // Google, or a chooser with WhatsApp too once WhatsApp sign-in is configured.
  function signIn() {
    if (state.waSignin) askLogin('signInChoose');
    else googleSignIn();
  }
  async function whatsAppSignIn(phone = '') {
    if (!state.client || !window.RCWhatsApp) { toast(t('error'), true); return null; }
    const session = await window.RCWhatsApp.signIn(state.client, { phone });
    if (session) await applySession(session);
    return session;
  }
  const verifiedMobile = () => (window.RCWhatsApp ? window.RCWhatsApp.verifiedMobile(state.session) : '');
  // Razorpay checkout: the signed-in email and/or WhatsApp-verified mobile, so the payer types less.
  const payerPrefill = () => ({ ...(state.session?.user?.email ? { email: state.session.user.email } : {}),
    ...(verifiedMobile() ? { contact: `+91${verifiedMobile()}` } : {}) });
  // The signed-in person's WhatsApp-verified mobile. Signed out: sign in first (WhatsApp sign-in verifies it).
  // Signed in with Google and no verified number: verify it now. Resolves to '' if they stop.
  async function ensureMobile(reason = 'signInLike', phone = '') {
    if (!state.session) {
      if (!state.waSignin) { askLogin(reason); return ''; }
      await whatsAppSignIn(phone);
      if (!state.session) return '';
    }
    if (verifiedMobile()) return verifiedMobile();
    if (!state.waSignin || !window.RCWhatsApp) { toast(t('waNeedTitle'), true); return ''; }
    const session = await window.RCWhatsApp.verify(state.client, { title: t('waNeedTitle'), phone });
    if (!session) return '';
    const { data } = await state.client.auth.refreshSession();
    await applySession(data.session || session);
    if (verifiedMobile()) toast(t('waVerified'));
    return verifiedMobile();
  }
  async function googleSignIn() {
    if (!state.client) { toast(t('error'), true); return; }
    sessionStorage.setItem(RETURN_KEY, location.search);
    const { error } = await state.client.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: `${location.origin}${location.pathname}` } });
    if (error) toast(t('error'), true);
  }
  async function applySession(session) {
    const changed = (state.session?.user?.id || null) !== (session?.user?.id || null)
      || (window.RCWhatsApp && window.RCWhatsApp.verifiedMobile(state.session) !== window.RCWhatsApp.verifiedMobile(session));
    state.session = session;
    $('#login').hidden = !!session;
    $('#account-wrap').hidden = !session;
    renderAccount();
    if (!changed) return;
    state.myCards = null;
    state.redeemCodes = {};
    state.videoLikes = new Set();
    if (session) loadVideoLikes($$('[data-video-like]').map((button) => button.dataset.videoLike));
    else refreshVideoLikes();
    if (state.view === 'cards') renderMyCards();
    // Back from Google sign-in on the table QR's loyalty panel: show the card form now.
    if (state.view === 'qr' && $('.qr-choice[data-qr-go="loyalty"][aria-pressed="true"]')) showQrPanel('loyalty', false);
    state.votes = {};
    state.dashboard = null;
    if (session) { await loadVotes(state.offers.map((offer) => offer.id)); renderMemberBanner(); }
    refreshVoteButtons();
    if (state.view === 'business') renderBusiness();
    if (state.view === 'poster') prefillPosterShop();
  }
  // Heights of the sticky header and section tabs, so sticky bars below them line up (CSS --top-h, --switch-h).
  function measureStickyBars() {
    const root = document.documentElement.style;
    const top = $('.top');
    const tabs = $('.switcher');
    if (top) root.setProperty('--top-h', `${top.offsetHeight}px`);
    if (tabs && getComputedStyle(tabs).position === 'sticky') root.setProperty('--switch-h', `${tabs.offsetHeight}px`);
  }
  measureStickyBars();
  window.addEventListener('resize', measureStickyBars);
  if ('ResizeObserver' in window) new ResizeObserver(measureStickyBars).observe($('.top'));

  // ---------- chat assistant (POST /offers/bot: same answers as the WhatsApp bot) ----------
  function chatMessage(html, who = 'bot') {
    const log = $('#chat-log');
    log.insertAdjacentHTML('beforeend', `<div class="chat-msg ${who}">${html}</div>`);
    log.scrollTop = log.scrollHeight;
  }
  function chatReply(reply) {
    const offers = reply.offers.map((offer) => `<button type="button" class="chat-offer" data-chat-offer="${esc(offer.slug)}">
        <img src="${esc(safeUrl(offer.thumb_url))}" alt="" loading="lazy"><span><strong>${esc(offer.title)}</strong>
        <small>🏪 ${esc(offer.shop)} · 📍 ${esc(offer.area)}</small><small>${offer.deal ? `${esc(offer.deal)}${offer.deal_auto ? ` (${esc(t('dealAutoShort'))})` : ''} · ` : ''}⏳ ${esc(offer.ends)}</small></span></button>`).join('');
    const links = reply.links.map((link) => `<a href="${esc(safeUrl(link.url))}" target="_blank" rel="noopener">🏪 ${esc(link.title)}</a>`).join('');
    const buttons = reply.buttons.map((button) => `<button type="button" data-chat-say="${esc(button.id)}">${esc(button.title)}</button>`).join('');
    // The assistant lists offers as cards, so the numbered lines are left out of its text.
    const text = reply.offers.length ? reply.text.split('\n')[0] : reply.text;
    chatMessage(`${esc(text)}${offers ? `<div class="chat-offers">${offers}</div>` : ''}${links || buttons ? `<div class="chat-buttons">${links}${buttons}</div>` : ''}`);
  }
  async function chatSend(text, shown = text) {
    if (shown) chatMessage(esc(shown), 'me');
    const input = $('#chat-input');
    input.disabled = true;
    try {
      const pincode = place()?.pincode;
      const reply = await api('/offers/bot', { method: 'POST', body: { text, ...(/^[1-9]\d{5}$/.test(pincode || '') ? { pincode } : {}) } });
      chatReply(reply);
    } catch (problem) {
      chatMessage(esc(problem.status === 429 ? errorText(problem) : t('chatError')));
    }
    input.disabled = false;
    input.focus();
  }
  function toggleChat(open = $('#chat-panel').hidden) {
    $('#chat-panel').hidden = !open;
    $('#chat-open').setAttribute('aria-expanded', String(open));
    if (open && !$('#chat-log').children.length) chatSend('', '');
    if (open) $('#chat-input').focus();
  }
  $('#chat-open').addEventListener('click', () => toggleChat());
  $('#chat-close').addEventListener('click', () => toggleChat(false));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !$('#chat-panel').hidden && !$('.scrim, .viewer, .rcwa-scrim')) { toggleChat(false); $('#chat-open').focus(); }
  });
  $('#chat-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const input = $('#chat-input');
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    chatSend(text);
  });
  $('#chat-log').addEventListener('click', (event) => {
    const say = event.target.closest('[data-chat-say]');
    if (say) { chatSend(say.dataset.chatSay, say.textContent); return; }
    const offer = event.target.closest('[data-chat-offer]');
    if (offer) openOfferBySlug(offer.dataset.chatOffer);
  });

  // ---------- account button ----------
  function renderAccount() {
    closeAccountMenu();
    const user = state.session?.user;
    if (!user) return;
    const mobile = verifiedMobile();
    const viaWhatsApp = Boolean(window.RCAuth?.isOwn(state.session));
    const name = user.user_metadata?.full_name || user.user_metadata?.name || (user.email ? user.email.split('@')[0] : '') || t('accountUser');
    const sub = user.email || (mobile ? `+91 ${mobile.slice(0, 5)} ${mobile.slice(5)}` : '');
    const avatar = user.user_metadata?.avatar_url || user.user_metadata?.picture || '';
    $$('.account-av').forEach((slot) => {
      if (avatar && safeUrl(avatar)) slot.innerHTML = `<img src="${esc(safeUrl(avatar))}" alt="" referrerpolicy="no-referrer" style="width:100%;height:100%;object-fit:cover">`;
      else if (window.RCAvatar) slot.innerHTML = window.RCAvatar.svg({ name: viaWhatsApp && !user.user_metadata?.full_name ? (mobile || name) : name, seed: user.id, round: true });
      else slot.innerHTML = `<span class="fallback">${esc([...name][0] || '?').toUpperCase()}</span>`;
    });
    $('#account-name').textContent = name;
    $('#account-sub').textContent = sub;
    const via = $('#account-via');
    via.textContent = viaWhatsApp ? `💬 ${t('viaWhatsApp')}` : `G ${t('viaGoogle')}`;
    via.classList.toggle('wa', viaWhatsApp);
    $('#account-verify').hidden = !(state.waSignin && !mobile);
  }
  function closeAccountMenu() {
    const menu = $('#account-menu');
    if (!menu || menu.hidden) return;
    menu.hidden = true;
    $('#account').setAttribute('aria-expanded', 'false');
  }
  function toggleAccountMenu() {
    const menu = $('#account-menu');
    const open = menu.hidden;
    menu.hidden = !open;
    $('#account').setAttribute('aria-expanded', String(open));
    if (open) $('[role="menuitem"]:not([hidden])', menu)?.focus();
  }

  async function initAuth() {
    try {
      const config = await (await fetch(`${API}/auth/provider-config`, { cache: 'no-store' })).json();
      if (!config.supabase_url || !config.supabase_publishable_key || !window.supabase) throw new Error('no auth');
      state.waSignin = Boolean(config.whatsapp_signin && window.RCWhatsApp);
      state.client = window.supabase.createClient(config.supabase_url, config.supabase_publishable_key);
      const { data } = await state.client.auth.getSession();
      await applySession(data.session);
      state.client.auth.onAuthStateChange((_event, session) => { setTimeout(() => applySession(session), 0); });
    } catch (_) {
      state.client = null;
      $('#login').disabled = true;
    }
  }
  function renderMemberBanner() {
    const slot = $('#member-slot');
    if (!slot) return;
    slot.innerHTML = '';
    if (!state.session || localStorage.getItem(`${MEMBER_KEY}:${state.session.user.id}`)) return;
    slot.innerHTML = `<form class="member-banner"><span>${esc(t('memberAsk'))}</span>
      <input name="phone" type="tel" inputmode="numeric" maxlength="14" autocomplete="tel" placeholder="98xxxxxxxx" value="${esc(verifiedMobile())}">
      <button class="pill-btn small glow" type="submit">${esc(t('save'))}</button>
      <button class="pill-btn small ghost" type="button" data-later>${esc(t('later'))}</button></form>`;
    const form = $('form', slot);
    const done = () => { localStorage.setItem(`${MEMBER_KEY}:${state.session.user.id}`, '1'); slot.innerHTML = ''; };
    $('[data-later]', form).addEventListener('click', done);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      try {
        await api('/offers/member', { method: 'PUT', auth: true, body: { phone: form.phone.value || null, pincode: place()?.pincode || null } });
        toast(t('saved'));
        done();
      } catch (problem) { toast(errorText(problem), true); }
    });
  }

  // ---------- routing ----------
  function setUrl(params, replace = false) {
    const url = new URL(location.href);
    url.search = '';
    for (const [key, value] of Object.entries(params)) if (value) url.searchParams.set(key, value);
    if (url.href === location.href) return;
    history[replace ? 'replaceState' : 'pushState']({}, '', url);
  }
  function showView(view, { push = true, params = {} } = {}) {
    const changed = state.view !== view;
    state.view = view;
    ['offers', 'poster', 'videos', 'shops', 'shop', 'business', 'qr', 'about', 'contact', 'cards'].forEach((name) => { $(`#view-${name}`).hidden = name !== view; });
    // The table-QR page is for diners: no site menu, sign-in or RightConnect contact button.
    document.body.classList.toggle('qr-mode', view === 'qr');
    $$('.switcher [data-view]').forEach((button) => {
      const current = button.dataset.view === view || (view === 'shop' && button.dataset.view === 'shops');
      if (current) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
    });
    if (push) setUrl(view === 'offers' ? params : { view: view === 'shop' ? null : view, ...params });
    if (view === 'offers') { if (!state.offers.length) loadOffers(true); }
    else if (view === 'videos') { if (!state.videos.length) loadVideos(true); }
    else if (view === 'shops') { if (!state.shops.length) loadShops(true); }
    else if (view === 'business') renderBusiness();
    else if (view === 'poster') renderPosterTab();
    else if (view === 'about') renderAbout();
    else if (view === 'contact') renderContact();
    else if (view === 'cards') renderMyCards();
    if (changed) window.scrollTo(0, 0);
  }
  const PAGE_VIEWS = ['poster', 'videos', 'shops', 'business', 'about', 'contact', 'cards'];
  { const year = document.getElementById('foot-year'); if (year) year.textContent = String(new Date().getFullYear()); }
  // On the RightOffers domain the page lives at "/": keep its own links there too.
  if (location.pathname === '/') $$('a[href^="/pages/offers.html"]').forEach((link) => { link.setAttribute('href', link.getAttribute('href').replace('/pages/offers.html', '/')); });
  async function route() {
    const params = new URLSearchParams(location.search);
    closeViewer(false);
    if (params.get('qr')) { showView('qr', { push: false }); await openQrPage(params.get('qr')); return; }
    if (params.get('shop')) { showView('shop', { push: false }); await openShop(params.get('shop'), false); return; }
    const view = params.get('view');
    showView(PAGE_VIEWS.includes(view) ? view : 'offers', { push: false });
    if (location.hash && ['about', 'contact'].includes(view)) requestAnimationFrame(() => $(location.hash)?.scrollIntoView({ block: 'start' }));
    if (params.get('o')) openOfferBySlug(params.get('o'));
    if (/^[0-9a-f-]{36}$/i.test(params.get('video') || '')) {
      api(`/offers/videos/${params.get('video')}`).then(playVideo).catch((problem) => toast(errorText(problem), true));
    }
  }
  // ---------- feed ----------
  function renderFilters() {
    $('#tabs').innerHTML = TABS.map(([key, label]) => `<button type="button" data-tab="${key}" aria-pressed="${state.tab === key}">${esc(t(label))}</button>`).join('');
    const chips = (current) => [`<button type="button" data-cat="" aria-pressed="${!current}">🌟 ${esc(t('all'))}</button>`,
      ...CATEGORIES.map((key) => `<button type="button" data-cat="${key}" aria-pressed="${current === key}">${CATEGORY_ICONS[key]} ${esc(t(`cat_${key}`))}</button>`)].join('');
    $('#chips').innerHTML = chips(state.category);
    $('#shop-chips').innerHTML = `<button type="button" data-top-rated aria-pressed="${Boolean(state.shopTopRated)}">⭐ ${esc(t('topRated'))}</button>${chips(state.shopCategory)}`;
    renderProductChips();
    renderDealChips();
  }
  // Deal types and minimum discount, one row.
  function renderDealChips() {
    const row = $('#deal-chips');
    if (!row) return;
    row.innerHTML = [`<button type="button" data-deal="" aria-pressed="${!state.deal && !state.minDiscount}">🏷️ ${esc(t('allDeals'))}</button>`,
      ...Object.entries(DEAL_TYPES).map(([key, icon]) => `<button type="button" data-deal="${key}" aria-pressed="${state.deal === key}">${icon} ${esc(t(`deal_${key}`))}</button>`),
      ...DISCOUNT_FILTERS.map((pct) => `<button type="button" data-min-pct="${pct}" aria-pressed="${state.minDiscount === pct}">⬇️ ${esc(t('discountAtLeast', { p: pct }))}</button>`)].join('');
  }
  // A small deal label; detected ones are marked and explained (they can be wrong).
  function dealBadgeHtml(offer, long = false) {
    if (!offer.deal_type || !DEAL_TYPES[offer.deal_type]) return '';
    const pct = offer.discount_pct;
    const name = offer.deal_type === 'percent' && pct ? t('discountOff', { p: pct })
      : `${t(`deal_${offer.deal_type}`)}${pct && offer.deal_type === 'buy_get' ? ` · ${pct}%` : ''}`;
    const label = `${DEAL_TYPES[offer.deal_type]} ${name}`;
    const badge = `<span class="deal-badge${offer.deal_auto ? ' auto' : ''}"${offer.deal_auto ? ` title="${esc(t('dealAutoNote'))}"` : ''}>${esc(label)}${offer.deal_auto ? ` <small>${esc(t('dealAutoShort'))}</small>` : ''}</span>`;
    return long && offer.deal_auto ? `${badge}<p class="deal-note">ℹ️ ${esc(t('dealAutoNote'))}</p>` : badge;
  }
  // Second chip row: the chosen category's product types, plus a tag picked from an offer card if it is not listed.
  function renderProductChips() {
    const row = $('#product-chips');
    if (!row) return;
    const types = [...(PRODUCT_TYPES[state.category] || [])];
    if (state.product && !types.includes(state.product)) types.unshift(state.product);
    row.hidden = !types.length;
    row.innerHTML = types.length ? [`<button type="button" data-product="" aria-pressed="${!state.product}">${esc(t('allTypes'))}</button>`,
      ...types.map((key) => `<button type="button" data-product="${esc(key)}" aria-pressed="${state.product === key}">${esc(tagLabel(key))}</button>`)].join('') : '';
  }
  const plainFeed = () => !state.category && !state.product && !state.q && !state.deal && !state.minDiscount;
  function feedParams(extra = {}) {
    const params = new URLSearchParams({ tab: state.tab, page: String(state.page), page_size: String(PAGE_SIZE), ...extra });
    if (state.category) params.set('category', state.category);
    if (state.product) params.set('product', state.product);
    if (state.q) params.set('q', state.q);
    if (state.deal) params.set('deal', state.deal);
    if (state.minDiscount) params.set('min_discount', String(state.minDiscount));
    if (window.RCLocation) window.RCLocation.apply(params, null);
    return params;
  }
  async function loadOffers(reset = false) {
    if (state.loading) return;
    state.loading = true;
    if (reset) {
      state.page = 1; state.offers = [];
      $('#grid').innerHTML = Array.from({ length: 8 }, () => '<div class="skeleton" aria-hidden="true"></div>').join('');
    }
    try {
      const data = await api(`/offers?${feedParams()}`);
      state.total = data.total;
      const start = state.offers.length;
      state.offers.push(...data.results);
      if (reset) $('#grid').innerHTML = '';
      const videoCards = await appendCards(data.results, start);
      if (state.session) { await loadVotes(data.results.map((offer) => offer.id)); refreshVoteButtons(); }
      if (reset && state.tab === 'trending' && plainFeed()) { renderTicker(data.results); loadSpotlight(); renderHeroStats(data.total); }
      if (!state.offers.length && !videoCards) renderEmptyFeed();
      state.page += 1;
    } catch (problem) {
      if (reset) $('#grid').innerHTML = `<div class="oo-empty"><strong>${esc(t('error'))}</strong>${esc(errorText(problem))}</div>`;
    } finally {
      state.loading = false;
      $('#more').hidden = state.offers.length >= state.total;
    }
  }
  function renderEmptyFeed() {
    $('#grid').innerHTML = `<div class="oo-empty" style="grid-column:1/-1"><strong>${esc(t('noOffers'))}</strong>${esc(t('noOffersText'))}
      <div class="actions" style="justify-content:center"><button class="pill-btn glow" type="button" data-goto="business">${esc(t('ownShop'))}</button></div></div>`;
  }
  // Swipe images: one <img>, or a scroll-snap strip with dots when an offer has 2–3 images.
  // Cards list the small thumbnail (540px) and the full poster (1080px); the browser picks the sharp one for the screen.
  const CARD_SIZES = '(max-width:520px) 100vw, 300px';
  function imgHtml(image, key, alt) {
    const sharp = key === 'thumb_url' && image.url && image.thumb_url
      ? ` srcset="${esc(safeUrl(image.thumb_url))} 540w, ${esc(safeUrl(image.url))} 1080w" sizes="${CARD_SIZES}"` : '';
    return `<img src="${esc(safeUrl(image[key]))}"${sharp} alt="${esc(alt)}" loading="lazy" decoding="async">`;
  }
  function shotsHtml(offer, key, alt = '') {
    const images = offer.images?.length ? offer.images : [{ id: 'cover', url: offer.poster_url, thumb_url: offer.thumb_url }];
    if (images.length === 1) return imgHtml(images[0], key, alt);
    return `<div class="shots">${images.map((image, index) => imgHtml(image, key, index ? '' : alt)).join('')}</div>
      <span class="shot-dots">${images.map((_, index) => `<i data-shot="${index}" class="${index ? '' : 'on'}"></i>`).join('')}</span>`;
  }
  function wireShots(root) {
    $$('.shots', root).forEach((strip) => {
      if (strip.dataset.wired) return;
      strip.dataset.wired = '1';
      const dots = $$('.shot-dots i', strip.parentElement);
      strip.addEventListener('scroll', () => {
        const index = Math.round(strip.scrollLeft / Math.max(strip.clientWidth, 1));
        dots.forEach((dot, i) => dot.classList.toggle('on', i === index));
      }, { passive: true });
    });
  }
  function cardHtml(offer) {
    const shop = offer.shop;
    const flags = [offer.boosted ? `<span class="flag boost">${esc(t('boosted'))}</span>` : '',
      endsWithinDay(offer) ? `<span class="flag urgent">${esc(t('endsSoonFlag'))}</span>` : isFresh(offer) ? `<span class="flag new">${esc(t('fresh'))}</span>` : '',
      offer.video_url ? `<span class="flag video">▶ ${esc(t('video'))}</span>` : '',
      offer.redeem_limit && redeemLeft(offer) ? `<span class="flag redeem">${esc(t('redeemLeft', { n: redeemLeft(offer) }))}</span>` : '',
      offer.festival ? `<span class="flag">${esc(t(`fest_${offer.festival}`))}</span>` : ''].join('');
    const vote = state.votes[offer.id] || 0;
    return `<article class="card${CLOSED_STATES.includes(offer.live_state) ? ' dim' : ''}" data-id="${esc(offer.id)}">
      <div class="poster" role="button" tabindex="0" data-open="${esc(offer.id)}" aria-label="${esc(offer.title)}">
        ${shotsHtml(offer, 'thumb_url')}
        <span class="shine"></span>
        ${offer.discount_label ? `<span class="badge">${esc(offer.discount_label)}</span>` : ''}
        <span class="flags">${flags}</span>
      </div>
      <div class="info" data-open="${esc(offer.id)}">${stateHtml(offer)}${dealBadgeHtml(offer)}<h3>${esc(offer.title)}</h3><div class="ends">🕛 ${esc(hoursText(offer))} · ⏳ ${esc(endsText(offer.ends_at))}</div></div>
      <div class="meta">
        <button class="shop-link" type="button" data-shop="${esc(shop.slug)}"><i class="avatar">${initial(shop.name)}</i>
          <span><strong>${esc(shop.name)}</strong><small>${shop.rating ? `★ ${esc(Number(shop.rating).toFixed(1))} · ` : ''}📍 ${esc(shop.area || shop.district || shop.pincode)}</small></span></button>
        <button class="icon-btn${vote === 1 ? ' liked' : ''}" type="button" data-like="${esc(offer.id)}" aria-label="${esc(t('like'))}" aria-pressed="${vote === 1}">❤ <span>${offer.like_count || ''}</span></button>
        <button class="icon-btn" type="button" data-share="${esc(offer.id)}" aria-label="${esc(t('share'))}">↗</button>
      </div></article>`;
  }
  // A shop's video as a poster-style card (for shops that posted a video but no poster), with like and share.
  function videoCardHtml(video) {
    const shop = video.shop;
    const liked = state.videoLikes.has(video.id);
    return `<article class="card video-card" data-video-card="${esc(video.id)}">
      <div class="poster" role="button" tabindex="0" data-video="${esc(video.id)}" aria-label="${esc(t('videoWatch'))}: ${esc(video.title)}">
        <img src="${esc(safeUrl(video.cover_url))}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">
        <span class="play-badge" aria-hidden="true">▶</span>
        <span class="flags"><span class="flag video">${esc(t('videoCardFlag'))}</span></span>
      </div>
      <div class="info" data-video="${esc(video.id)}"><h3>${esc(video.title)}</h3><div class="ends">⏳ ${esc(endsText(video.ends_at))}</div></div>
      <div class="meta">
        <button class="shop-link" type="button" data-shop="${esc(shop.slug)}"><i class="avatar">${initial(shop.name)}</i>
          <span><strong>${esc(shop.name)}</strong><small>${shop.rating ? `★ ${esc(Number(shop.rating).toFixed(1))} · ` : ''}📍 ${esc(shop.area || shop.district || shop.pincode)}</small></span></button>
        <button class="icon-btn${liked ? ' liked' : ''}" type="button" data-video-like="${esc(video.id)}" aria-label="${esc(t('like'))}" aria-pressed="${liked}">❤ <span>${video.like_count || ''}</span></button>
        <button class="icon-btn" type="button" data-video-share="${esc(video.id)}" aria-label="${esc(t('share'))}">↗</button>
      </div></article>`;
  }
  async function loadVideoLikes(ids) {
    if (!state.session || !ids.length) return;
    try {
      const liked = await api(`/offers/video-likes?ids=${ids.slice(0, 30).join(',')}`, { auth: true });
      liked.forEach((id) => state.videoLikes.add(id));
      refreshVideoLikes();
    } catch (_) { /* Hearts just stay empty. */ }
  }
  function refreshVideoLikes() {
    $$('[data-video-like]').forEach((button) => {
      const video = findVideo(button.dataset.videoLike);
      const liked = state.videoLikes.has(button.dataset.videoLike);
      button.classList.toggle('liked', liked);
      button.setAttribute('aria-pressed', String(liked));
      if (video) $('span', button).textContent = video.like_count || '';
    });
  }
  async function likeVideo(id, button) {
    if (!state.session) { askLogin('signInLike'); return; }
    const video = findVideo(id);
    const liked = !state.videoLikes.has(id);
    button.disabled = true;
    try {
      const result = await api(`/offers/videos/${id}/like`, { method: 'PUT', auth: true, body: { liked } });
      if (liked) state.videoLikes.add(id); else state.videoLikes.delete(id);
      if (video) video.like_count = result.like_count;
      refreshVideoLikes();
      if (liked) { button.classList.remove('heart-pop'); void button.offsetWidth; button.classList.add('heart-pop'); }
    } catch (problem) { toast(errorText(problem), true); }
    button.disabled = false;
  }
  function shareVideo(video) {
    shareLink(`/v/${video.id}`, t('videoShareText', { t: video.title, s: video.shop.name }),
      () => fetch(`${API}/offers/videos/${encodeURIComponent(video.id)}/share`, { method: 'POST', keepalive: true }).catch(() => {}));
  }
  // Videos from shops that have no poster in the loaded feed show as cards, so a video-only shop is not invisible.
  const VIDEO_CARD_TABS = ['trending', 'new', 'live'];
  function videoOnlyCards(videos) {
    if (!VIDEO_CARD_TABS.includes(state.tab) || !plainFeed()) return [];
    if (state.offers.length < state.total) return [];
    const withPoster = new Set(state.offers.map((offer) => offer.shop.slug));
    return videos.filter((video) => !withPoster.has(video.shop.slug));
  }
  async function appendCards(offers, start) {
    const grid = $('#grid');
    const videos = state.view === 'offers' ? await stripVideos() : [];
    const html = [];
    offers.forEach((offer, index) => {
      html.push(cardHtml(offer));
      const position = start + index + 1;
      if (videos.length && position % VIDEO_EVERY === 0) html.push(videoStripHtml(videos, position / VIDEO_EVERY - 1));
    });
    const extra = videoOnlyCards(videos);
    html.push(...extra.map(videoCardHtml));
    if (start === 0 && offers.length && offers.length < VIDEO_EVERY && videos.length > extra.length) html.push(videoStripHtml(videos, 0));
    grid.insertAdjacentHTML('beforeend', html.join(''));
    $$('.card:not([data-ready])', grid).forEach(prepareCard);
    if (extra.length) loadVideoLikes(extra.map((video) => video.id));
    return extra.length;
  }

  // Cards fade in on scroll, tilt toward the pointer, and count a view once per browser session.
  const seen = new Set(JSON.parse(sessionStorage.getItem(SEEN_KEY) || '[]'));
  let pendingViews = new Set();
  const revealer = 'IntersectionObserver' in window ? new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('in');
      revealer.unobserve(entry.target);
      const id = entry.target.dataset.id;
      if (id && !seen.has(id)) { seen.add(id); pendingViews.add(id); }
    });
  }, { rootMargin: '0px 0px -8% 0px' }) : null;
  // Only the postal district (first 3 digits) is kept on the server, for the owner's "where your viewers are".
  const nearPin = () => { const p = place(); return p && /^[1-9]\d{5}$/.test(p.pincode || '') ? p.pincode : undefined; };
  setInterval(flushViews, 5000);
  window.addEventListener('pagehide', flushViews);
  function flushViews() {
    if (!pendingViews.size) return;
    const ids = Array.from(pendingViews).slice(0, 30);
    ids.forEach((id) => pendingViews.delete(id));
    sessionStorage.setItem(SEEN_KEY, JSON.stringify(Array.from(seen).slice(-400)));
    fetch(`${API}/offers/events`, { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind: 'view', offer_ids: ids, near: nearPin() }) }).catch(() => {});
  }
  const track = (kind, ids) => fetch(`${API}/offers/events`, { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind, offer_ids: ids, near: nearPin() }) }).catch(() => {});
  // The shop's WhatsApp, else its phone if that is a mobile (landlines cannot get WhatsApp orders).
  const orderNumber = (shop) => [shop.whatsapp, shop.phone].find((number) => /^[6-9]\d{9}$/.test(number || '')) || null;
  // Loyalty amounts: visits or rupees.
  const loyAmount = (mode, value) => (mode === 'visits' ? (value === 1 ? t('loyVisit1') : t('loyVisits', { n: value })) : `₹${Number(value || 0).toLocaleString('en-IN')}`);
  const tiersText = (loyalty) => (loyalty?.tiers || []).map((tier) => `${loyAmount(loyalty.mode, tier.need)} → ${tier.reward}`).join(' · ');
  const trackShop = (slug, kind) => fetch(`${API}/offers/shops/${encodeURIComponent(slug)}/events`, { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind, near: nearPin() }) }).catch(() => {});
  const fineHover = matchMedia('(hover:hover) and (pointer:fine)').matches && !matchMedia('(prefers-reduced-motion:reduce)').matches;
  function prepareCard(card) {
    card.dataset.ready = '1';
    wireShots(card);
    if (revealer) revealer.observe(card); else card.classList.add('in');
    if (!fineHover) return;
    card.addEventListener('pointermove', (event) => {
      const box = card.getBoundingClientRect();
      const x = (event.clientX - box.left) / box.width;
      const y = (event.clientY - box.top) / box.height;
      card.style.transform = `perspective(900px) rotateY(${(x - 0.5) * 10}deg) rotateX(${(0.5 - y) * 10}deg) translateZ(0)`;
      card.style.setProperty('--mx', `${x * 100}%`);
      card.style.setProperty('--my', `${y * 100}%`);
    });
    card.addEventListener('pointerleave', () => { card.style.transform = ''; });
  }

  // ---------- spotlight + ticker ----------
  function renderTicker(offers) {
    const ticker = $('#ticker');
    ticker.hidden = offers.length < 3;
    if (offers.length < 3) return;
    const items = offers.map((offer) => `<button type="button" data-open="${esc(offer.id)}">🔥 <b>${esc(offer.discount_label || offer.title)}</b> · ${esc(offer.shop.name)}</button>`).join('');
    $('#ticker-track').innerHTML = items + items;
  }
  // Big banner: paid PIN-code banners first, then the server's fair daily rotation of nearby offers.
  let spotlightRequest = 0;
  async function loadSpotlight() {
    const request = ++spotlightRequest;
    const params = new URLSearchParams();
    if (window.RCLocation) window.RCLocation.apply(params, null);
    let results = [];
    try { results = (await api(`/offers/spotlight?${params}`)).results; } catch (_) { results = []; }
    // Ignore late answers once the visitor has moved to another tab, filter or search.
    if (request !== spotlightRequest || state.tab !== 'trending' || !plainFeed()) return;
    state.spotlight = results;
    renderSpotlight(results);
  }
  function renderSpotlight(picks) {
    clearInterval(state.spotTimer);
    const spot = $('#spotlight');
    spot.hidden = picks.length === 0;
    if (!picks.length) return;
    spot.innerHTML = picks.map((offer, index) => `<div class="slide${index === 0 ? ' on' : ''}" aria-roledescription="slide" aria-label="${index + 1} / ${picks.length}">
        <div class="backdrop" style="background-image:url('${esc(safeUrl(offer.thumb_url))}')"></div>
        <div class="copy">
          ${offer.sponsored ? `<span class="sponsored">${esc(t('sponsored'))}</span>` : ''}
          ${offer.discount_label ? `<span class="disc">${esc(offer.discount_label)}</span>` : ''}
          <h2>${esc(offer.title)}</h2>
          <div class="shop-line">${stateHtml(offer)} 🏪 ${esc(offer.shop.name)} · 📍 ${esc(offer.shop.area || offer.shop.district || offer.shop.pincode)} · ⏳ ${esc(endsText(offer.ends_at))}</div>
          ${offer.details ? `<p>${esc(offer.details.slice(0, 140))}</p>` : ''}
          <div class="actions"><button class="pill-btn glow" type="button" data-open="${esc(offer.id)}">${esc(t('viewOffer'))}</button>
          <button class="pill-btn" type="button" data-share="${esc(offer.id)}">↗ ${esc(t('share'))}</button></div>
        </div>
        <div class="art"><img src="${esc(safeUrl(index === 0 ? offer.poster_url : offer.thumb_url))}" alt="" ${index ? 'loading="lazy"' : ''}></div>
      </div>`).join('')
      + (picks.length > 1 ? `<div class="spot-progress"></div><button class="spot-nav prev" type="button" data-spot="-1" aria-label="Previous">‹</button><button class="spot-nav next" type="button" data-spot="1" aria-label="Next">›</button>
        <div class="dots">${picks.map((_, index) => `<button type="button" data-dot="${index}" class="${index === 0 ? 'on' : ''}" aria-label="${index + 1}"></button>`).join('')}</div>` : '');
    let current = 0;
    const go = (index) => {
      const slides = $$('.slide', spot);
      current = (index + slides.length) % slides.length;
      slides.forEach((slide, i) => slide.classList.toggle('on', i === current));
      $$('.dots button', spot).forEach((dot, i) => dot.classList.toggle('on', i === current));
      const img = $('.art img', slides[current]);
      const offer = picks[current];
      if (img && offer && !img.dataset.full) { img.dataset.full = '1'; img.src = safeUrl(offer.poster_url); }
    };
    spot.onclick = (event) => {
      const step = event.target.closest('[data-spot]');
      const dot = event.target.closest('[data-dot]');
      if (step) { go(current + Number(step.dataset.spot)); restart(); }
      if (dot) { go(Number(dot.dataset.dot)); restart(); }
    };
    let touchX = null;
    spot.ontouchstart = (event) => { touchX = event.touches[0].clientX; };
    spot.ontouchend = (event) => {
      if (touchX === null) return;
      const moved = event.changedTouches[0].clientX - touchX;
      touchX = null;
      if (Math.abs(moved) > 40) { go(current + (moved < 0 ? 1 : -1)); restart(); }
    };
    const progress = () => {
      const bar = $('.spot-progress', spot);
      if (!bar) return;
      bar.classList.remove('run'); void bar.offsetWidth; bar.classList.add('run');
    };
    const restart = () => {
      clearInterval(state.spotTimer);
      if (picks.length < 2) return;
      progress();
      state.spotTimer = setInterval(() => { if (!document.hidden) { go(current + 1); progress(); } }, 6000);
    };
    restart();
  }

  // ---------- votes ----------
  async function loadVotes(ids) {
    if (!state.session || !ids.length) return;
    try { Object.assign(state.votes, await api(`/offers/votes?ids=${ids.slice(0, 30).join(',')}`, { auth: true })); } catch (_) { /* Votes are optional decoration. */ }
  }
  function refreshVoteButtons() {
    $$('[data-like]').forEach((button) => {
      const on = state.votes[button.dataset.like] === 1;
      button.classList.toggle('liked', on);
      button.setAttribute('aria-pressed', String(on));
    });
    $$('[data-dislike]').forEach((button) => {
      const on = state.votes[button.dataset.dislike] === -1;
      button.classList.toggle('disliked', on);
      button.setAttribute('aria-pressed', String(on));
    });
  }
  function findOffer(id) {
    return state.offers.find((offer) => offer.id === id) || (state.spotlight || []).find((offer) => offer.id === id)
      || state.shop?.offers?.find((offer) => offer.id === id)
      || (state.viewer && state.viewer.offer.id === id ? state.viewer.offer : null);
  }
  async function vote(id, value, button) {
    if (!state.session) { askLogin('signInLike'); return; }
    const current = state.votes[id] || 0;
    const next = current === value ? 0 : value;
    try {
      const result = await api(`/offers/${id}/vote`, { method: 'PUT', auth: true, body: { value: next } });
      state.votes[id] = next;
      const offer = findOffer(id);
      if (offer) offer.like_count = result.like_count;
      $$(`[data-like="${CSS.escape(id)}"] span`).forEach((span) => { span.textContent = result.like_count || ''; });
      refreshVoteButtons();
      if (button && next === 1) { button.classList.remove('heart-pop'); void button.offsetWidth; button.classList.add('heart-pop'); }
    } catch (problem) {
      if (problem.needsLogin) askLogin('signInLike'); else toast(errorText(problem), true);
    }
  }

  // ---------- share ----------
  async function shareLink(path, text, onShared) {
    const url = `${location.origin}${path}`;
    try { await navigator.clipboard.writeText(url); } catch (_) {
      const field = document.createElement('textarea');
      field.value = url; document.body.append(field); field.select();
      try { document.execCommand('copy'); } catch (__) { /* Copy is best-effort. */ }
      field.remove();
    }
    toast(t('linkCopied'));
    onShared?.();
    window.open(`https://wa.me/?text=${encodeURIComponent(`${text}\n${url}`)}`, '_blank', 'noopener');
  }
  function shareOffer(offer) {
    const headline = [offer.discount_label, offer.title].filter(Boolean).join(' · ');
    shareLink(`/o/${offer.slug}`, `🔥 ${headline} — ${offer.shop.name}`, () => track('share', [offer.id]));
  }
  // ---------- videos ----------
  function embedUrl(source) {
    const youtube = /youtube\.com\/shorts\/([A-Za-z0-9_-]{6,})/.exec(source || '');
    if (youtube) return `https://www.youtube-nocookie.com/embed/${youtube[1]}?autoplay=1&playsinline=1&rel=0`;
    const insta = /instagram\.com\/reel\/([A-Za-z0-9_-]+)/.exec(source || '');
    if (insta) return `https://www.instagram.com/reel/${insta[1]}/embed`;
    return '';
  }
  function videoParams(page, size, extra = {}) {
    const params = new URLSearchParams({ page: String(page), page_size: String(size), ...extra });
    if (window.RCLocation) window.RCLocation.apply(params, null);
    return params;
  }
  let stripCache = { key: null, videos: [] };
  async function stripVideos() {
    const key = place()?.pincode || '-';
    if (stripCache.key === key) return stripCache.videos;
    try {
      const data = await api(`/offers/videos?${videoParams(1, 24)}`);
      stripCache = { key, videos: data.results || [] };
    } catch (_) { stripCache = { key, videos: [] }; }
    return stripCache.videos;
  }
  const reelHtml = (video) => `<button class="reel" type="button" data-video="${esc(video.id)}">
      <div class="cover"><img src="${esc(safeUrl(video.cover_url))}" alt="" loading="lazy" referrerpolicy="no-referrer"></div>
      <strong>${esc(video.title)}</strong><small>🏪 ${esc(video.shop.name)} · 📍 ${esc(video.shop.area || video.shop.district || video.shop.pincode)}</small></button>`;
  function videoStripHtml(videos, round) {
    const size = 8;
    const offset = (round * size) % Math.max(videos.length, 1);
    const pick = videos.slice(offset, offset + size).concat(videos.slice(0, Math.max(0, size - (videos.length - offset)))).slice(0, Math.min(size, videos.length));
    return `<section class="video-strip" aria-label="${esc(t('videoStrip'))}"><header><h3>${esc(t('videoStrip'))}</h3>
      <button class="pill-btn small" type="button" data-goto="videos">${esc(t('seeAll'))}</button></header>
      <div class="reel-row">${pick.map(reelHtml).join('')}</div></section>`;
  }
  async function loadVideos(reset = false) {
    if (reset) { state.videoPage = 1; state.videos = []; $('#video-grid').innerHTML = Array.from({ length: 6 }, () => '<div class="skeleton" aria-hidden="true"></div>').join(''); }
    try {
      const data = await api(`/offers/videos?${videoParams(state.videoPage, 24)}`);
      if (reset) $('#video-grid').innerHTML = '';
      state.videoTotal = data.total;
      state.videos.push(...data.results);
      $('#video-grid').insertAdjacentHTML('beforeend', data.results.map(reelHtml).join(''));
      if (!state.videos.length) $('#video-grid').innerHTML = `<div class="oo-empty" style="grid-column:1/-1"><strong>${esc(t('noVideos'))}</strong></div>`;
      state.videoPage += 1;
    } catch (problem) {
      if (reset) $('#video-grid').innerHTML = `<div class="oo-empty" style="grid-column:1/-1">${esc(errorText(problem))}</div>`;
    }
    $('#more-videos').hidden = state.videos.length >= state.videoTotal;
  }
  function findVideo(id) {
    return state.videos.find((video) => video.id === id) || stripCache.videos.find((video) => video.id === id)
      || (state.shop?.videos || []).find((video) => video.id === id);
  }
  function playVideo(video) {
    const src = embedUrl(video.source_url);
    if (!findVideo(video.id)) state.videos.push(video);
    loadVideoLikes([video.id]);
    fetch(`${API}/offers/videos/${encodeURIComponent(video.id)}/play`, { method: 'POST', keepalive: true }).catch(() => {});
    const sheet = openSheet(`<h2>${esc(video.title)}</h2><p>🏪 ${esc(video.shop.name)} · ⏳ ${esc(endsText(video.ends_at))}</p>
      ${src ? `<div class="video-frame"><iframe src="${esc(src)}" title="${esc(video.title)}" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>` : ''}
      ${video.description ? `<p style="margin-top:12px">${esc(video.description)}</p>` : ''}
      <div class="actions"><a class="pill-btn" href="${esc(safeUrl(video.source_url))}" target="_blank" rel="noopener">↗ ${video.platform === 'instagram' ? 'Instagram' : 'YouTube'}</a>
      <button class="icon-btn${state.videoLikes.has(video.id) ? ' liked' : ''}" type="button" data-video-like="${esc(video.id)}" aria-label="${esc(t('like'))}" aria-pressed="${state.videoLikes.has(video.id)}">❤ <span>${video.like_count || ''}</span></button>
      <button class="pill-btn" type="button" data-video-share="${esc(video.id)}">↗ ${esc(t('share'))}</button>
      <button class="pill-btn" type="button" data-shop="${esc(video.shop.slug)}">${esc(t('viewShopBtn'))}</button>
      <button class="pill-btn glow" type="button" data-close>${esc(t('close'))}</button></div>`);
    return sheet;
  }

  // ---------- offer viewer ----------
  async function openOfferBySlug(slug) {
    try {
      const offer = await api(`/offers/o/${encodeURIComponent(slug)}`);
      openViewer(offer, [offer], false);
    } catch (_) {
      toast(t('notFound'), true);
      setUrl({}, true);
    }
  }
  function openViewer(offer, list, push = true) {
    state.viewer = { offer, list: list && list.length ? list : [offer] };
    if (push) setUrl({ o: offer.slug, view: state.view === 'offers' ? null : state.view === 'shop' ? null : state.view, shop: state.view === 'shop' ? state.shop?.slug : null });
    track('click', [offer.id]);
    renderViewer();
    if (state.session) loadVotes([offer.id]).then(refreshVoteButtons);
  }
  function renderViewer() {
    const { offer, list } = state.viewer;
    const index = list.findIndex((item) => item.id === offer.id);
    const shop = offer.shop;
    const vote = state.votes[offer.id] || 0;
    const video = offer.video_url ? embedUrl(offer.video_url) : '';
    let node = $('.viewer');
    if (!node) {
      node = document.createElement('div');
      node.className = 'viewer';
      node.setAttribute('role', 'dialog');
      node.setAttribute('aria-modal', 'true');
      document.body.append(node);
      document.addEventListener('keydown', viewerKeys);
    }
    document.body.classList.add('locked');
    node.setAttribute('aria-label', offer.title);
    node.innerHTML = `<div class="stage"><div class="backdrop" style="background-image:url('${esc(safeUrl(offer.thumb_url))}')"></div>
        <button class="close" type="button" data-viewer-close aria-label="${esc(t('close'))}">✕</button>
        ${list.length > 1 ? `<button class="nav prev" type="button" data-step="-1" aria-label="Previous">‹</button><button class="nav next" type="button" data-step="1" aria-label="Next">›</button>` : ''}
        ${shotsHtml(offer, 'url', offer.title)}${(offer.images || []).length > 1 ? `<span class="swipe-hint">${esc(t('swipePhotos'))}</span>` : list.length > 1 ? `<span class="swipe-hint">${esc(t('swipe'))}</span>` : ''}</div>
      <aside>
        ${offer.discount_label ? `<span class="disc">${esc(offer.discount_label)}</span>` : ''}
        ${offer.festival ? ` <span class="flag" style="display:inline-block;vertical-align:middle">🎉 ${esc(t(`fest_${offer.festival}`))}</span>` : ''}
        ${dealBadgeHtml(offer, true)}
        <h2>${esc(offer.title)}</h2>
        ${offer.details ? `<div class="details">${esc(offer.details)}</div>` : ''}
        ${offer.tags?.length ? `<div class="tag-row">${offer.tags.map((tag) => `<button type="button" class="tag-chip" data-product="${esc(tag)}" data-product-cat="${esc(offer.shop?.category || '')}">#${esc(tagLabel(tag))}</button>`).join('')}</div>` : ''}
        ${redeemBoxHtml(offer)}
        <div class="viewer-state">${stateHtml(offer)}<span class="when">🕛 ${esc(hoursText(offer))}</span></div>
        <div class="when">⏳ ${esc(endsText(offer.ends_at))} · ${esc(fmtDate(offer.ends_at))}</div>
        ${endsWithinDay(offer) ? `<div class="countdown" role="timer">⏱ ${esc(t('endsIn'))} <span data-countdown="${esc(offer.ends_at)}">${esc(countdownText(offer.ends_at))}</span></div>` : ''}
        ${offer.coupon_code ? `<button class="coupon" type="button" data-coupon="${esc(offer.coupon_code)}"><span><small>${esc(t('coupon'))}</small><strong>${esc(offer.coupon_code)}</strong></span><span>📋</span></button>` : ''}
        <div class="actions">
          ${safeUrl(offer.order_url) ? `<a class="pill-btn glow" href="${esc(safeUrl(offer.order_url))}" target="_blank" rel="noopener nofollow" data-order>🛒 ${esc(t('orderOnline'))}</a>` : ''}
        </div>
        <div class="vote-row">
          <button class="icon-btn${vote === 1 ? ' liked' : ''}" type="button" data-like="${esc(offer.id)}" aria-pressed="${vote === 1}">❤ ${esc(t('like'))} <span>${offer.like_count || ''}</span></button>
          <button class="icon-btn${vote === -1 ? ' disliked' : ''}" type="button" data-dislike="${esc(offer.id)}" aria-pressed="${vote === -1}">👎 ${esc(t('dislike'))}</button>
          <button class="icon-btn" type="button" data-share="${esc(offer.id)}">↗ ${esc(t('share'))}</button>
        </div>
        ${video ? `<div class="video-frame"><iframe src="${esc(video.replace('autoplay=1', 'autoplay=0'))}" title="${esc(offer.title)}" loading="lazy" allow="encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>` : ''}
        <div class="shop-box">
          <button class="shop-link" type="button" data-shop="${esc(shop.slug)}"><i class="avatar">${initial(shop.name)}</i>
            <span><strong>${esc(shop.name)}${verifiedBadge(shop)}${ratingHtml(shop)}</strong><small>${esc(t(`cat_${shop.category}`))} · 📍 ${esc([shop.area, shop.district, shop.pincode].filter(Boolean).join(', '))}</small></span></button>
          <div class="actions"><button class="pill-btn small" type="button" data-shop="${esc(shop.slug)}">🏪 ${esc(t('viewShop'))}</button></div>
        </div>
        <button class="report-link" type="button" data-report="${esc(offer.id)}">⚑ ${esc(t('report'))}</button>
        ${index >= 0 && list.length > 1 ? `<p class="when">${index + 1} / ${list.length}</p>` : ''}
      </aside>`;
    $('[data-order]', node)?.addEventListener('click', () => track('click', [offer.id]));
    $('[data-viewer-close]', node).focus();
    const stage = $('.stage', node);
    let startX = null;
    stage.addEventListener('touchstart', (event) => { startX = event.touches[0].clientX; }, { passive: true });
    stage.addEventListener('touchend', (event) => {
      if (startX === null) return;
      const moved = event.changedTouches[0].clientX - startX;
      startX = null;
      // With several photos the swipe scrolls the photos; arrows/keys still move between offers.
      if (Math.abs(moved) > 50 && (offer.images || []).length < 2) stepViewer(moved < 0 ? 1 : -1);
    });
    wireShots(node);
  }
  function viewerKeys(event) {
    if ($('.scrim, .rcwa-scrim')) return;
    if (event.key === 'Escape') closeViewer();
    if (event.key === 'ArrowRight') stepViewer(1);
    if (event.key === 'ArrowLeft') stepViewer(-1);
  }
  function stepViewer(step) {
    if (!state.viewer || state.viewer.list.length < 2) return;
    const { list, offer } = state.viewer;
    const index = list.findIndex((item) => item.id === offer.id);
    state.viewer.offer = list[(index + step + list.length) % list.length];
    setUrl({ o: state.viewer.offer.slug, view: PAGE_VIEWS.includes(state.view) ? state.view : null, shop: state.view === 'shop' ? state.shop?.slug : null }, true);
    track('click', [state.viewer.offer.id]);
    renderViewer();
  }
  function closeViewer(updateUrl = true) {
    const node = $('.viewer');
    if (!node) return;
    node.remove();
    document.removeEventListener('keydown', viewerKeys);
    document.body.classList.remove('locked');
    state.viewer = null;
    if (updateUrl) setUrl(state.view === 'shop' && state.shop ? { shop: state.shop.slug } : { view: state.view === 'offers' ? null : state.view }, true);
  }
  function openReport(id) {
    if (!state.session) { askLogin('signInLike'); return; }
    const reasons = [['adult', 'rAdult'], ['abusive', 'rAbusive'], ['fake', 'rFake'], ['wrong_info', 'rWrong'], ['other', 'rOther']];
    const sheet = openSheet(`<form><h2>${esc(t('reportTitle'))}</h2>
      ${reasons.map(([value, label], i) => `<label class="field" style="grid-template-columns:auto 1fr;align-items:center"><input type="radio" name="reason" value="${value}" ${i === 0 ? 'checked' : ''} style="min-height:auto;width:auto"><span>${esc(t(label))}</span></label>`).join('')}
      <div class="field"><label for="report-note">${esc(t('reportNote'))}</label><textarea id="report-note" name="note" maxlength="300"></textarea></div>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('send'))}</button></div></form>`);
    const form = $('form', sheet);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      try {
        await api(`/offers/${id}/report`, { method: 'POST', auth: true, body: { reason: form.reason.value, note: form.note.value.trim() } });
        sheet.closeSheet();
        toast(t('reported'));
      } catch (problem) {
        const box = $('.error', form); box.textContent = errorText(problem); box.hidden = false;
      }
    });
  }
  // ---------- shops ----------
  function shopParams() {
    const params = new URLSearchParams({ page: String(state.shopPage), page_size: '18' });
    if (state.shopCategory) params.set('category', state.shopCategory);
    if (state.shopQ) params.set('q', state.shopQ);
    if (state.shopTopRated) params.set('min_rating', '4');
    if (window.RCLocation) window.RCLocation.apply(params, null);
    return params;
  }
  const shopCardHtml = (shop) => `<button class="shop-card" type="button" data-shop="${esc(shop.slug)}">
      <span class="thumb">${shop.cover_url ? `<img src="${esc(safeUrl(shop.cover_url))}" alt="" loading="lazy">` : initial(shop.name)}</span>
      <span><h3>${esc(shop.name)}${verifiedBadge(shop)}${ratingHtml(shop)}</h3><p>${esc(t(`cat_${shop.category}`))}</p><p>📍 ${esc([shop.area, shop.district].filter(Boolean).join(', ') || shop.pincode)}</p>
      <span class="count${shop.offer_count ? '' : ' none'}">${esc(shop.offer_count ? t('liveOffers', { n: shop.offer_count }) : t('noLive'))}</span></span></button>`;
  async function loadShops(reset = false) {
    if (reset) { state.shopPage = 1; state.shops = []; $('#shop-grid').innerHTML = Array.from({ length: 6 }, () => '<div class="skeleton" style="aspect-ratio:3/1" aria-hidden="true"></div>').join(''); }
    try {
      const data = await api(`/offers/shops?${shopParams()}`);
      if (reset) $('#shop-grid').innerHTML = '';
      state.shopTotal = data.total;
      state.shops.push(...data.results);
      $('#shop-grid').insertAdjacentHTML('beforeend', data.results.map(shopCardHtml).join(''));
      if (!state.shops.length) $('#shop-grid').innerHTML = `<div class="oo-empty" style="grid-column:1/-1"><strong>${esc(t('noShops'))}</strong>
        <div class="actions" style="justify-content:center"><button class="pill-btn glow" type="button" data-goto="business">${esc(t('ownShop'))}</button></div></div>`;
      state.shopPage += 1;
    } catch (problem) {
      if (reset) $('#shop-grid').innerHTML = `<div class="oo-empty" style="grid-column:1/-1">${esc(errorText(problem))}</div>`;
    }
    $('#more-shops').hidden = state.shops.length >= state.shopTotal;
  }
  async function openShop(slug, push = true) {
    closeViewer(false);
    if (state.view !== 'shop') showView('shop', { push: false });
    if (push) setUrl({ shop: slug });
    const root = $('#view-shop');
    root.innerHTML = `<div class="skeleton" style="aspect-ratio:3/1;margin-top:18px" aria-hidden="true"></div>`;
    try {
      state.shop = await api(`/offers/shops/${encodeURIComponent(slug)}`);
      renderShop('offers');
      trackShop(slug, 'view');
      if (state.session) loadVotes(state.shop.offers.map((offer) => offer.id)).then(refreshVoteButtons);
    } catch (problem) {
      root.innerHTML = `<div class="oo-empty"><strong>${esc(t('noShops'))}</strong>${esc(errorText(problem))}
        <div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-goto="offers">${esc(t('back'))}</button></div></div>`;
    }
  }
  function renderShop(section) {
    const shop = state.shop;
    const root = $('#view-shop');
    const wa = shop.whatsapp || shop.phone;
    const waText = encodeURIComponent(`Hi ${shop.name}, I saw your offer on RightOffers.`);
    root.innerHTML = `<button class="pill-btn small ghost" type="button" data-goto="${history.length > 1 ? 'back' : 'shops'}" style="margin-top:14px">${esc(t('back'))}</button>
      <div class="shop-hero"><div class="backdrop${shop.cover_url ? '' : ' plain'}" ${shop.cover_url ? `style="background-image:url('${esc(safeUrl(shop.cover_url))}')"` : ''}></div>
        <span class="flag" style="display:inline-block">${esc(t(`cat_${shop.category}`))}</span>
        <h1>${esc(shop.name)}${verifiedBadge(shop)}</h1>${shop.rating ? `<div class="shop-rating">${ratingHtml(shop)}</div>` : ''}
        <div class="sub">📍 ${esc([shop.address, shop.area, shop.district, shop.pincode].filter(Boolean).join(', '))}</div>
        ${shop.about ? `<p class="about">${esc(shop.about)}</p>` : ''}
        <div class="actions">
          ${shop.takes_orders && orderNumber(shop) ? `<button class="pill-btn glow" type="button" data-order-open>🛍️ ${esc(t('orderBtn'))}</button>` : ''}
          <a class="pill-btn ${shop.takes_orders && orderNumber(shop) ? '' : 'glow'}" href="tel:+91${esc(shop.phone)}" data-track="call">📞 ${esc(t('call'))}</a>
          <a class="pill-btn" href="https://wa.me/91${esc(wa)}?text=${waText}" target="_blank" rel="noopener" data-track="whatsapp">💬 ${esc(t('whatsapp'))}</a>
          ${safeUrl(shop.maps_url) ? `<a class="pill-btn" href="${esc(safeUrl(shop.maps_url))}" target="_blank" rel="noopener" data-track="maps">🧭 ${esc(t('maps'))}</a>` : ''}
          ${safeUrl(shop.order_url) ? `<a class="pill-btn" href="${esc(safeUrl(shop.order_url))}" target="_blank" rel="noopener nofollow">🛒 ${esc(t('orderOnline'))}</a>` : ''}
          ${shop.loyalty ? `<button class="pill-btn loy-btn" type="button" data-loyalty-shop>${esc(t('loyCardBtn'))}</button>` : ''}
          <button class="pill-btn" type="button" data-share-shop>↗ ${esc(t('share'))}</button>
        </div></div>
      <div class="subtabs" role="tablist">
        <button type="button" data-section="offers" aria-pressed="${section === 'offers'}">🔥 ${esc(t('offers'))} (${shop.offers.length})</button>
        <button type="button" data-section="menu" aria-pressed="${section === 'menu'}">📋 ${esc(t('menu'))}${shop.menu.length ? ` (${shop.menu.filter((page) => page.kind === 'image').length || 'PDF'})` : ''}</button>
        <button type="button" data-section="videos" id="shop-videos-tab" aria-pressed="${section === 'videos'}" ${shop.videos.length ? '' : 'hidden'}>▶ ${esc(t('videos'))}</button>
      </div>
      <div id="shop-section"></div>`;
    const target = $('#shop-section');
    if (section === 'offers') {
      target.className = 'grid';
      target.innerHTML = shop.offers.length ? shop.offers.map(cardHtml).join('') : `<div class="oo-empty" style="grid-column:1/-1">${esc(t('noLive'))}</div>`;
      $$('.card', target).forEach(prepareCard);
    } else if (section === 'menu') {
      target.className = 'menu-grid';
      target.innerHTML = shop.menu.length ? shop.menu.map((page, i) => page.kind === 'pdf'
        ? `<a href="${esc(safeUrl(page.url))}" target="_blank" rel="noopener">${menuCoverHtml(shop, page)}<span>${esc(t('menuPdfOpen'))}</span></a>`
        : `<a href="${esc(safeUrl(page.url))}" target="_blank" rel="noopener"><img src="${esc(safeUrl(page.url))}" alt="${esc(t('menu'))} ${i + 1}" loading="lazy"><span>${esc(t('menu'))} ${i + 1}</span></a>`).join('')
        : `<div class="oo-empty" style="grid-column:1/-1">${esc(t('noMenu'))}</div>`;
    } else {
      target.className = 'video-grid';
      target.innerHTML = shop.videos.map(reelHtml).join('');
    }
    $$('[data-track]', root).forEach((link) => link.addEventListener('click', () => trackShop(shop.slug, link.dataset.track)));
    $('[data-order-open]', root)?.addEventListener('click', () => orderSheet(shop));
    $('[data-loyalty-shop]', root)?.addEventListener('click', () => {
      const sheet = openSheet('<div class="loy-host"></div>');
      loyaltyPanel($('.loy-host', sheet), shop);
    });
    $('[data-share-shop]', root).addEventListener('click', () => shareLink(`/s/${shop.slug}`, `🏪 ${shop.name} — ${t('offers')} & ${t('menu')}`, () => trackShop(shop.slug, 'share')));
    $$('[data-section]', root).forEach((button) => button.addEventListener('click', () => renderShop(button.dataset.section)));
  }
  // ---------- WhatsApp order (nothing is stored: the message opens in WhatsApp, only a counter goes up) ----------
  const ORDER_NAME_KEY = 'oor-order-name';
  const ORDER_ADDRESS_KEY = 'oor-order-address';
  const remembered = (key) => { try { return localStorage.getItem(key) || ''; } catch (_) { return ''; } };
  const remember = (key, value) => { try { if (value) localStorage.setItem(key, value); } catch (_) { /* Not remembered. */ } };
  function orderSheet(shop) {
    const number = orderNumber(shop);
    if (!number) return;
    const types = [['pickup', t('orderPickup')], ...(shop.home_delivery ? [['delivery', t('orderDelivery')]] : []),
      ...(shop.table_booking ? [['table', t('orderTable')]] : [])];
    const today = new Date().toLocaleDateString('en-CA');
    const sheet = openSheet(`<form class="order-form" novalidate><h2>🛍️ ${esc(t('orderTitle', { s: shop.name }))}</h2>
      <p class="nums">${esc(t('orderHelp'))}</p>
      ${shop.order_note ? `<p class="order-note">ℹ️ ${esc(shop.order_note)}</p>` : ''}
      ${types.length > 1 ? `<div class="field"><span>${esc(t('orderType'))}</span><div class="chip-row" role="radiogroup">${types.map(([key, label], i) => `<button type="button" role="radio" data-order-type="${key}" aria-pressed="${i === 0}">${esc(label)}</button>`).join('')}</div></div>` : ''}
      <div class="field" data-for="pickup delivery"><label for="order-items">${esc(t('orderWhat'))}</label><textarea id="order-items" name="items" rows="4" maxlength="800" placeholder="${esc(t('orderWhatPh'))}"></textarea>
        ${shop.menu?.length ? `<button type="button" class="pill-btn small ghost" data-order-menu style="margin-top:6px">${esc(t('orderSeeMenu'))}</button>` : ''}</div>
      <div class="row2" data-for="table" hidden><div class="field"><label for="order-date">${esc(t('orderDate'))}</label><input id="order-date" name="date" type="date" min="${today}" value="${today}"></div>
        <div class="field"><label for="order-people">${esc(t('orderPeople'))}</label><input id="order-people" name="people" type="number" min="1" max="50" value="2" inputmode="numeric"></div></div>
      <div class="field"><label for="order-time" data-time-label>${esc(t('orderWhen'))}</label><input id="order-time" name="time" type="time"></div>
      <div class="field" data-for="table" hidden><label for="order-note">${esc(t('orderTableNote'))}</label><textarea id="order-note" name="note" rows="2" maxlength="300"></textarea></div>
      <div class="field"><label for="order-name">${esc(t('orderName'))}</label><input id="order-name" name="customer" maxlength="40" autocomplete="name" value="${esc(remembered(ORDER_NAME_KEY))}"></div>
      <div class="field" data-for="delivery" hidden><label for="order-address">${esc(t('orderAddress'))}</label><textarea id="order-address" name="address" rows="2" maxlength="300" autocomplete="street-address" placeholder="${esc(t('orderAddressPh'))}">${esc(remembered(ORDER_ADDRESS_KEY))}</textarea></div>
      <p class="nums">${esc(t('orderPrivacy'))}</p>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow wa" type="submit">💬 ${esc(t('orderSend'))}</button></div></form>`);
    const form = $('form', sheet);
    const errorBox = $('.error', form);
    let type = types[0][0];
    const show = () => {
      $$('[data-for]', form).forEach((node) => { node.hidden = !node.dataset.for.split(' ').includes(type); });
      $('[data-time-label]', form).textContent = type === 'table' ? t('orderTime') : t('orderWhen');
      $$('[data-order-type]', form).forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.orderType === type)));
    };
    show();
    form.addEventListener('click', (event) => {
      const choice = event.target.closest('[data-order-type]');
      if (choice) { type = choice.dataset.orderType; errorBox.hidden = true; show(); }
      if (event.target.closest('[data-order-menu]')) { sheet.closeSheet(); renderShop('menu'); }
    });
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const items = form.items.value.trim();
      const name = form.customer.value.trim();
      const address = form.address.value.trim();
      const time = form.time.value ? fmtTime(form.time.value) : '';
      const fail = (key) => { errorBox.textContent = t(key); errorBox.hidden = false; };
      if (type !== 'table' && !items) return fail('orderNeedItems');
      if (type === 'delivery' && !address) return fail('orderNeedAddress');
      if (type === 'table' && (!form.date.value || !form.time.value)) return fail('orderNeedTime');
      const line = (label, value) => (value ? `${t(label)}: ${value}` : '');
      const lines = type === 'table'
        ? [t('orderMsgTable'), line('orderMsgDate', new Date(`${form.date.value}T00:00`).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })),
          line('orderMsgWhen', time), line('orderMsgPeople', String(Math.min(Math.max(Number(form.people.value) || 2, 1), 50))),
          line('orderMsgName', name), line('orderMsgNote', form.note.value.trim())]
        : [t('orderMsgOrder'), type === 'delivery' ? t('orderDelivery') : t('orderPickup'), '', line('orderMsgItems', `\n${items}`), '',
          line('orderMsgWhen', time || t('orderAsap')), line('orderMsgName', name), type === 'delivery' ? line('orderMsgAddress', address) : ''];
      const text = type === 'table' ? lines.filter(Boolean).join('\n')
        : lines.filter((value, i, all) => value || (all[i - 1] && all[i + 1])).join('\n').replace(/\n{3,}/g, '\n\n');
      remember(ORDER_NAME_KEY, name);
      if (type === 'delivery') remember(ORDER_ADDRESS_KEY, address);
      // Opened straight from the tap so browsers do not block it; the Android app hands wa.me to WhatsApp.
      window.open(`https://wa.me/91${number}?text=${encodeURIComponent(text)}`, '_blank', 'noopener');
      trackShop(shop.slug, 'order');
      sheet.closeSheet();
    });
  }
  // ---------- business dashboard ----------
  async function loadConfig() {
    if (!state.config) state.config = await api('/offers/config');
    return state.config;
  }
  function pitchHtml(config) {
    return `<div class="biz-hero"><div><h2>${esc(t('bizTitle'))}</h2><p style="color:#e4e0fa">${esc(t('bizText'))}</p>
        <ul class="perks"><li>${esc(t('perkFree', { n: config.free_publishes }))}</li><li>${esc(t('perk1', { n: config.pack_posters }))}</li><li>${esc(t('perk2', { d: config.pack_days, x: config.default_days, m: config.max_days }))}</li>
        <li>${esc(t('perk3'))}</li><li>${esc(t('perk4'))}</li><li>${esc(t('perk5', { b: rupees(config.boost_amount_paise), bd: config.boost_days }))}</li></ul>
        <ol class="how-steps" aria-label="${esc(t('howTitle'))}"><li>${esc(t('how1'))}</li><li>${esc(t('how2'))}</li><li>${esc(t('how3', { n: config.free_publishes, p: rupees(config.pack_amount_paise) }))}</li></ol></div>
      <div class="price-tag"><strong>₹${rupees(config.pack_amount_paise)}</strong><span>${esc(t('perPack', { n: config.pack_posters, d: config.pack_days }))}</span>
        ${config.free_publishes ? `<em class="free-tag">🎁 ${esc(t('firstFree', { n: config.free_publishes }))}</em>` : ''}</div></div>`;
  }
  async function renderBusiness() {
    const root = $('#view-business');
    let config;
    try { config = await loadConfig(); } catch (problem) { root.innerHTML = `<div class="oo-empty">${esc(errorText(problem))}</div>`; return; }
    if (!state.session) {
      root.innerHTML = `<div class="biz">${pitchHtml(config)}<div class="panel"><h2>${esc(t('signInTitle'))}</h2><p>${esc(t('signInOwner'))}</p>
        <button class="pill-btn glow" type="button" data-google>${esc(t('google'))}</button></div></div>`;
      $('[data-google]', root).addEventListener('click', () => signIn());
      return;
    }
    if (!state.dashboard) {
      root.innerHTML = `<div class="skeleton" style="aspect-ratio:3/1;margin-top:18px" aria-hidden="true"></div>`;
      try {
        state.dashboard = await api(`/offers/owner${state.adminQuery ? `?q=${encodeURIComponent(state.adminQuery)}` : ''}`, { auth: true });
      } catch (problem) {
        root.innerHTML = `<div class="oo-empty">${esc(errorText(problem))}</div>`; return;
      }
      if (state.dashboard.claimed) toast(t('claimedToast', { n: state.dashboard.claimed }));
    }
    const { shops, is_admin: isAdmin } = state.dashboard;
    root.innerHTML = `<div class="biz">${isAdmin ? `<section class="panel admin-panel"><h2>${esc(t('adminTitle'))}</h2><p>${esc(t('adminHelp'))}</p>
        <form class="search" data-admin-search><input name="q" type="search" maxlength="80" value="${esc(state.adminQuery || '')}" placeholder="${esc(t('adminSearch'))}">
        <button class="pill-btn" type="submit">🔍</button><button class="pill-btn glow" type="button" data-new-shop>${esc(t('adminAdd'))}</button></form></section>`
        // Owners who already have a shop see it first; the pitch folds away (new owners still get it in full).
        : shops.length ? `<details class="panel pitch-fold"><summary>${esc(t('pitchFold'))}</summary>${pitchHtml(config)}</details>` : pitchHtml(config)}
      ${shops.map(shopPanelHtml).join('')}
      <div class="panel" style="text-align:center"><button class="pill-btn glow" type="button" data-new-shop>${esc(shops.length ? t('addShop') : t('createShop'))}</button>
      <p style="margin:10px 0 0;font-size:13px">${esc(state.session.user.email || (verifiedMobile() ? `+91 ${verifiedMobile()}` : ''))}</p></div>
      ${isAdmin ? '' : `<div class="panel help-panel"><div><h3>${esc(t('contactTitle'))}</h3><p>${esc(t('contactText'))}</p></div><div class="actions">${contactLinksHtml()}</div></div>`}</div>`;
    handlePendingPoster();
  }
  // A designed cover for PDF menus (no page preview): category icon, shop name and an "Open menu" call to action.
  function menuCoverHtml(shop, page, small = false) {
    return `<div class="menu-cover${small ? ' small' : ''}" aria-hidden="true">
      <i class="mc-ring"></i><span class="mc-icon">${CATEGORY_ICONS[shop.category] || '📋'}</span>
      <span class="mc-kicker">${esc(t('menuCoverKicker'))}</span>
      ${small ? '' : `<strong class="mc-name">${esc(shop.name)}</strong><span class="mc-line"></span>
      <span class="mc-cta">${esc(t('menuCoverCta'))}</span><span class="mc-meta">PDF · ${esc(sizeText(page.size_bytes))}</span>`}</div>`;
  }
  function shopPanelHtml(shop) {
    const config = state.config;
    const now = Date.now();
    const plans = shop.packs.filter((pack) => pack.kind === 'posters' && pack.expires_at && new Date(pack.expires_at).getTime() > now);
    const totalSlots = plans.reduce((sum, pack) => sum + pack.slots, 0);
    const until = plans.reduce((latest, pack) => (!latest || pack.expires_at > latest ? pack.expires_at : latest), null);
    const sum = (key) => shop.offers.reduce((total, offer) => total + (offer[key] || 0), 0);
    const price = rupees(config.pack_amount_paise);
    const isAdmin = Boolean(state.dashboard?.is_admin);
    const paidPlan = plans.some((pack) => pack.source !== 'free');
    const freeNow = freeReady(shop);
    const views = shop.view_count + sum('view_count');
    const proof = !isAdmin && shop.free_used > 0 && !paidPlan && shop.status === 'active' ? `<div class="proof">
        <h3>${esc(t('proofTitle'))}</h3><p>${esc(t('proofText'))}</p>
        <div class="proof-nums"><div><strong>${views}</strong><span>${esc(t('statViews'))}</span></div>
          <div><strong>${shop.call_count + shop.whatsapp_count}</strong><span>${esc(t('proofCalls'))}</span></div>
          <div><strong>${sum('like_count')}</strong><span>${esc(t('statLikes'))}</span></div>
          <div><strong>${shop.share_count + sum('share_count')}</strong><span>${esc(t('statShares'))}</span></div></div>
        <p>${esc(t('proofHelp', { p: price }))}</p>
        <div class="actions">${freeNow ? `<button class="pill-btn small" type="button" data-new-offer="${esc(shop.id)}">${esc(t('proofFreeCta'))}</button>` : ''}
          <button class="pill-btn glow" type="button" data-new-offer="${esc(shop.id)}" data-pay-next>${esc(t('proofCta', { p: price, d: config.pack_days }))}</button></div></div>` : '';
    let slotNote = '';
    if (shop.status === 'active' && shop.free_slots === 0 && !isAdmin) {
      if (freeNow) slotNote = t('freeLeft', { n: config.free_publishes, l: shop.free_left, d: config.free_days });
      else if (shop.free_running && shop.free_left > 0) slotNote = t('freeRunning', { l: shop.free_left, p: price });
      else slotNote = t('payAtPublish', { p: price });
    }
    const slotBar = totalSlots ? `<div class="slot-bar" aria-label="${esc(t('slotsFree', { f: shop.free_slots, t: totalSlots }))}">${Array.from({ length: totalSlots }, (_, i) => `<i class="${i < totalSlots - shop.free_slots ? 'used' : ''}"></i>`).join('')}</div>` : '';
    return `<section class="panel" data-shop-panel="${esc(shop.id)}">
      <nav class="shop-bar" aria-label="${esc(shop.name)}"><strong>🏪 ${esc(shop.name)}</strong>
        <span class="shop-bar-actions">${shop.status === 'active' ? `<button class="pill-btn glow small" type="button" data-new-offer="${esc(shop.id)}">${esc(t('addOffer'))}</button>` : ''}
          <button class="pill-btn small" type="button" data-analytics="${esc(shop.id)}">${esc(t('analyticsBtn'))}</button>
          <button class="pill-btn small" type="button" data-poster-maker="${esc(shop.id)}">${esc(t('posterMakerBtn'))}</button></span></nav>
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between">
        <div><h2>🏪 ${esc(shop.name)}</h2><p style="margin:0;color:var(--muted)">${esc(t(`cat_${shop.category}`))} · 📍 ${esc([shop.area, shop.district, shop.pincode].filter(Boolean).join(', '))}</p>
          ${shopVerifyHtml(shop)}
          ${state.dashboard?.is_admin ? `<p class="owner-line">${shop.owner_email ? `✉️ ${esc(shop.owner_email)} · ` : ''}<span class="badge-${shop.claimed ? 'ok' : 'wait'}">${esc(shop.claimed ? (shop.owner_email ? t('claimedBadge') : t('ownSelf')) : t('waitingBadge'))}</span></p>` : ''}</div>
        <div class="actions" style="margin:0"><button class="pill-btn small" type="button" data-edit-shop="${esc(shop.id)}">✎ ${esc(t('editShop'))}</button>
          ${state.dashboard?.is_admin ? `<button class="pill-btn small" type="button" data-grant="${esc(shop.id)}">${esc(t('grantPack'))}</button>` : ''}
          ${shop.ever_paid ? `<button class="pill-btn small" type="button" data-shop="${esc(shop.slug)}">👁 ${esc(t('viewPublic'))}</button>
          <button class="pill-btn small" type="button" data-share-owner-shop="${esc(shop.slug)}">↗ ${esc(t('shareShop'))}</button>` : ''}</div>
      </div>
      ${shop.status === 'hidden' ? `<p class="locked-note" style="margin-top:12px">${esc(t('hiddenShop'))}${esc(shop.admin_note || '')}</p>` : ''}
      <div class="stats">
        <div class="stat"><strong>${shop.view_count + sum('view_count')}</strong><span>${esc(t('statViews'))}</span></div>
        <div class="stat"><strong>${sum('like_count')}</strong><span>${esc(t('statLikes'))}</span></div>
        <div class="stat"><strong>${shop.call_count}</strong><span>${esc(t('statCalls'))}</span></div>
        <div class="stat"><strong>${shop.whatsapp_count}</strong><span>${esc(t('statWa'))}</span></div>
        ${shop.takes_orders || shop.order_count ? `<div class="stat"><strong>${shop.order_count || 0}</strong><span>${esc(t('statOrders'))}</span></div>` : ''}
        <div class="stat"><strong>${shop.maps_count}</strong><span>${esc(t('statMaps'))}</span></div>
        <div class="stat"><strong>${shop.share_count + sum('share_count')}</strong><span>${esc(t('statShares'))}</span></div>
      </div>
      <div style="margin-top:16px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between">
        <div><strong>${until ? esc(t('planUntil', { d: fmtDate(until) })) : esc(t('noPlan'))}</strong>
          ${totalSlots ? ` · <span style="color:var(--muted)">${esc(t('slotsFree', { f: shop.free_slots, t: totalSlots }))}</span>` : ''}${slotBar}</div>
        <div class="actions" style="margin:0">
          ${shop.status === 'active' ? `<button class="pill-btn glow" type="button" data-new-offer="${esc(shop.id)}">${esc(t('addOffer'))}</button>` : ''}
        </div>
      </div>
      ${slotNote ? `<p class="${freeNow ? 'free-note' : 'nums'}" style="margin:6px 0 0;text-align:right">${esc(slotNote)}</p>` : ''}
      ${draftNoteHtml(shop)}
      ${proof}
      ${!until && shop.ever_paid && !freeNow && !proof ? `<p class="locked-note" style="margin-top:12px">${esc(t('planExpired', { p: price }))}</p>` : ''}
      ${!config.available && shop.free_slots === 0 && !isAdmin && !freeNow ? `<p class="locked-note" style="margin-top:12px">${esc(t('payUnavailable'))} ${esc(t('contactPay'))}</p>` : ''}
      ${shop.offers.length ? `<h3 style="margin:22px 0 0">${esc(t('yourOffers'))}</h3><div class="owner-offers">${shop.offers.map((offer) => ownerOfferHtml(shop, offer)).join('')}</div>` : ''}
      ${videoSectionHtml(shop, Boolean(until))}
      <h3 style="margin:22px 0 4px">📋 ${esc(t('menuTitle'))}</h3>
      ${shop.menu_allowed ? `<p style="margin:0;color:var(--muted);font-size:13px">${esc(t('menuHelp', { k: config.max_menu_image_kb, n: config.max_menu_images, p: config.max_menu_pdf_kb }))}</p>
        <div class="menu-admin">${shop.menu.map((page) => `<figure>${page.kind === 'pdf' ? menuCoverHtml(shop, page, true) : `<img src="${esc(safeUrl(page.url))}" alt="" loading="lazy">`}
          <button type="button" data-del-menu="${esc(page.id)}" aria-label="${esc(t('remove'))}">✕</button></figure>`).join('')}</div>
        <div class="actions"><label class="pill-btn small">${esc(t('addMenuImage'))}<input type="file" accept="image/*,application/pdf" data-menu-image="${esc(shop.id)}" hidden multiple></label>
          <label class="pill-btn small">${esc(t('addMenuPdf'))}<input type="file" accept="application/pdf" data-menu-pdf="${esc(shop.id)}" hidden></label></div>`
        : `<p class="locked-note">${esc(t('menuLocked'))}</p>`}
      ${qrSectionHtml(shop)}
    </section>`;
  }
  function qrSectionHtml(shop) {
    const config = state.config;
    const isAdmin = Boolean(state.dashboard?.is_admin);
    const until = shop.qr_until ? new Date(shop.qr_until) : null;
    const soon = until && until.getTime() - Date.now() < 10 * 86_400_000;
    const price = rupees(config.qr_amount_paise);
    let action = '';
    // Admins can start a shop's free trial for the owner; paying is only for the owner.
    if (shop.status === 'active' && !until && shop.qr_trial_available) action = `<button class="pill-btn glow" type="button" data-qr-trial="${esc(shop.id)}">${esc(t('qrTrialBtn', { d: config.qr_trial_days }))}</button>`;
    else if (shop.status === 'active' && !isAdmin) {
      if (!until || soon) action = `<button class="pill-btn glow" type="button" data-qr-buy="${esc(shop.id)}">${esc(t(until ? 'qrRenewBtn' : 'qrBuyBtn', { p: price, d: config.qr_days }))}</button>`;
    }
    const status = until ? `<span class="qr-status on">${esc(t('qrOn', { d: fmtDate(shop.qr_until) }))}</span>`
      : shop.qr_trial_available ? `<span class="qr-status trial">${esc(t('qrTrialAuto', { d: config.qr_trial_days }))}</span>`
        : `<span class="qr-status off">${esc(t('qrOff'))}</span>`;
    return `<div class="qr-panel" data-qr-panel="${esc(shop.id)}">
      <div class="qr-head"><h3>${esc(t('qrTitle'))}</h3>${status}</div>
      <p class="qr-help">${esc(t('qrHelp'))}</p>
      <p class="qr-stats">${esc(t('qrStats', { s: shop.scan_count }))}${shop.review_count ? ` · ⭐ ${esc(String(shop.review_avg))} (${shop.review_count})` : ''}</p>
      <div class="actions">
        <button class="pill-btn ${until || !action ? 'glow' : ''}" type="button" data-qr-card="${esc(shop.id)}">${esc(t('qrDownload'))}</button>
        <button class="pill-btn" type="button" data-reviews="${esc(shop.id)}">${esc(t('qrReviewsBtn', { n: shop.review_count }))}${shop.reviews_new ? ` <b class="new-badge">${esc(t('qrNew', { n: shop.reviews_new }))}</b>` : ''}</button>
        <button class="pill-btn" type="button" data-contacts="${esc(shop.id)}">${esc(t('contactsBtn', { n: shop.contact_count || 0 }))}</button>
        <a class="pill-btn" href="/m/${esc(shop.slug)}" target="_blank" rel="noopener">${esc(t('qrOpenPage'))}</a>
        ${action}
        ${isAdmin ? `<button class="pill-btn small" type="button" data-grant-qr="${esc(shop.id)}">${esc(t('qrGrant'))}</button>` : ''}
      </div>
      ${until ? '' : `<p class="qr-note">${esc(t('qrMenuAlways'))}</p>`}
      ${!shop.google_review_url && !isAdmin ? `<p class="qr-note">${esc(t('qrGoogleHint'))}</p>` : ''}
      ${drawSectionHtml(shop, Boolean(until || shop.qr_trial_available || isAdmin))}
      ${loyaltySectionHtml(shop, Boolean(until || shop.qr_trial_available))}
    </div>`;
  }
  function loyaltySectionHtml(shop, allowed) {
    const tiers = shop.loyalty_tiers || [];
    const on = Boolean(shop.loyalty_mode && tiers.length);
    return `<div class="draw-section"><div class="qr-head"><h3>${esc(t('loyaltyTitle'))}</h3>
        ${shop.status === 'active' ? `<button class="pill-btn small ${on ? '' : 'glow'}" type="button" data-loyalty-edit="${esc(shop.id)}">${esc(t(on ? 'loyaltyEdit' : 'loyaltySetup'))}</button>` : ''}</div>
      <p class="qr-help">${esc(t('loyaltyHelp'))}</p>
      ${on ? `<div class="draw-card"><div class="draw-prize">🎟️ ${esc(t(shop.loyalty_mode === 'visits' ? 'loyaltyPerVisit' : 'loyaltyPerSpend'))}: ${esc(tiersText({ mode: shop.loyalty_mode, tiers }))}</div>
        <div class="actions"><button class="pill-btn glow" type="button" data-loyalty-list="${esc(shop.id)}">${esc(t('loyaltyCards', { n: shop.loyalty_cards || 0 }))}</button></div></div>` : ''}
      ${allowed ? '' : `<p class="qr-note">${esc(t('loyaltyNeedsQr'))}</p>`}
    </div>`;
  }
  function loyaltyForm(shop) {
    const on = Boolean(shop.loyalty_mode);
    let mode = shop.loyalty_mode || 'spend';
    const tiers = shop.loyalty_tiers || [];
    const row = (i) => `<div class="row2 loy-tier"><div class="field"><label for="loy-need-${i}" data-need-label>${esc(t(mode === 'visits' ? 'loyaltyNeedVisits' : 'loyaltyNeedSpend'))}</label>
        <input id="loy-need-${i}" name="need${i}" type="number" inputmode="numeric" min="1" max="100000" value="${esc(tiers[i]?.need ?? '')}" placeholder="${mode === 'visits' ? 5 * (i + 1) : 1000 * (i + 1)}"></div>
      <div class="field"><label for="loy-reward-${i}">${esc(t('loyaltyReward'))} ${i + 1}</label><input id="loy-reward-${i}" name="reward${i}" maxlength="80" value="${esc(tiers[i]?.reward || '')}" placeholder="${esc(t('loyaltyRewardPh'))}"></div></div>`;
    const sheet = openSheet(`<form novalidate><h2>${esc(t('loyaltyTitle'))} · ${esc(shop.name)}</h2>
      <div class="field"><span>${esc(t('loyaltyHow'))}</span><div class="chip-row" role="radiogroup">
        <button type="button" role="radio" data-loy-mode="spend" aria-pressed="${mode === 'spend'}">💰 ${esc(t('loyaltyPerSpend'))}</button>
        <button type="button" role="radio" data-loy-mode="visits" aria-pressed="${mode === 'visits'}">👣 ${esc(t('loyaltyPerVisit'))}</button></div>
        <small data-mode-help>${esc(t(mode === 'visits' ? 'loyaltyPerVisitHelp' : 'loyaltyPerSpendHelp'))}</small></div>
      <h3 style="margin:14px 0 4px">${esc(t('loyaltyRewards'))}</h3>${[0, 1, 2].map(row).join('')}
      <p class="qr-note">${esc(t('loyaltyExpiry'))}</p><p class="qr-note">${esc(t('loyaltyNeedsQr'))}</p>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button>
        ${on ? `<button type="button" class="pill-btn ghost" data-loyalty-off>${esc(t('loyaltyTurnOff'))}</button>` : ''}
        <button class="pill-btn glow" type="submit">${esc(t('save'))}</button></div></form>`);
    const form = $('form', sheet);
    const errorBox = $('.error', form);
    form.addEventListener('click', (event) => {
      const choice = event.target.closest('[data-loy-mode]');
      if (!choice) return;
      mode = choice.dataset.loyMode;
      $$('[data-loy-mode]', form).forEach((button) => button.setAttribute('aria-pressed', String(button === choice)));
      $('[data-mode-help]', form).textContent = t(mode === 'visits' ? 'loyaltyPerVisitHelp' : 'loyaltyPerSpendHelp');
      $$('[data-need-label]', form).forEach((label) => { label.textContent = t(mode === 'visits' ? 'loyaltyNeedVisits' : 'loyaltyNeedSpend'); });
      $$('input[name^="need"]', form).forEach((input, i) => { input.placeholder = String(mode === 'visits' ? 5 * (i + 1) : 1000 * (i + 1)); });
    });
    const save = async (body, message) => {
      try {
        const saved = await api(`/offers/owner/shops/${shop.id}/loyalty`, { method: 'PUT', auth: true, body });
        sheet.closeSheet(); replaceShop(saved); toast(message);
      } catch (problem) { errorBox.textContent = errorText(problem); errorBox.hidden = false; }
    };
    $('[data-loyalty-off]', form)?.addEventListener('click', () => save({ mode: null, tiers: [] }, t('loyaltyOffDone')));
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const picked = [0, 1, 2].map((i) => ({ need: Number(form[`need${i}`].value), reward: form[`reward${i}`].value.trim() }))
        .filter((tier) => tier.need || tier.reward);
      if (!picked.length || picked.some((tier) => !tier.need || !tier.reward)) { errorBox.textContent = t('loyaltyNeedOne'); errorBox.hidden = false; return; }
      save({ mode, tiers: picked }, t('saved'));
    });
  }
  function loyEntryText(mode, entry) {
    if (entry.kind === 'claim') return `${t('loyClaim', { r: entry.reward })} (−${loyAmount(mode, -entry.amount)})`;
    const earned = mode === 'visits' ? t('loyEarnVisit') : t('loyEarnSpend', { n: entry.amount.toLocaleString('en-IN') });
    return entry.note ? `${earned} · ${t('loyBill', { b: entry.note })}` : earned;
  }
  function loyGoalText(mode, card) {
    if (card.ready.length) return t('loyReadyNow', { r: card.ready.map((tier) => tier.reward).join(', ') });
    if (card.next) return t('loyMore', { n: loyAmount(mode, card.remaining), r: card.next.reward });
    return card.rewards_given ? t('loyAllDone') : '';
  }
  async function openLoyalty(shop) {
    const sheet = openSheet(`<h2>${esc(t('loyaltyListTitle'))} · ${esc(shop.name)}</h2><p class="nums">${esc(t('loyaltyListHelp'))}</p>
      <div class="field"><input type="search" inputmode="numeric" maxlength="14" data-loyalty-q placeholder="🔎 ${esc(t('loyaltySearch'))}" aria-label="${esc(t('loyaltySearch'))}"></div>
      <div class="loyalty-body"><div class="skeleton" style="height:120px" aria-hidden="true"></div></div>`, { onClose: () => renderBusiness() });
    $('.sheet', sheet).classList.add('wide');
    const body = $('.loyalty-body', sheet);
    let page = 1;
    let rows = [];
    let total = 0;
    let query = '';
    let mode = shop.loyalty_mode;
    const isToday = (value) => value && new Date(value).toDateString() === new Date().toDateString();
    const cardHtml = (card) => `<div class="owner-loy${card.ready.length ? ' ready' : ''}" data-card="${esc(card.id)}">
        <div class="owner-loy-top"><div><strong>${esc(card.name || t('anonymous'))}</strong><small>📞 ${esc(card.mobile)}</small></div>
          <div class="owner-loy-balance"><strong>${esc(loyAmount(mode, card.balance))}</strong><small>${esc(loyGoalText(mode, card))}</small></div></div>
        ${card.last_reward_at ? `<small class="${isToday(card.last_reward_at) ? 'given-today' : 'nums'}">${esc(t(isToday(card.last_reward_at) ? 'loyaltyGivenToday' : 'loyaltyLastGiven', { d: shortTime(card.last_reward_at) }))}</small>` : ''}
        <div class="owner-loy-add">${mode === 'visits'
          ? `<button class="pill-btn glow" type="button" data-loy-visit>${esc(t('loyaltyAddVisit'))}</button>`
          : `<input type="number" inputmode="numeric" min="1" max="200000" data-loy-amount placeholder="${esc(t('loyaltyAmountPh'))}" aria-label="${esc(t('loyaltyAmountPh'))}">
             <input data-loy-note maxlength="40" placeholder="${esc(t('loyaltyBillNoPh'))}" aria-label="${esc(t('loyaltyBillNoPh'))}">
             <button class="pill-btn glow" type="button" data-loy-spend>${esc(t('loyaltyAdd'))}</button>`}</div>
        ${card.ready.length ? `<div class="actions" style="margin:8px 0 0">${card.ready.map((tier) => `<button class="pill-btn small gold-btn" type="button" data-loy-give="${tier.need}" data-reward="${esc(tier.reward)}">${esc(t('loyaltyGive', { r: tier.reward }))}</button>`).join('')}</div>` : ''}
        ${card.recent.length ? `<div class="loy-entries">${card.recent.slice(0, 4).map((entry) => `<div class="loy-entry ${entry.kind}"><span>${esc(loyEntryText(mode, entry))}</span><time>${esc(shortTime(entry.created_at))}</time>
          ${entry.can_undo ? `<button class="review-del" type="button" data-loy-undo="${esc(entry.id)}" title="${esc(t('loyaltyUndo'))}" aria-label="${esc(t('loyaltyUndo'))}">↩</button>` : ''}</div>`).join('')}</div>` : ''}
        <button class="link-btn" type="button" data-loy-remove>${esc(t('loyaltyRemoveCard'))}</button></div>`;
    const render = () => {
      body.innerHTML = rows.length ? `<div class="contacts-list">${rows.map(cardHtml).join('')}</div>
        ${rows.length < total ? `<div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-loyalty-more>${esc(t('reviewsMore'))}</button></div>` : ''}`
        : `<div class="oo-empty">${esc(t(query ? 'loyaltyNoMatch' : 'loyaltyEmpty'))}</div>`;
    };
    const load = async () => {
      const data = await api(`/offers/owner/shops/${shop.id}/loyalty?page=${page}${query ? `&q=${query}` : ''}`, { auth: true });
      mode = data.mode || mode; rows = rows.concat(data.results); total = data.total; render();
    };
    const replace = (updated) => { rows = rows.map((row) => (row.id === updated.id ? updated : row)); render(); };
    try { await load(); } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    const search = $('[data-loyalty-q]', sheet);
    search.addEventListener('input', debounce(async () => {
      const digits = search.value.replace(/\D/g, '').replace(/^(91|0)(?=\d{10}$)/, '');
      const next = digits.length >= 4 ? digits.slice(-10) : '';
      if (next === query) return;
      query = next; page = 1; rows = [];
      try { await load(); } catch (problem) { toast(errorText(problem), true); }
    }, 350));
    body.addEventListener('click', async (event) => {
      const button = event.target.closest('button');
      if (!button) return;
      if ('loyaltyMore' in button.dataset) {
        button.disabled = true; page += 1;
        try { await load(); } catch (problem) { page -= 1; button.disabled = false; toast(errorText(problem), true); }
        return;
      }
      const box = button.closest('[data-card]');
      if (!box) return;
      const card = rows.find((row) => row.id === box.dataset.card);
      const run = async (request, message) => {
        button.disabled = true;
        try { replace(await request()); toast(message); } catch (problem) { button.disabled = false; toast(errorText(problem), true); }
      };
      if ('loyVisit' in button.dataset) {
        run(() => api(`/offers/owner/loyalty/cards/${card.id}/earn`, { method: 'POST', auth: true, body: {} }), t('loyaltyAdded'));
      } else if ('loySpend' in button.dataset) {
        const amount = Number($('[data-loy-amount]', box).value);
        if (!amount || amount < 1) { toast(t('loyaltyNeedAmount'), true); return; }
        run(() => api(`/offers/owner/loyalty/cards/${card.id}/earn`, { method: 'POST', auth: true, body: { amount: Math.round(amount), note: $('[data-loy-note]', box).value.trim() } }), t('loyaltyAdded'));
      } else if (button.dataset.loyGive) {
        const need = Number(button.dataset.loyGive);
        if (confirm(t('loyaltyConfirmGive', { r: button.dataset.reward, m: card.mobile, n: loyAmount(mode, need) }))) {
          run(() => api(`/offers/owner/loyalty/cards/${card.id}/claim`, { method: 'POST', auth: true, body: { need } }), t('loyaltyGiven'));
        }
      } else if (button.dataset.loyUndo) {
        run(() => api(`/offers/owner/loyalty/entries/${button.dataset.loyUndo}`, { method: 'DELETE', auth: true }), t('loyaltyUndone'));
      } else if ('loyRemove' in button.dataset && confirm(t('loyaltyConfirmRemove', { m: card.mobile }))) {
        try {
          await api(`/offers/owner/loyalty/cards/${card.id}`, { method: 'DELETE', auth: true });
          rows = rows.filter((row) => row.id !== card.id); total -= 1; render();
        } catch (problem) { toast(errorText(problem), true); }
      }
    });
    search.focus();
  }
  // "First N customers": record each customer's mobile (email optional); the offer's count goes up at once.
  async function openRedemptions(shop, offer) {
    let info = { limit: offer.redeem_limit, count: offer.redeem_count, mode: offer.redeem_mode };
    const sync = () => { offer.redeem_limit = info.limit; offer.redeem_count = info.count; };
    const sheet = openSheet(`<h2>${esc(offer.redeem_limit ? t('redeemSheet', { n: offer.redeem_limit }) : t('redeemBtn'))} · ${esc(offer.title)}</h2>
      <p class="nums">${esc(t('redeemSheetHelp'))}</p>
      <div class="redeem-status"></div>
      <div class="redeem-forms">
      ${state.waSignin ? `<form class="redeem-code-form" novalidate><div class="field"><label for="redeem-code">${esc(t('redeemCodeLabel'))}</label>
        <input id="redeem-code" name="code" inputmode="numeric" autocomplete="off" maxlength="6" pattern="[0-9]*" placeholder="123456"></div>
        <p class="error" hidden></p><div class="actions"><button class="pill-btn glow" type="submit">${esc(t('redeemCodeAdd'))}</button></div></form>
        <details class="redeem-manual"><summary>${esc(t('redeemByMobile'))}</summary>` : ''}
      <form class="redeem-form" novalidate>
        <div class="row2"><div class="field"><label for="redeem-mobile">${esc(t('redeemMobile'))}</label><input id="redeem-mobile" name="mobile" type="tel" inputmode="numeric" maxlength="14" autocomplete="off" required></div>
          <div class="field"><label for="redeem-email">${esc(t('redeemEmail'))}</label><input id="redeem-email" name="email" type="email" maxlength="254" autocomplete="off"></div></div>
        <p class="error" hidden></p>
        <div class="actions"><button class="pill-btn glow" type="submit">${esc(t('redeemAdd'))}</button></div></form>
      ${state.waSignin ? '</details>' : ''}</div>
      <div class="field"><input type="search" inputmode="numeric" maxlength="14" data-redeem-q placeholder="🔎 ${esc(t('redeemSearch'))}" aria-label="${esc(t('redeemSearch'))}"></div>
      <div class="redeem-body"><div class="skeleton" style="height:90px" aria-hidden="true"></div></div>`, { onClose: () => { sync(); renderBusiness(); } });
    $('.sheet', sheet).classList.add('wide');
    const form = $('.redeem-form', sheet);
    const body = $('.redeem-body', sheet);
    const errorBox = $('.error', form);
    let rows = [];
    let total = 0;
    let page = 1;
    let query = '';
    const renderStatus = () => {
      const left = Math.max(0, (info.limit || 0) - info.count);
      const full = info.limit && !left;
      $('.redeem-status', sheet).innerHTML = info.limit ? `<div class="redeem-box${full ? ' full' : ''}"><div class="redeem-top"><strong>${esc(t('redeemProgress', { c: info.count, n: info.limit, l: left }))}</strong></div>
        <div class="redeem-bar"><i style="width:${Math.min(100, Math.round((info.count / info.limit) * 100))}%"></i></div>${full ? `<small>${esc(t('redeemFullOwner', { n: info.limit }))}</small>` : ''}</div>`
        : `<p class="nums">${esc(t('redeemOwnerOff', { c: info.count }))}</p>`;
      $('.redeem-forms', sheet).hidden = !info.limit || full;
    };
    const render = () => {
      renderStatus();
      body.innerHTML = rows.length ? `<div class="contacts-list">${rows.map((row) => `<div class="loy-entry" data-row="${esc(row.id)}"><span>📞 ${esc(row.mobile)}${row.email ? ` · ✉ ${esc(row.email)}` : ''}${row.verified ? ` <b class="verified-badge">${esc(t('redeemVerifiedTag'))}</b>` : ''}</span>
          <time>${esc(shortTime(row.created_at))}</time><button class="review-del" type="button" data-redeem-del="${esc(row.id)}" data-mobile="${esc(row.mobile)}" title="${esc(t('redeemRemove'))}" aria-label="${esc(t('redeemRemove'))}">✕</button></div>`).join('')}</div>
        ${rows.length < total ? `<div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-redeem-more>${esc(t('reviewsMore'))}</button></div>` : ''}`
        : `<div class="oo-empty">${esc(t(query ? 'redeemNoMatch' : 'redeemEmpty'))}</div>`;
    };
    const apply = (data, append = false) => {
      info = { limit: data.limit, count: data.count, mode: data.mode };
      rows = append ? rows.concat(data.results) : data.results; total = data.total;
      sync(); render();
    };
    const load = async (append = false) => apply(await api(`/offers/owner/offers/${offer.id}/redemptions?page=${page}${query ? `&q=${query}` : ''}`, { auth: true }), append);
    try { await load(); } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      const mobile = form.mobile.value.trim();
      if (!mobile) { form.mobile.focus(); return; }
      const submit = $('button[type=submit]', form);
      submit.disabled = true;
      try {
        query = ''; page = 1; $('[data-redeem-q]', sheet).value = '';
        apply(await api(`/offers/owner/offers/${offer.id}/redemptions`, { method: 'POST', auth: true, body: { mobile, email: form.email.value.trim() || null } }));
        form.reset();
        toast(t('redeemAdded', { l: Math.max(0, (info.limit || 0) - info.count) }));
        if (!form.hidden) form.mobile.focus();
      } catch (problem) { errorBox.textContent = errorText(problem); errorBox.hidden = false; }
      submit.disabled = false;
    });
    const codeForm = $('.redeem-code-form', sheet);
    codeForm?.addEventListener('submit', async (event) => {
      event.preventDefault();
      const box = $('.error', codeForm);
      box.hidden = true;
      const code = codeForm.code.value.replace(/\D/g, '');
      if (code.length !== 6) { codeForm.code.focus(); return; }
      const submit = $('button[type=submit]', codeForm);
      submit.disabled = true;
      try {
        query = ''; page = 1; $('[data-redeem-q]', sheet).value = '';
        apply(await api(`/offers/owner/offers/${offer.id}/redemptions`, { method: 'POST', auth: true, body: { code } }));
        codeForm.reset();
        toast(t('redeemAdded', { l: Math.max(0, (info.limit || 0) - info.count) }));
        codeForm.code.focus();
      } catch (problem) { box.textContent = errorText(problem); box.hidden = false; }
      submit.disabled = false;
    });
    const search = $('[data-redeem-q]', sheet);
    search.addEventListener('input', debounce(async () => {
      const digits = search.value.replace(/\D/g, '').replace(/^(91|0)(?=\d{10}$)/, '');
      const next = digits.length >= 4 ? digits.slice(-10) : '';
      if (next === query) return;
      query = next; page = 1;
      try { await load(); } catch (problem) { toast(errorText(problem), true); }
    }, 350));
    body.addEventListener('click', async (event) => {
      const button = event.target.closest('button');
      if (!button) return;
      if ('redeemMore' in button.dataset) {
        button.disabled = true; page += 1;
        try { await load(true); } catch (problem) { page -= 1; button.disabled = false; toast(errorText(problem), true); }
      } else if (button.dataset.redeemDel && confirm(t('redeemConfirmRemove', { m: button.dataset.mobile }))) {
        button.disabled = true;
        try {
          query = ''; page = 1; search.value = '';
          apply(await api(`/offers/owner/redemptions/${button.dataset.redeemDel}`, { method: 'DELETE', auth: true }));
          toast(t('redeemRemoved'));
        } catch (problem) { button.disabled = false; toast(errorText(problem), true); }
      }
    });
    if (!$('.redeem-forms', sheet).hidden) (codeForm ? codeForm.code : form.mobile).focus();
  }
  function drawSectionHtml(shop, allowed) {
    const draws = shop.draws || [];
    const open = draws.find((draw) => draw.status === 'open');
    const past = draws.filter((draw) => draw !== open).slice(0, 3);
    const winnerLine = (draw) => (draw.winner ? t('drawWinnerIs', { n: draw.winner.name || t('anonymous'), b: draw.winner.bill_no }) : '');
    let current = `<p class="qr-note">${esc(t('drawNone'))}</p>`;
    if (open) {
      current = `<div class="draw-card${open.running ? '' : ' ended'}"><div class="draw-prize">🎁 ${esc(open.prize)}</div>
        <p class="qr-note">${esc(open.running ? t('drawRunning', { d: fmtDate(open.ends_at) }) : t('drawEnded', { d: fmtDate(open.ends_at) }))}${open.details ? ` · ${esc(open.details)}` : ''}</p>
        <div class="actions"><button class="pill-btn" type="button" data-draw-entries="${esc(open.id)}">${esc(t('drawEntries', { n: open.entry_count }))}</button>
          <button class="pill-btn glow" type="button" data-draw-pick="${esc(open.id)}" ${open.entry_count ? '' : 'disabled'}>${esc(t('drawPick'))}</button>
          <button class="pill-btn small ghost" type="button" data-draw-cancel="${esc(open.id)}">${esc(t('drawCancel'))}</button></div></div>`;
    }
    const latest = past[0];
    const winner = latest?.winner && !open ? `<div class="draw-card won"><div class="draw-prize">🏆 ${esc(latest.prize)}</div>
        <p><strong>${esc(winnerLine(latest))}</strong></p><p class="qr-note">${esc(t('drawWinnerHelp'))}</p>
        <div class="actions"><a class="pill-btn glow" href="tel:+91${esc(latest.winner.mobile)}">${esc(t('drawCall'))} · ${esc(latest.winner.mobile)}</a>
          <button class="pill-btn small" type="button" data-draw-redraw="${esc(latest.id)}">${esc(t('drawRedraw'))}</button>
          <button class="pill-btn small" type="button" data-draw-entries="${esc(latest.id)}">${esc(t('drawEntries', { n: latest.entry_count }))}</button></div></div>` : '';
    return `<div class="draw-section"><div class="qr-head"><h3>${esc(t('drawTitle'))}</h3>
        ${!open && allowed && shop.status === 'active' ? `<button class="pill-btn small glow" type="button" data-draw-new="${esc(shop.id)}">${esc(t('drawStart'))}</button>` : ''}</div>
      <p class="qr-help">${esc(t('drawHelp'))}</p>${current}${winner}
      ${past.length > (winner ? 1 : 0) ? `<details class="draw-past"><summary>${esc(t('drawPast'))}</summary>${past.slice(winner ? 1 : 0).map((draw) => `<p>🎁 ${esc(draw.prize)} · ${esc(fmtDate(draw.ends_at))}${draw.winner ? ` · ${esc(winnerLine(draw))}` : ''}</p>`).join('')}</details>` : ''}
    </div>`;
  }
  // Which "today" button is pressed: the owner's status if set today, else Live.
  function todayPressed(offer, value) {
    const owner = ['out_of_stock', 'crowded', 'ending_soon'].includes(offer.live_state) ? offer.live_state
      : offer.live_state === 'starts_at' && offer.live_time && offer.live_time !== offer.open_time ? 'starts_at' : 'live';
    return owner === value;
  }
  function shopVerifyHtml(shop) {
    if (shop.phone_verified) return `<p class="owner-line"><span class="verified-badge">${esc(t('verifiedShop'))}</span></p>`;
    if (!state.waSignin || state.dashboard?.is_admin) return '';
    const mine = verifiedMobile();
    return `<p class="owner-line nums">${esc(mine ? t('shopVerifyOther', { m: mine }) : t('shopVerifyHelp'))}
      ${mine ? '' : ` <button class="pill-btn small wa-btn" type="button" data-verify-shop>${esc(t('shopVerifyBtn'))}</button>`}</p>`;
  }
  function ownerOfferHtml(shop, offer) {
    const ended = new Date(offer.ends_at).getTime() <= Date.now();
    const status = offer.status === 'hidden' ? 'hidden' : ended ? 'ended' : offer.paused ? 'off' : 'live';
    const boostedUntil = offer.boosted_until && new Date(offer.boosted_until).getTime() > Date.now() ? offer.boosted_until : null;
    const config = state.config;
    const images = offer.images?.length ? offer.images : [{ id: 'cover', thumb_url: offer.thumb_url }];
    const canEditImages = status === 'live' || status === 'off';
    return `<div class="owner-offer"><div class="pic">${status === 'hidden' ? esc(t('hidden')) : `<img src="${esc(safeUrl(offer.thumb_url))}" alt="" loading="lazy">`}</div>
      <div><h3>${esc(offer.discount_label ? `${offer.discount_label} · ${offer.title}` : offer.title)}</h3>
        <span class="status ${status}">${esc({ live: t('live'), ended: t('ended'), hidden: t('hidden'), off: t('offLabel') }[status])}</span>
        ${status === 'off' ? `<span class="nums">${esc(t('offHelp'))}</span>` : ''}
        ${offer.deal_type && DEAL_TYPES[offer.deal_type] ? `<span class="nums deal-owner">${esc(t(offer.deal_auto ? 'dealDetected' : 'dealOwner', { d: `${DEAL_TYPES[offer.deal_type]} ${t(`deal_${offer.deal_type}`)}` }))}</span>` : ''}
        <span class="nums">${esc(status === 'live' ? endsText(offer.ends_at) : fmtDate(offer.ends_at))}${boostedUntil ? ` · 🚀 ${esc(t('boostedUntil', { d: fmtDate(boostedUntil) }))}` : ''}</span>
        ${offer.hidden_reason ? `<div class="nums" style="color:#ffb3be">${esc(offer.hidden_reason)}</div>` : ''}
        <div class="nums">👁 ${offer.view_count} · ❤ ${offer.like_count} · ↗ ${offer.share_count} · 👆 ${offer.click_count}</div>
        ${offer.redeem_limit || offer.redeem_count ? `<div class="redeem-owner${offer.redeem_limit && !redeemLeft(offer) ? ' full' : ''}"><span>${esc(offer.redeem_limit
          ? t('redeemOwnerLine', { c: offer.redeem_count, n: offer.redeem_limit, l: redeemLeft(offer) }) : t('redeemOwnerOff', { c: offer.redeem_count }))}</span>
          ${status === 'live' || status === 'off' || offer.redeem_count ? `<button class="pill-btn small glow" type="button" data-redeem="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">${esc(t('redeemBtn'))}</button>` : ''}</div>` : ''}
        ${status === 'hidden' ? '' : `<div class="img-row" aria-label="${esc(t('imagesLabel', { n: images.length }))}"><span class="nums">${esc(t('imagesLabel', { n: images.length }))}</span>
          ${images.map((image) => `<figure><img src="${esc(safeUrl(image.thumb_url))}" alt="" loading="lazy">${canEditImages && images.length > 1 ? `<button type="button" data-del-image="${esc(image.id)}" data-offer-id="${esc(offer.id)}" aria-label="${esc(t('removeImage'))}">✕</button>` : ''}</figure>`).join('')}
          ${canEditImages && images.length < 3 ? `<label class="add-img" title="${esc(t('addImage'))}">＋<input type="file" accept="image/*" data-add-image="${esc(offer.id)}" multiple hidden></label>` : ''}</div>`}
        ${(offer.banners || []).map((banner) => `<div class="banner-line">${esc(t('bannerLine', { p: banner.pincode, d: fmtDate(banner.ends_at) }))}${state.dashboard?.is_admin ? ` · ₹${rupees(banner.amount_paise)} <button type="button" class="link-btn" data-del-banner="${esc(banner.id)}">${esc(t('removeBanner'))}</button>` : ''}</div>`).join('')}
        ${status === 'live' ? `<div class="today-row"><span class="nums">🕛 ${esc(hoursText(offer))} · ${t('todayLabel')}</span> ${stateHtml(offer)}</div>
        <div class="today-btns" role="group" aria-label="${esc(t('todayLabel'))}">${[['live', 'setLive'], ['out_of_stock', 'setOut'], ['crowded', 'setCrowded'], ['ending_soon', 'setEnding'], ['starts_at', 'setStarts']]
          .map(([value, label]) => `<button type="button" class="${todayPressed(offer, value) ? 'on' : ''}" aria-pressed="${todayPressed(offer, value)}" data-today="${value}" data-offer-id="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">${esc(t(label))}</button>`).join('')}</div>
        <div class="nums">${esc(t('todayReset'))}</div>` : ''}
        <div class="actions">
          ${status === 'live' ? `<button class="pill-btn small" type="button" data-edit-offer="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">✎ ${esc(t('edit'))}</button>
            ${state.dashboard?.is_admin ? `<button class="pill-btn small" type="button" data-banner="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">${esc(t('bannerBtn'))}</button>` : ''}
            <button class="pill-btn small" type="button" data-boost="${esc(offer.id)}" data-shop-id="${esc(shop.id)}" ${config.available ? '' : 'disabled'}>${esc(t('boost', { p: rupees(config.boost_amount_paise) }))}</button>
            <button class="pill-btn small" type="button" data-share-owner-offer="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">↗ ${esc(t('share'))}</button>` : ''}
          ${status === 'off' ? `<button class="pill-btn small glow" type="button" data-pause="${esc(offer.id)}" data-paused="false">${esc(t('turnOn'))}</button>
            <button class="pill-btn small" type="button" data-edit-offer="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">✎ ${esc(t('edit'))}</button>` : ''}
          ${status === 'live' ? `<button class="pill-btn small" type="button" data-pause="${esc(offer.id)}" data-paused="true">${esc(t('turnOff'))}</button>` : ''}
          ${(status === 'live' || status === 'off') && !state.dashboard?.is_admin && config.available && new Date(offer.ends_at).getTime() - Date.now() < 10 * 86_400_000
            ? `<button class="pill-btn small glow" type="button" data-extend="${esc(offer.id)}" data-shop-id="${esc(shop.id)}">${esc(t('extendBtn', { d: config.pack_days, p: rupees(config.pack_amount_paise) }))}</button>` : ''}
          ${status === 'ended' && shop.free_slots > 0 ? `<button class="pill-btn small glow" type="button" data-relaunch="${esc(offer.id)}">↻ ${esc(t('runAgain'))}</button>` : ''}
          ${status !== 'hidden' ? `<button class="pill-btn small danger" type="button" data-del-offer="${esc(offer.id)}">🗑 ${esc(t('remove'))}</button>` : ''}
        </div></div></div>`;
  }
  const ownerShop = (id) => state.dashboard?.shops.find((shop) => shop.id === id);
  function replaceShop(shop) {
    const shops = state.dashboard.shops;
    const index = shops.findIndex((item) => item.id === shop.id);
    if (index >= 0) shops[index] = shop; else shops.push(shop);
    renderBusiness();
  }
  function shopForm(shop) {
    const field = (name, label, value, attrs = '') => `<div class="field"><label for="shop-${name}">${esc(t(label))}</label><input id="shop-${name}" name="${name}" value="${esc(value ?? '')}" ${attrs}></div>`;
    const sheet = openSheet(`<form novalidate><h2>${esc(shop ? t('editShop') : t('createShop'))}</h2>
      ${field('name', 'shopName', shop?.name, 'required maxlength="80" autocomplete="organization"')}
      <div class="field"><label for="shop-category">${esc(t('category'))}</label><select id="shop-category" name="category">${CATEGORIES.map((key) => `<option value="${key}" ${shop?.category === key ? 'selected' : ''}>${esc(t(`cat_${key}`))}</option>`).join('')}</select></div>
      <div class="row2">${field('phone', 'phone', shop?.phone, 'required type="tel" inputmode="tel" maxlength="16"')}${field('whatsapp', 'whatsappNo', shop?.whatsapp, 'type="tel" inputmode="tel" maxlength="16"')}</div>
      ${field('address', 'address', shop?.address, 'required maxlength="200" autocomplete="street-address"')}
      <div class="field"><label for="shop-place">${esc(t('place'))}</label><input id="shop-place" name="place" value="${esc(shop?.pincode || place()?.pincode || '')}" required><small>${esc(t('placeHelp'))}</small></div>
      ${field('maps_url', 'mapsUrl', shop?.maps_url, 'type="url" inputmode="url" maxlength="500" placeholder="https://maps.app.goo.gl/…"')}
      ${field('order_url', 'orderUrl', shop?.order_url, 'type="url" inputmode="url" maxlength="500" placeholder="https://…"')}
      <fieldset class="order-set"><legend>${esc(t('orderSettings'))}</legend>
        <label class="qr-check"><input type="checkbox" name="takes_orders" ${shop && !shop.takes_orders ? '' : 'checked'}> ${esc(t('orderTakes'))}</label>
        <label class="qr-check"><input type="checkbox" name="home_delivery" ${shop?.home_delivery ? 'checked' : ''}> ${esc(t('orderHomeDelivery'))}</label>
        <label class="qr-check"><input type="checkbox" name="table_booking" ${shop?.table_booking ? 'checked' : ''}> ${esc(t('orderTableBooking'))}</label>
        ${field('order_note', 'orderNote', shop?.order_note, `maxlength="120" placeholder="${esc(t('orderNotePh'))}"`)}</fieldset>
      <div class="field"><label for="shop-google_review_url">${esc(t('googleReviewUrl'))}</label><input id="shop-google_review_url" name="google_review_url" type="url" inputmode="url" maxlength="500" value="${esc(shop?.google_review_url || '')}" placeholder="https://g.page/r/…/review"><small>${esc(t('googleReviewHelp'))}</small></div>
      <label class="qr-check"><input type="checkbox" name="show_rating" ${shop?.show_rating ? 'checked' : ''}> ${esc(t('showRating'))}</label>
      <small class="nums" style="display:block;margin:-4px 0 10px">${esc(t('showRatingHelp'))}</small>
      <div class="field"><label for="shop-about">${esc(t('about'))}</label><textarea id="shop-about" name="about" maxlength="300">${esc(shop?.about || '')}</textarea></div>
      ${state.dashboard?.is_admin ? `<div class="field"><label for="shop-owner_email">${esc(t('ownerEmail'))}</label><input id="shop-owner_email" name="owner_email" type="email" autocomplete="off" maxlength="254" value="${esc(shop?.owner_email || '')}" placeholder="owner@gmail.com"><small>${esc(t('ownerEmailHelp'))}</small></div>` : ''}
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('save'))}</button></div></form>`);
    const form = $('form', sheet);
    const placeInput = form.place;
    window.RCLocation?.attach(placeInput);
    if (shop?.area) { placeInput.rcPlace = { pincode: shop.pincode, area: shop.area, district: shop.district }; placeInput.value = `${shop.area} (${shop.pincode})`; }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const errorBox = $('.error', form);
      errorBox.hidden = true;
      const picked = window.RCLocation ? window.RCLocation.picked(placeInput) : (/^[1-9]\d{5}$/.test(placeInput.value.trim()) ? { pincode: placeInput.value.trim() } : null);
      if (!picked) { errorBox.textContent = t('placeHelp'); errorBox.hidden = false; return; }
      const body = {
        name: form.name.value.trim(), category: form.category.value, phone: form.phone.value.trim(), whatsapp: form.whatsapp.value.trim() || null,
        address: form.address.value.trim(), area: picked.area || shop?.area || '', district: picked.district || shop?.district || '', pincode: picked.pincode,
        maps_url: form.maps_url.value.trim() || null, order_url: form.order_url.value.trim() || null, about: form.about.value.trim(),
        google_review_url: form.google_review_url.value.trim() || null,
        show_rating: form.show_rating.checked,
        takes_orders: form.takes_orders.checked, home_delivery: form.home_delivery.checked, table_booking: form.table_booking.checked,
        order_note: form.order_note.value.trim(),
        profile_id: shop?.profile_id || null,
        owner_email: form.owner_email ? form.owner_email.value.trim() || null : null,
      };
      const submit = $('button[type=submit]', form);
      submit.disabled = true; submit.textContent = t('saving');
      try {
        const saved = await api(shop ? `/offers/owner/shops/${shop.id}` : '/offers/owner/shops', { method: shop ? 'PUT' : 'POST', auth: true, body });
        sheet.closeSheet();
        replaceShop(saved);
        toast(t('saved'));
      } catch (problem) {
        errorBox.textContent = errorText(problem); errorBox.hidden = false;
        submit.disabled = false; submit.textContent = t('save');
      }
    });
  }
  // ---------- images (compressed in the browser) ----------
  async function loadImage(file) {
    if (window.createImageBitmap) {
      try { return await createImageBitmap(file, { imageOrientation: 'from-image' }); } catch (_) { /* Fall back to <img>. */ }
    }
    return new Promise((resolve, reject) => {
      const img = new Image();
      const url = URL.createObjectURL(file);
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error(t('imageTooBig'))); };
      img.src = url;
    });
  }
  const sizeOf = (img) => ({ w: img.naturalWidth || img.width, h: img.naturalHeight || img.height });
  // Whole poster fitted into 4:5 over a blurred, darkened copy of itself (no cropping of the shop's text).
  function posterCanvas(img, width, height) {
    const { w, h } = sizeOf(img);
    const canvas = document.createElement('canvas');
    canvas.width = width; canvas.height = height;
    const ctx = canvas.getContext('2d');
    const tiny = document.createElement('canvas');
    tiny.width = 24; tiny.height = 30;
    const cover = Math.max(24 / w, 30 / h);
    tiny.getContext('2d').drawImage(img, (24 - w * cover) / 2, (30 - h * cover) / 2, w * cover, h * cover);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(tiny, 0, 0, width, height);
    ctx.fillStyle = 'rgba(0,0,0,.28)';
    ctx.fillRect(0, 0, width, height);
    const fit = Math.min(width / w, height / h);
    ctx.drawImage(img, (width - w * fit) / 2, (height - h * fit) / 2, w * fit, h * fit);
    return canvas;
  }
  function scaledCanvas(img, maxWidth) {
    const { w, h } = sizeOf(img);
    const scale = Math.min(1, maxWidth / w);
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    return canvas;
  }
  const toBlob = (canvas, type, quality) => new Promise((resolve) => canvas.toBlob(resolve, type, quality));
  async function encode(canvas, type, maxBytes) {
    for (const quality of [0.86, 0.8, 0.72, 0.64, 0.56, 0.48, 0.4]) {
      let blob = await toBlob(canvas, type, quality);
      if (blob && blob.type !== type) blob = await toBlob(canvas, 'image/jpeg', quality);
      if (blob && blob.size <= maxBytes) return blob;
    }
    throw new Error(t('imageTooBig'));
  }
  const dataUrl = (blob) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error(t('imageTooBig')));
    reader.readAsDataURL(blob);
  });
  async function preparePoster(file) {
    return preparePosterImage(await loadImage(file));
  }
  // Any drawable (image, bitmap or the poster maker's canvas) → compressed poster + thumbnail data URLs.
  async function preparePosterImage(img) {
    const poster = await encode(posterCanvas(img, 1080, 1350), 'image/webp', 440_000);
    const thumb = await encode(posterCanvas(img, 540, 675), 'image/jpeg', 85_000);
    return { poster: await dataUrl(poster), thumb: await dataUrl(thumb) };
  }

  // ---------- offer form ----------
  const isoDay = (date) => date.toLocaleDateString('en-CA');
  // Under an end-date field: when the plan (not the 30-day limit) stops the date, say so and how to go further.
  function planLimitNote(maxDay, startsAt, isOffer = false) {
    if (!maxDay || !state.config) return '';
    const start = startsAt ? new Date(startsAt) : new Date();
    const fullRun = isoDay(new Date(start.getTime() + state.config.max_days * 86_400_000));
    if (maxDay >= fullRun) return '';
    return ` ${esc(isOffer ? t('endsPlanNoteOffer', { d: fmtDate(maxDay), n: state.config.pack_days }) : t('endsPlanNote', { d: fmtDate(maxDay) }))}`;
  }
  // Product types: the shop category's suggestions as toggle chips, plus the owner's own words (comma separated).
  function tagPickerHtml(shop, offer) {
    const suggestions = PRODUCT_TYPES[shop.category] || [];
    const current = offer?.tags || [];
    const own = current.filter((tag) => !suggestions.includes(tag));
    return `<fieldset class="field tags-field"><legend>${esc(t('productTypes'))}</legend>
      <small>${esc(t('productTypesHelp', { n: MAX_TAGS }))}</small>
      ${suggestions.length ? `<div class="chips tag-picks">${suggestions.map((key) => `<button type="button" data-tag-pick="${esc(key)}" aria-pressed="${current.includes(key)}">${esc(tagLabel(key))}</button>`).join('')}</div>` : ''}
      <input name="tags_own" maxlength="200" autocomplete="off" aria-label="${esc(t('productOwn'))}" placeholder="${esc(t('productOwn'))}" value="${esc(own.join(', '))}"></fieldset>`;
  }
  function redeemFieldsHtml(offer) {
    const on = Boolean(offer?.redeem_limit);
    const mode = offer?.redeem_mode || 'visit';
    return `<fieldset class="field redeem-field"><legend>${esc(t('redeemTitle'))}</legend>
      <label class="redeem-limit"><input type="checkbox" name="redeem_on" ${on ? 'checked' : ''}> ${esc(t('redeemToggle'))}
        <input type="number" name="redeem_limit" inputmode="numeric" min="${Math.max(1, offer?.redeem_count || 0)}" max="10000" value="${esc(offer?.redeem_limit || 100)}" aria-label="${esc(t('redeemCustomers'))}"> ${esc(t('redeemCustomers'))}</label>
      <div class="hours-mode redeem-modes" ${on ? '' : 'hidden'}>
        <label><input type="radio" name="redeem_mode" value="visit" ${mode === 'visit' ? 'checked' : ''}> ${esc(t('redeemVisit'))}</label>
        <label><input type="radio" name="redeem_mode" value="whatsapp" ${mode === 'whatsapp' ? 'checked' : ''}> ${esc(t('redeemWhatsapp'))}</label></div>
      <small>${esc(t('redeemHelp'))}</small></fieldset>`;
  }
  // { redeem_limit, redeem_mode } for the offer body, or { error } when the limit is missing.
  function formRedeem(form) {
    if (!form.redeem_on.checked) return { redeem_limit: null };
    const limit = Math.round(Number(form.redeem_limit.value));
    if (!limit || limit < 1) return { error: t('redeemNeedLimit') };
    return { redeem_limit: limit, redeem_mode: form.redeem_mode.value || 'visit' };
  }
  function formTags(form) {
    const picked = $$('[data-tag-pick][aria-pressed="true"]', form).map((button) => button.dataset.tagPick);
    const own = (form.tags_own?.value || '').split(/[,\n]/).map(cleanTag).filter((tag) => tag.length >= 2);
    return [...new Set([...picked, ...own])];
  }
  function offerForm(shop, offer) {
    const config = state.config;
    // Without a plan yet, the new pack (bought at publish) allows up to max_days from today.
    let maxDay = shop.last_end_date || isoDay(new Date(Date.now() + config.max_days * 86_400_000));
    if (!offer && !state.payNext && freeReady(shop)) maxDay = isoDay(new Date(Date.now() + Math.min(config.free_days, config.max_days) * 86_400_000));
    if (offer) maxDay = offer.max_end_date || maxDay;
    const text = (name, label, value, attrs = '') => `<div class="field"><label for="offer-${name}">${esc(t(label))}</label><input id="offer-${name}" name="${name}" value="${esc(value ?? '')}" ${attrs}></div>`;
    const sheet = openSheet(`<form novalidate><h2>${esc(offer ? t('editOffer') : t('newOffer'))} · ${esc(shop.name)}</h2>
      ${offer ? '' : `<div class="field"><span>${esc(t('poster'))}</span><label class="poster-drop" id="poster-drop"><span>${esc(t('choosePoster'))}<br><small>${esc(t('posterHelp'))}</small></span><input type="file" accept="image/*" name="poster" multiple></label>
        <div class="poster-help"><strong>${esc(t('noPosterTitle'))}</strong>
          <div class="actions"><button type="button" class="pill-btn small glow" data-maker-tab="make">${esc(t('makeHere'))}</button>
          <button type="button" class="pill-btn small" data-maker-tab="ai">${esc(t('makeAi'))}</button></div></div>
        <div class="maker-slot" hidden>${posterMakerHtml(false)}</div></div>`}
      ${text('title', 'offerTitle', offer?.title, 'required maxlength="80"')}
      ${text('discount_label', 'discountLabel', offer?.discount_label, 'maxlength="24"')}
      <div class="row2"><div class="field"><label for="offer-deal">${esc(t('dealLabel'))}</label><select id="offer-deal" name="deal_type">
          <option value="">${esc(t('dealAutoOption'))}</option>
          ${Object.entries(DEAL_TYPES).map(([key, icon]) => `<option value="${key}" ${offer && !offer.deal_auto && offer.deal_type === key ? 'selected' : ''}>${icon} ${esc(t(`deal_${key}`))}</option>`).join('')}</select>
          <small>${esc(t('dealHelp'))}</small></div>
        <div class="field"><label for="offer-discount-pct">${esc(t('discountPctLabel'))}</label><input id="offer-discount-pct" name="discount_pct" type="number" inputmode="numeric" min="1" max="95" step="1" value="${offer && !offer.deal_auto && offer.discount_pct ? esc(offer.discount_pct) : ''}" placeholder="e.g. 30">
          <small>${esc(t('discountPctHelp'))}</small></div></div>
      <div class="field"><label for="offer-details">${esc(t('details'))}</label><textarea id="offer-details" name="details" maxlength="400">${esc(offer?.details || '')}</textarea></div>
      ${tagPickerHtml(shop, offer)}
      ${redeemFieldsHtml(offer)}
      <div class="row2">${text('coupon_code', 'couponCode', offer?.coupon_code, 'maxlength="24" autocapitalize="characters" style="text-transform:uppercase"')}
        ${text('order_url', 'orderUrl', offer?.order_url && offer.order_url !== shop.order_url ? offer.order_url : '', 'type="url" maxlength="500" placeholder="https://…"')}</div>
      ${text('video_url', 'videoUrl', offer?.video_url, 'type="url" maxlength="500" placeholder="https://youtube.com/shorts/…"')}
      <div class="row2"><div class="field"><label for="offer-festival">${esc(t('festival'))}</label><select id="offer-festival" name="festival"><option value="">${esc(t('none'))}</option>
        ${FESTIVALS.map((key) => `<option value="${key}" ${offer?.festival === key ? 'selected' : ''}>${esc(t(`fest_${key}`))}</option>`).join('')}</select></div>
        <div class="field"><label for="offer-ends">${esc(t('endsOnLabel'))}</label><input id="offer-ends" name="ends_on" type="date" min="${isoDay(new Date())}" ${maxDay ? `max="${esc(maxDay)}"` : ''} value="${offer ? esc(isoDay(new Date(offer.ends_at))) : ''}">
        <small>${esc(t('endsHelp', { x: config.default_days, d: maxDay ? fmtDate(maxDay) : '—' }))}${planLimitNote(maxDay, offer?.starts_at, Boolean(offer))}</small></div></div>
      <fieldset class="field hours-field"><legend>${esc(t('hoursLabel'))}</legend>
        <div class="hours-mode">
          <label><input type="radio" name="hours_mode" value="all" ${offer?.open_time ? '' : 'checked'}> ${esc(t('allDay'))}</label>
          <label><input type="radio" name="hours_mode" value="set" ${offer?.open_time ? 'checked' : ''}> ${esc(t('setHours'))}</label>
          <button type="button" class="pill-btn small" data-hours-preset>${esc(t('hoursPreset'))}</button>
        </div>
        <div class="row2 hours-inputs" ${offer?.open_time ? '' : 'hidden'}>
          <div class="field"><label for="offer-open">${esc(t('opensAt'))}</label><input id="offer-open" name="open_time" type="time" step="900" value="${esc(offer?.open_time || '12:00')}"></div>
          <div class="field"><label for="offer-close">${esc(t('closesAt'))}</label><input id="offer-close" name="close_time" type="time" step="900" value="${esc(offer?.close_time || '22:00')}"></div>
        </div></fieldset>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(offer ? t('save') : t('publish'))}</button></div></form>`);
    const form = $('form', sheet);
    let images = null;
    let prepared = [];
    const errorBox = $('.error', form);
    const pending = !offer ? state.pendingPoster : null;
    if (pending) {
      state.pendingPoster = null;
      prepared = [pending.made];
      images = pending.made;
      $('#poster-drop', form).insertAdjacentHTML('afterbegin', `<img src="${images.poster}" alt="">`);
      const fill = (name, value) => { if (value && !form[name].value) form[name].value = value; };
      fill('title', pending.title); fill('discount_label', pending.discount); fill('details', pending.details); fill('coupon_code', pending.coupon);
      if (pending.endsOn && form.ends_on.max && pending.endsOn <= form.ends_on.max) form.ends_on.value = pending.endsOn;
    }
    if (!offer) {
      const slot = $('.maker-slot', form);
      const maker = wirePosterMaker(slot, shop, {
        readText: () => ({ title: form.title.value, discount: form.discount_label.value, details: form.details.value,
          coupon: form.coupon_code.value, endsOn: form.ends_on.value, festival: form.festival.value }),
        onUse: async (source) => {
          const made = await preparePosterImage(source);
          prepared = [made, ...prepared].slice(0, 3);
          images = prepared[0];
          const drop = $('#poster-drop', form);
          $('img', drop)?.remove();
          $('.drop-count', drop)?.remove();
          drop.insertAdjacentHTML('afterbegin', `<img src="${images.poster}" alt="">${prepared.length > 1 ? `<b class="drop-count">1/${prepared.length}</b>` : ''}`);
          slot.hidden = true;
          toast(t('posterAdded'));
        },
      });
      $$('[data-maker-tab]', form).forEach((button) => button.addEventListener('click', () => {
        slot.hidden = false;
        form.closest('.sheet')?.classList.add('wide');
        maker.show(button.dataset.makerTab);
        slot.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }));
      ['title', 'discount_label', 'details', 'coupon_code', 'ends_on', 'festival'].forEach((name) => form[name].addEventListener('input', maker.redraw));
    }
    const fail = (message) => { errorBox.textContent = message; errorBox.hidden = false; };
    if (!offer) {
      form.poster.addEventListener('change', async () => {
        const files = Array.from(form.poster.files).slice(0, 3);
        if (!files.length) return;
        errorBox.hidden = true;
        const drop = $('#poster-drop', form);
        drop.style.opacity = '.6';
        try {
          prepared = [];
          for (const file of files) prepared.push(await preparePoster(file));
          images = prepared[0];
          $('img', drop)?.remove();
          $('.drop-count', drop)?.remove();
          drop.insertAdjacentHTML('afterbegin', `<img src="${images.poster}" alt="">${prepared.length > 1 ? `<b class="drop-count">1/${prepared.length}</b>` : ''}`);
        } catch (problem) { images = null; prepared = []; fail(errorText(problem)); }
        drop.style.opacity = '';
      });
    }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      if (!offer && !images) { fail(t('choosePosterFirst')); return; }
      const body = {
        title: form.title.value.trim(), discount_label: form.discount_label.value.trim(), details: form.details.value.trim(),
        coupon_code: form.coupon_code.value.trim() || null, order_url: form.order_url.value.trim() || null,
        video_url: form.video_url.value.trim() || null, festival: form.festival.value || null, ends_on: form.ends_on.value || null,
        tags: formTags(form),
        deal_type: form.deal_type.value || 'auto',
        discount_pct: form.discount_pct.value ? Number(form.discount_pct.value) : null,
        ...formRedeem(form),
        open_time: form.hours_mode.value === 'set' ? form.open_time.value || null : null,
        close_time: form.hours_mode.value === 'set' ? form.close_time.value || null : null,
        ...(offer ? {} : images),
      };
      if (body.tags.length > MAX_TAGS) { fail(t('tooManyTags', { n: MAX_TAGS })); return; }
      if (body.error) { fail(body.error); return; }
      const submit = $('button[type=submit]', form);
      if (!offer) {
        // New offer: publish now if a paid slot is free, otherwise show the preview and ask for payment.
        const draft = { shopId: shop.id, title: body.title, body, extras: prepared.slice(1), savedAt: Date.now() };
        const current = ownerShop(shop.id) || shop;
        const toReview = () => { form.hidden = true; $('.sheet', sheet).classList.add('wide'); openReview($('.sheet', sheet), current, draft, { onBack: () => { form.hidden = false; } }); };
        if (current.free_slots <= 0) { toReview(); return; }
        submit.disabled = true; submit.textContent = t('publishing');
        try {
          const extraFailed = await publishDraft(shop.id, draft, (text) => { submit.textContent = text; });
          sheet.closeSheet();
          toast(extraFailed ? `${t('extraImageFailed')} ${errorText(extraFailed)}` : t('liveNow'), Boolean(extraFailed));
        } catch (problem) {
          submit.disabled = false; submit.textContent = t('publish');
          if (problem.status === 402) toReview(); else fail(errorText(problem));
        }
        return;
      }
      submit.disabled = true; submit.textContent = offer ? t('saving') : t('publishing');
      try {
        let saved = await api(offer ? `/offers/owner/offers/${offer.id}` : `/offers/owner/shops/${shop.id}/offers`, { method: offer ? 'PUT' : 'POST', auth: true, body });
        let extraFailed = null;
        if (!offer && prepared.length > 1) {
          // The offer is already live; extra images are added to it (newest offer is listed first).
          submit.textContent = t('uploadingImages');
          const created = saved.offers[0];
          for (const extra of prepared.slice(1)) {
            try {
              saved = await api(`/offers/owner/offers/${created.id}/images`, { method: 'POST', auth: true, body: extra });
            } catch (problem) { extraFailed = problem; break; }
          }
        }
        sheet.closeSheet();
        replaceShop(saved);
        if (extraFailed) {
          state.offers = [];
          toast(`${t('extraImageFailed')} ${errorText(extraFailed)}`, true);
          return;
        }
        state.offers = [];
        toast(t('saved'));
      } catch (problem) {
        fail(errorText(problem));
        submit.disabled = false; submit.textContent = offer ? t('save') : t('publish');
      }
    });
  }
  async function ownerAction(request) {
    try { replaceShop(await request()); state.offers = []; } catch (problem) { toast(errorText(problem), true); }
  }
  async function addOfferImages(offerId, files) {
    toast(t('uploadingImages'));
    for (const file of files) {
      try {
        replaceShop(await api(`/offers/owner/offers/${offerId}/images`, { method: 'POST', auth: true, body: await preparePoster(file) }));
      } catch (problem) { toast(errorText(problem), true); return; }
    }
    state.offers = [];
    toast(t('saved'));
  }
  // Menu text must stay readable: try a wide image first, then smaller ones until it fits the size limit.
  async function menuBlob(drawable) {
    const limit = state.config.max_menu_image_kb * 1000 - 10_000;
    for (const width of [1600, 1300, 1000]) {
      try { return await encode(scaledCanvas(drawable, width), 'image/webp', limit); } catch (_) { /* Try a smaller width. */ }
    }
    throw new Error(t('imageTooBig'));
  }
  const menuPhotosLeft = (shopId) => state.config.max_menu_images - (ownerShop(shopId)?.menu || []).filter((page) => page.kind === 'image').length;
  const addMenuPhoto = async (shopId, blob) => replaceShop(await api(`/offers/owner/shops/${shopId}/menu`, { method: 'POST', auth: true, body: { image: await dataUrl(blob) } }));
  async function uploadMenuImages(shopId, files) {
    const left = menuPhotosLeft(shopId);
    if (left <= 0) { toast(t('menuFull', { m: state.config.max_menu_images }), true); return; }
    const chosen = files.slice(0, left);
    for (const [index, file] of chosen.entries()) {
      try {
        if (chosen.length > 1) toast(t('menuPhotoMany', { n: index + 1, c: chosen.length }), false, 60_000);
        await addMenuPhoto(shopId, await menuBlob(await loadImage(file)));
      } catch (problem) { toast(errorText(problem), true); return; }
    }
    toast(t('saved'));
  }

  // PDF.js (Mozilla) is loaded only when a big PDF menu has to be turned into page photos.
  const PDFJS_URL = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/';
  let pdfjsLoading = null;
  function loadPdfJs() {
    pdfjsLoading ||= import(`${PDFJS_URL}pdf.min.mjs`).then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = `${PDFJS_URL}pdf.worker.min.mjs`;
      return lib;
    }).catch((problem) => { pdfjsLoading = null; throw problem; });
    return pdfjsLoading;
  }
  const PDFLIB_URL = 'https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.esm.min.js';
  let pdfLibLoading = null;
  function loadPdfLib() {
    pdfLibLoading ||= import(PDFLIB_URL).catch((problem) => { pdfLibLoading = null; throw problem; });
    return pdfLibLoading;
  }
  async function renderPdfPage(pdf, number) {
    const page = await pdf.getPage(number);
    const base = page.getViewport({ scale: 1 });
    const viewport = page.getViewport({ scale: Math.min(1600 / base.width, 2600 / base.height, 4) });
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    await page.render({ canvasContext: ctx, viewport }).promise;
    page.cleanup();
    return { canvas, width: base.width, height: base.height };
  }
  // One PDF under the server limit: each ticked page becomes a JPEG sized to its share of the limit.
  const PDF_MAX_PAGES = 12;
  async function buildSmallPdf(pdf, numbers, onStep) {
    const limit = state.config.max_menu_pdf_kb * 1000;
    const perPage = Math.floor((limit - 30_000) / numbers.length);
    const { PDFDocument } = await loadPdfLib();
    const out = await PDFDocument.create();
    for (const [index, number] of numbers.entries()) {
      onStep(index + 1, numbers.length);
      const { canvas, width, height } = await renderPdfPage(pdf, number);
      let jpeg = null;
      for (const size of [1600, 1300, 1100, 900, 750]) {
        try { jpeg = await encode(scaledCanvas(canvas, size), 'image/jpeg', perPage); break; } catch (_) { /* Try a smaller width. */ }
      }
      canvas.width = 0; canvas.height = 0;
      if (!jpeg) throw new Error(t('pdfTooManyPages'));
      const image = await out.embedJpg(new Uint8Array(await jpeg.arrayBuffer()));
      out.addPage([width, height]).drawImage(image, { x: 0, y: 0, width, height });
    }
    const bytes = await out.save({ useObjectStreams: true });
    if (bytes.length > limit) throw new Error(t('pdfTooManyPages'));
    return new Blob([bytes], { type: 'application/pdf' });
  }
  const sizeText = (bytes) => (bytes >= 1_000_000 ? `${(bytes / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1000))} KB`);
  const PDF_PREVIEW_PAGES = 30;
  // Big PDF: every page is turned into a compressed photo first, then the owner ticks which pages to add.
  async function uploadPdfAsPhotos(shopId, file) {
    const max = state.config.max_menu_images;
    const left = menuPhotosLeft(shopId);
    if (file.size > 100_000_000) { toast(t('pdfTooBig'), true); return; }
    const hasPdf = (ownerShop(shopId)?.menu || []).some((page) => page.kind === 'pdf');
    let mode = left > 0 ? 'photos' : 'pdf';
    const sheet = openSheet(`<h2>${esc(t('pdfPickTitle'))}</h2>
      <p class="pdf-file">📄 ${esc(file.name)} · ${esc(sizeText(file.size))}</p>
      <div class="pdf-mode" role="radiogroup" aria-label="${esc(t('pdfSaveAs'))}">
        <label><input type="radio" name="pdf-mode" value="photos" ${mode === 'photos' ? 'checked' : 'disabled'}><span><strong>${esc(t('pdfModePhotos'))}</strong>
          <small>${esc(left > 0 ? t('pdfModePhotosHelp', { l: left }) : t('menuFull', { m: max }))}</small></span></label>
        <label><input type="radio" name="pdf-mode" value="pdf" ${mode === 'pdf' ? 'checked' : ''}><span><strong>${esc(t('pdfModeOne', { k: state.config.max_menu_pdf_kb >= 1000 ? `${state.config.max_menu_pdf_kb / 1000} MB` : `${state.config.max_menu_pdf_kb} KB` }))}</strong>
          <small>${esc(t('pdfModeOneHelp', { p: PDF_MAX_PAGES }))}${hasPdf ? ` ${esc(t('pdfReplaces'))}` : ''}</small></span></label>
      </div>
      <p class="pdf-status" role="status">${esc(t('pdfReading'))}</p>
      <div class="pdf-pages"></div>
      <p class="pdf-summary nums"></p><p class="error" hidden></p>
      <div class="actions"><button class="pill-btn" type="button" data-close>${esc(t('cancel'))}</button>
        <button class="pill-btn glow" type="button" data-pdf-save disabled>${esc(t('pdfSave', { n: 0 }))}</button></div>`, { onClose: () => { closed = true; cleanup(); } });
    $('.sheet', sheet).classList.add('wide');
    const status = $('.pdf-status', sheet);
    const grid = $('.pdf-pages', sheet);
    const summary = $('.pdf-summary', sheet);
    const save = $('[data-pdf-save]', sheet);
    const errorBox = $('.error', sheet);
    const pages = [];
    const urls = [];
    let closed = false;
    let ready = false;
    let pdf = null;
    const cleanup = () => { urls.forEach((url) => URL.revokeObjectURL(url)); pdf?.destroy(); pdf = null; };
    const chosen = () => pages.filter((page) => page.on);
    const limit = () => (mode === 'photos' ? left : PDF_MAX_PAGES);
    const refresh = () => {
      const picked = chosen();
      const full = picked.length >= limit();
      $$('[data-pdf-page]', grid).forEach((box) => {
        const page = pages[Number(box.dataset.pdfPage)];
        box.classList.toggle('on', page.on);
        box.classList.toggle('off', !page.on && full);
        $('input', box).checked = page.on;
        $('input', box).disabled = !page.on && full;
      });
      summary.textContent = mode === 'photos'
        ? t('pdfSummary', { n: picked.length, c: pages.length, from: sizeText(file.size), to: sizeText(picked.reduce((sum, page) => sum + page.blob.size, 0)), l: left })
        : t('pdfSummaryOne', { n: picked.length, c: pages.length, from: sizeText(file.size), k: sizeText(state.config.max_menu_pdf_kb * 1000) });
      save.textContent = t(mode === 'photos' ? 'pdfSave' : 'pdfSaveOne', { n: picked.length });
      save.disabled = !ready || !picked.length;
    };
    $('.pdf-mode', sheet).addEventListener('change', (event) => {
      mode = event.target.value;
      // Photos allow fewer pages than one PDF: untick the extra pages from the end.
      chosen().slice(limit()).forEach((page) => { page.on = false; });
      refresh();
    });
    grid.addEventListener('change', (event) => {
      const box = event.target.closest('[data-pdf-page]');
      if (!box) return;
      pages[Number(box.dataset.pdfPage)].on = event.target.checked;
      refresh();
    });
    try {
      try {
        const lib = await loadPdfJs();
        pdf = await lib.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
      } catch (_) { throw new Error(t('pdfFailed')); }
      const total = Math.min(pdf.numPages, PDF_PREVIEW_PAGES);
      for (let number = 1; number <= total && !closed; number += 1) {
        status.textContent = t('pdfPage', { n: number, c: total });
        const { canvas } = await renderPdfPage(pdf, number);
        const blob = await menuBlob(canvas);
        canvas.width = 0; canvas.height = 0;
        if (closed) return;
        const url = URL.createObjectURL(blob);
        urls.push(url);
        const index = pages.length;
        pages.push({ number, blob, on: chosen().length < limit() });
        grid.insertAdjacentHTML('beforeend', `<label class="pdf-page" data-pdf-page="${index}"><img src="${url}" alt="${esc(t('pdfPageLabel', { n: number }))}">
          <span><input type="checkbox"> ${esc(t('pdfPageLabel', { n: number }))} · ${esc(sizeText(blob.size))}</span></label>`);
        refresh();
      }
      if (closed) return;
      ready = true;
      status.textContent = pdf.numPages > total ? t('pdfMany', { c: pdf.numPages, s: total }) : t('pdfPickHelp');
      refresh();
    } catch (problem) {
      if (closed) return;
      status.textContent = '';
      errorBox.textContent = errorText(problem); errorBox.hidden = false;
      ready = pages.length > 0;
      refresh();
    }
    save.addEventListener('click', async () => {
      const picked = chosen();
      save.disabled = true; errorBox.hidden = true;
      if (mode === 'pdf') {
        try {
          const small = await buildSmallPdf(pdf, picked.map((page) => page.number), (n, c) => { save.textContent = t('pdfMaking', { n, c }); });
          save.textContent = t('pdfSavingOne');
          replaceShop(await api(`/offers/owner/shops/${shopId}/menu/pdf`, { method: 'POST', auth: true, raw: small, contentType: 'application/pdf' }));
          sheet.closeSheet();
          toast(t('pdfOneDone', { from: sizeText(file.size), to: sizeText(small.size) }), false, 6000);
        } catch (problem) { errorBox.textContent = errorText(problem); errorBox.hidden = false; refresh(); }
        return;
      }
      for (const [index, page] of picked.entries()) {
        save.textContent = t('pdfSaving', { n: index + 1, c: picked.length });
        try { await addMenuPhoto(shopId, page.blob); } catch (problem) {
          if (!index) { errorBox.textContent = errorText(problem); errorBox.hidden = false; refresh(); return; }
          sheet.closeSheet();
          toast(`${t('pdfSavedSome', { n: index })} ${errorText(problem)}`, true, 6000);
          return;
        }
      }
      sheet.closeSheet();
      toast(t('pdfDone', { n: picked.length }), false, 5000);
    });
  }
  async function uploadMenuPdf(shopId, file) {
    if (file.size > state.config.max_menu_pdf_kb * 1000) { await uploadPdfAsPhotos(shopId, file); return; }
    try {
      replaceShop(await api(`/offers/owner/shops/${shopId}/menu/pdf`, { method: 'POST', auth: true, raw: file, contentType: 'application/pdf' }));
      toast(t('saved'));
    } catch (problem) { toast(errorText(problem), true); }
  }

  // ---------- poster maker (built-in canvas poster + ChatGPT / Gemini prompt) ----------
  const POSTER_THEMES = {
    festive: { label: 'Festive red', bg: ['#5c0016', '#b3002d', '#ff4d1f'], glow: '#ffcf4a', burst: '#ffd84a', burstText: '#7a0019', text: '#ffffff', sub: '#ffe6b3', words: 'festive deep red, crimson and gold' },
    fresh: { label: 'Fresh green', bg: ['#00261d', '#05634d', '#13a97f'], glow: '#b8ffe4', burst: '#ffe45c', burstText: '#00392b', text: '#ffffff', sub: '#d6fff0', words: 'fresh emerald green with bright yellow accents' },
    royal: { label: 'Royal purple', bg: ['#12062b', '#3d168c', '#8e35f0'], glow: '#e7c6ff', burst: '#ffcf3f', burstText: '#2a0b63', text: '#ffffff', sub: '#eadcff', words: 'royal purple and gold, premium' },
    neon: { label: 'Night neon', bg: ['#03040c', '#0c1733', '#13365a'], glow: '#21f3c7', burst: '#ff2e88', burstText: '#ffffff', text: '#ffffff', sub: '#bdf7ff', words: 'dark night background with glowing neon pink and cyan' },
    sunset: { label: 'Sunset orange', bg: ['#3d0b00', '#b83a07', '#ff9a1f'], glow: '#fff0a8', burst: '#ffffff', burstText: '#b83a07', text: '#ffffff', sub: '#fff1d6', words: 'warm sunset orange and white' },
    ocean: { label: 'Ocean blue', bg: ['#021633', '#0a4596', '#18a0e6'], glow: '#bfe9ff', burst: '#ffe066', burstText: '#02204a', text: '#ffffff', sub: '#dff3ff', words: 'cool ocean blue with sunny yellow accents' },
  };
  const POSTER_ICONS = ['🔥', '🎁', '⭐', '🎉', '🛍️', '🍛', '🍰', '🍕', '☕', '🛒', '👗', '👟', '💍', '📱', '📺', '🏠', '💇', '💊', '📚', '🚗', '🔧', '🪔', '🎄', '🌾'];
  const AI_STYLES = { photo: 'realistic product photography', illustration: 'bright illustrated poster art', minimal: 'clean minimal modern design' };
  const AI_LANGS = { en: 'English', ta: 'Tamil', both: 'Tamil and English' };

  function posterMakerHtml(withText, extra = {}) {
    const textField = (name, label, attrs = '') => `<div class="field"><label>${esc(t(label))}<input name="mk_${name}" ${attrs}></label></div>`;
    const shopFields = extra.shopFields ? `<fieldset class="maker-shop"><legend>🏪 ${esc(t('yourShop'))}</legend>
        <div class="row2">${textField('shop', 'shopNameLabel', 'maxlength="60" autocomplete="organization"')}
          <div class="field"><label>${esc(t('shopCatLabel'))}<select name="mk_cat">${CATEGORIES.map((key) => `<option value="${key}">${esc(t(`cat_${key}`))}</option>`).join('')}</select></label></div></div>
        <div class="row2">${textField('phone', 'shopPhoneLabel', 'type="tel" inputmode="tel" maxlength="14"')}${textField('area', 'shopAreaLabel', 'maxlength="60"')}</div></fieldset>` : '';
    return `<div class="maker">
      <div class="maker-tabs" role="tablist"><button type="button" data-tab="make" aria-pressed="true">${esc(t('makeHere'))}</button><button type="button" data-tab="ai" aria-pressed="false">${esc(t('makeAi'))}</button></div>
      ${shopFields}
      ${withText ? `<div class="maker-text">${textField('discount', 'makerTextDiscount', 'maxlength="24" placeholder="50% OFF"')}${textField('title', 'makerTextTitle', 'maxlength="80"')}
        ${textField('details', 'makerTextDetails', 'maxlength="160"')}<div class="row2">${textField('coupon', 'makerTextCoupon', 'maxlength="24"')}${textField('ends', 'makerTextEnds', 'type="date"')}</div></div>` : ''}
      <div class="maker-pane" data-pane="make">
        <p class="nums">${esc(t('makerHelp'))}</p>
        <div class="maker-grid">
          <canvas class="maker-canvas" width="1080" height="1350" aria-label="${esc(t('makerTitle'))}"></canvas>
          <div>
            <div class="field"><span>${esc(t('makerTheme'))}</span><div class="swatches">${Object.entries(POSTER_THEMES).map(([key, theme], index) => `<button type="button" class="swatch${index ? '' : ' on'}" data-theme="${key}" title="${esc(theme.label)}" aria-label="${esc(theme.label)}" style="background:linear-gradient(135deg,${theme.bg[1]},${theme.bg[2]})"></button>`).join('')}</div></div>
            <div class="field"><span>${esc(t('makerIcon'))}</span><div class="icons">${POSTER_ICONS.map((icon, index) => `<button type="button" class="icon-pick${index ? '' : ' on'}" data-icon="${icon}">${icon}</button>`).join('')}</div></div>
            <div class="field"><label>${esc(t('makerPhoto'))}<input type="file" accept="image/*" data-maker-photo></label></div>
            <label class="check"><input type="checkbox" data-maker-phone checked> ${esc(t('makerPhone'))}</label>
            <div class="actions">${withText ? '' : `<button type="button" class="pill-btn glow" data-maker-use>${esc(t('useThisPoster'))}</button>`}
              ${extra.publish ? `<button type="button" class="pill-btn glow" data-maker-publish>${esc(extra.publishLabel || t('publishThis'))}</button>` : ''}
              <button type="button" class="pill-btn" data-maker-download>${esc(t('downloadPoster'))}</button></div>
          </div>
        </div>
      </div>
      <div class="maker-pane" data-pane="ai" hidden>
        <h3>${esc(t('aiTitle'))}</h3><p class="nums">${esc(t('aiHelp'))}</p>
        <div class="row2"><div class="field"><label>${esc(t('aiStyle'))}<select data-ai-style>${Object.entries(AI_STYLES).map(([key, value]) => `<option value="${key}">${esc(value[0].toUpperCase() + value.slice(1))}</option>`).join('')}</select></label></div>
          <div class="field"><label>${esc(t('aiLanguage'))}<select data-ai-lang>${Object.entries(AI_LANGS).map(([key, value]) => `<option value="${key}">${esc(value)}</option>`).join('')}</select></label></div></div>
        <textarea class="prompt-box" readonly rows="9" data-ai-prompt></textarea>
        <div class="actions"><button type="button" class="pill-btn glow" data-ai-copy>${esc(t('copyPrompt'))}</button>
          <a class="pill-btn ai-link chatgpt" href="https://chatgpt.com/" target="_blank" rel="noopener" data-ai-open>${esc(t('openChatgpt'))}</a>
          <a class="pill-btn ai-link gemini" href="https://gemini.google.com/app" target="_blank" rel="noopener" data-ai-open>${esc(t('openGemini'))}</a></div>
        <ol class="ai-steps">${[['📋', 'step1'], ['🤖', 'step2'], ['✍️', 'step3'], ['⬇️', 'step4'], ['📷', 'step5']].map(([icon, key], index) => `<li><span class="step-art" aria-hidden="true">${icon}<b>${index + 1}</b></span><span>${esc(t(key))}</span></li>`).join('')}</ol>
        <p class="nums">${esc(t('aiTip'))}</p>
      </div>
    </div>`;
  }

  // Values shown on the poster / in the prompt: from the offer form (inline) or the maker's own fields (stand-alone).
  function makerValues(root, shop, readText) {
    const own = (name) => root.querySelector(`[name="mk_${name}"]`)?.value || '';
    const text = readText ? readText() : { title: own('title'), discount: own('discount'), details: own('details'), coupon: own('coupon'), endsOn: own('ends'), festival: '' };
    const ends = text.endsOn ? new Date(`${text.endsOn}T12:00:00`) : new Date(Date.now() + (state.config?.default_days || 15) * 86_400_000);
    return {
      shop: shop.name, area: [shop.area, shop.district].filter(Boolean).join(', '), phone: shop.whatsapp || shop.phone, category: t(`cat_${shop.category}`),
      title: (text.title || '').trim(), discount: (text.discount || '').trim(), details: (text.details || '').trim(), coupon: (text.coupon || '').trim().toUpperCase(),
      festival: text.festival ? t(`fest_${text.festival}`) : '', till: ends.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }),
    };
  }

  function fitFont(ctx, text, maxWidth, maxSize, minSize, weight = 900) {
    let size = maxSize;
    for (; size > minSize; size -= 4) {
      ctx.font = `${weight} ${size}px Outfit, system-ui, sans-serif`;
      if (ctx.measureText(text).width <= maxWidth) break;
    }
    return size;
  }
  function wrapText(ctx, text, maxWidth, maxLines) {
    const words = text.split(/\s+/).filter(Boolean);
    const lines = [];
    let line = '';
    for (const word of words) {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width <= maxWidth || !line) line = next;
      else { lines.push(line); line = word; }
      if (lines.length === maxLines) break;
    }
    if (line && lines.length < maxLines) lines.push(line);
    if (lines.length === maxLines && words.join(' ') !== lines.join(' ')) lines[maxLines - 1] = `${lines[maxLines - 1].replace(/\s*\S*$/, '')}…`;
    return lines;
  }
  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function starPath(ctx, cx, cy, points, outer, inner, rotation = 0) {
    ctx.beginPath();
    for (let i = 0; i < points * 2; i += 1) {
      const radius = i % 2 ? inner : outer;
      const angle = rotation + (Math.PI * i) / points;
      ctx.lineTo(cx + radius * Math.cos(angle), cy + radius * Math.sin(angle));
    }
    ctx.closePath();
  }
  const EMOJI_FONT = '"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';

  function drawPoster(canvas, v, theme, icon, photo, showPhone) {
    const ctx = canvas.getContext('2d');
    const W = 1080, H = 1350;
    ctx.clearRect(0, 0, W, H);
    // Background, glow and light rays
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, theme.bg[0]); bg.addColorStop(0.55, theme.bg[1]); bg.addColorStop(1, theme.bg[2]);
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const glow = ctx.createRadialGradient(W / 2, 430, 40, W / 2, 430, 760);
    glow.addColorStop(0, `${theme.glow}66`); glow.addColorStop(1, `${theme.glow}00`);
    ctx.fillStyle = glow; ctx.fillRect(0, 0, W, H);
    ctx.save(); ctx.translate(W / 2, 470); ctx.globalAlpha = 0.07; ctx.fillStyle = '#ffffff';
    for (let i = 0; i < 18; i += 1) { ctx.rotate((Math.PI * 2) / 18); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-60, -1100); ctx.lineTo(60, -1100); ctx.closePath(); ctx.fill(); }
    ctx.restore();
    // Confetti sparkles (same layout every time for the same text)
    let seed = [...(v.title + v.discount)].reduce((sum, ch) => (sum * 31 + ch.charCodeAt(0)) % 2147483647, 7);
    const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    for (let i = 0; i < 46; i += 1) {
      ctx.globalAlpha = 0.25 + rand() * 0.45;
      ctx.fillStyle = [theme.burst, theme.glow, '#ffffff'][i % 3];
      const x = rand() * W, y = rand() * 1180, s = 4 + rand() * 10;
      if (i % 4 === 0) { starPath(ctx, x, y, 4, s * 1.8, s * 0.5); ctx.fill(); } else { ctx.beginPath(); ctx.arc(x, y, s / 2, 0, Math.PI * 2); ctx.fill(); }
    }
    ctx.globalAlpha = 1;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    // Shop name pill
    const shopSize = fitFont(ctx, v.shop, 820, 50, 28, 800);
    const shopWidth = Math.min(ctx.measureText(v.shop).width + 90, 960);
    ctx.fillStyle = 'rgba(255,255,255,.16)'; roundRect(ctx, (W - shopWidth) / 2, 52, shopWidth, 86, 43); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = theme.text; ctx.font = `800 ${shopSize}px Outfit, system-ui, sans-serif`; ctx.fillText(v.shop, W / 2, 96);
    if (v.festival) { ctx.fillStyle = theme.sub; ctx.font = '700 30px Outfit, system-ui, sans-serif'; ctx.fillText(`🎉 ${v.festival} special`, W / 2, 168); }
    // Hero: product photo, or a big burst with the discount and an icon
    const discount = (v.discount || t('specialOffer')).toUpperCase();
    const drawBurst = (cx, cy, outer) => {
      ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 14;
      ctx.fillStyle = theme.burst; starPath(ctx, cx, cy, 22, outer, outer * 0.86, -0.2); ctx.fill(); ctx.restore();
      ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = 6; starPath(ctx, cx, cy, 22, outer - 22, outer * 0.86 - 22, -0.2); ctx.stroke();
      ctx.save(); ctx.translate(cx, cy); ctx.rotate(-0.08); ctx.fillStyle = theme.burstText;
      const words = discount.split(' ');
      const lines = words.length > 1 && fitFont(ctx, discount, outer * 1.45, outer * 0.62, 30) < outer * 0.42
        ? [words.slice(0, Math.ceil(words.length / 2)).join(' '), words.slice(Math.ceil(words.length / 2)).join(' ')] : [discount];
      const size = Math.min(...lines.map((line) => fitFont(ctx, line, outer * 1.42, lines.length > 1 ? outer * 0.5 : outer * 0.62, 28)));
      ctx.font = `900 ${size}px Outfit, system-ui, sans-serif`;
      lines.forEach((line, i) => ctx.fillText(line, 0, (i - (lines.length - 1) / 2) * size * 1.02));
      ctx.restore();
    };
    let textTop;
    if (photo) {
      const box = { x: 190, y: 220, w: 700, h: 640 };
      ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = 50; ctx.shadowOffsetY = 20;
      ctx.fillStyle = '#ffffff'; roundRect(ctx, box.x - 12, box.y - 12, box.w + 24, box.h + 24, 48); ctx.fill(); ctx.restore();
      ctx.save(); roundRect(ctx, box.x, box.y, box.w, box.h, 38); ctx.clip();
      const pw = photo.width || photo.naturalWidth, ph = photo.height || photo.naturalHeight;
      const scale = Math.max(box.w / pw, box.h / ph);
      ctx.drawImage(photo, box.x + (box.w - pw * scale) / 2, box.y + (box.h - ph * scale) / 2, pw * scale, ph * scale);
      ctx.restore();
      drawBurst(860, 300, 175);
      textTop = 935;
    } else {
      drawBurst(W / 2, 520, 300);
      ctx.save(); ctx.translate(250, 760); ctx.rotate(-0.18); ctx.font = `170px ${EMOJI_FONT}`; ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 24;
      ctx.fillText(icon, 0, 0); ctx.restore();
      ctx.save(); ctx.translate(845, 300); ctx.rotate(0.2); ctx.globalAlpha = 0.9; ctx.font = `96px ${EMOJI_FONT}`; ctx.fillText(icon, 0, 0); ctx.restore();
      textTop = 905;
    }
    // Title and details
    ctx.fillStyle = theme.text;
    const title = v.title || t('yourOffer');
    const titleSize = fitFont(ctx, title, 960, 78, 46);
    ctx.font = `900 ${titleSize}px Outfit, system-ui, sans-serif`;
    const titleLines = wrapText(ctx, title, 960, 2);
    ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 14;
    titleLines.forEach((line, i) => ctx.fillText(line, W / 2, textTop + i * titleSize * 1.08)); ctx.restore();
    let y = textTop + titleLines.length * titleSize * 1.08 + 18;
    if (v.details) {
      ctx.fillStyle = theme.sub; ctx.font = '600 38px Outfit, system-ui, sans-serif';
      wrapText(ctx, v.details, 940, v.coupon ? 2 : 3).forEach((line, i) => ctx.fillText(line, W / 2, y + i * 48));
      y += (v.coupon ? 2 : 3) * 48;
    }
    if (v.coupon) {
      ctx.font = '800 40px Outfit, system-ui, sans-serif';
      const label = `USE CODE: ${v.coupon}`;
      const width = ctx.measureText(label).width + 70;
      ctx.setLineDash([14, 10]); ctx.strokeStyle = theme.burst; ctx.lineWidth = 5;
      roundRect(ctx, (W - width) / 2, Math.min(y, 1120) - 34, width, 68, 18); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = theme.burst; ctx.fillText(label, W / 2, Math.min(y, 1120));
    }
    // Footer bar: valid till, phone, area
    const footer = ctx.createLinearGradient(0, 1195, 0, H);
    footer.addColorStop(0, 'rgba(0,0,0,0)'); footer.addColorStop(1, 'rgba(0,0,0,.55)');
    ctx.fillStyle = footer; ctx.fillRect(0, 1180, W, 170);
    ctx.fillStyle = theme.burst; roundRect(ctx, 50, 1218, 980, 6, 3); ctx.fill();
    ctx.fillStyle = theme.text; ctx.font = '800 40px Outfit, system-ui, sans-serif';
    ctx.textAlign = 'left'; ctx.fillText(`⏳ Till ${v.till}`, 60, 1280);
    if (showPhone && v.phone) { ctx.textAlign = 'right'; ctx.fillText(`📞 ${v.phone.replace(/(\d{5})(\d{5})/, '$1 $2')}`, W - 60, 1280); }
    if (v.area) { ctx.textAlign = 'center'; ctx.fillStyle = theme.sub; ctx.font = '600 28px Outfit, system-ui, sans-serif'; ctx.fillText(`📍 ${v.area}`, W / 2, 1328); }
    ctx.textAlign = 'center';
  }

  function aiPrompt(v, theme, style, lang) {
    const lines = [
      'Create an image: a vertical 4:5 portrait (1080×1350) promotional offer poster for a local shop in India.',
      `Shop name (top, clearly readable): "${v.shop}"${v.area ? ` — ${v.area}` : ''}.`,
      `Main headline, the biggest text on the poster: "${(v.discount || 'SPECIAL OFFER').toUpperCase()}".`,
      `Offer: "${v.title || 'Special offer'}".${v.details ? ` Details: "${v.details}".` : ''}`,
      v.coupon ? `Coupon code box: "USE CODE: ${v.coupon}".` : '',
      `Footer: "Valid till ${v.till}"${v.phone ? ` and phone "${v.phone}"` : ''}.`,
      v.festival ? `Theme: ${v.festival} festival celebration.` : '',
      `Look: ${AI_STYLES[style]}, ${theme.words}, eye-catching sale design with a bold burst/sticker behind the headline, ${v.category} products shown attractively, high contrast, professional Indian retail ad style.`,
      `Write all poster text in ${AI_LANGS[lang]}. Use exactly the text above, spelled correctly; do not add any other words, logos or fake prices. Keep text away from the edges.`,
    ];
    return lines.filter(Boolean).join('\n');
  }

  function wirePosterMaker(root, shop, { readText = null, onUse = null, onPublish = null, requireLogin = false, persistKey = null } = {}) {
    const canvas = $('.maker-canvas', root);
    let theme = 'festive', icon = POSTER_ICONS[0], photo = null, photoData = null, fontsReady = false;
    // Keeps the design (text, style, photo) across a Google sign-in redirect.
    const persist = () => {
      if (!persistKey) return;
      const fields = {};
      $$('[name^="mk_"]', root).forEach((input) => { fields[input.name] = input.value; });
      const data = { fields, theme, icon, photoData, phone: $('[data-maker-phone]', root).checked, style: $('[data-ai-style]', root).value, lang: $('[data-ai-lang]', root).value };
      try { sessionStorage.setItem(persistKey, JSON.stringify(data)); } catch (_) {
        try { sessionStorage.setItem(persistKey, JSON.stringify({ ...data, photoData: null })); } catch (__) { /* Not saved. */ }
      }
    };
    const restore = async () => {
      let data = null;
      try { data = JSON.parse(sessionStorage.getItem(persistKey) || 'null'); } catch (_) { data = null; }
      if (!data) return false;
      Object.entries(data.fields || {}).forEach(([name, value]) => { const input = root.querySelector(`[name="${CSS.escape(name)}"]`); if (input) input.value = value; });
      if (POSTER_THEMES[data.theme]) theme = data.theme;
      if (POSTER_ICONS.includes(data.icon)) icon = data.icon;
      $$('[data-theme]', root).forEach((item) => item.classList.toggle('on', item.dataset.theme === theme));
      $$('[data-icon]', root).forEach((item) => item.classList.toggle('on', item.dataset.icon === icon));
      $('[data-maker-phone]', root).checked = data.phone !== false;
      if (data.style) $('[data-ai-style]', root).value = data.style;
      if (data.lang) $('[data-ai-lang]', root).value = data.lang;
      if (data.photoData) {
        photoData = data.photoData;
        photo = await new Promise((resolve) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = () => resolve(null); img.src = data.photoData; });
      }
      return true;
    };
    const redraw = debounce(async () => {
      if (!fontsReady) {
        try { await Promise.all([document.fonts.load('900 80px Outfit'), document.fonts.load('600 38px Outfit')]); } catch (_) { /* Fallback font is fine. */ }
        fontsReady = true;
      }
      const values = makerValues(root, shop, readText);
      drawPoster(canvas, values, POSTER_THEMES[theme], icon, photo, $('[data-maker-phone]', root).checked);
      $('[data-ai-prompt]', root).value = aiPrompt(values, POSTER_THEMES[theme], $('[data-ai-style]', root).value, $('[data-ai-lang]', root).value);
      persist();
    }, 120);
    const show = (tab) => {
      $$('.maker-tabs button', root).forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.tab === tab)));
      $$('.maker-pane', root).forEach((pane) => { pane.hidden = pane.dataset.pane !== tab; });
      redraw();
    };
    $$('.maker-tabs button', root).forEach((button) => button.addEventListener('click', () => show(button.dataset.tab)));
    $$('[data-theme]', root).forEach((button) => button.addEventListener('click', () => {
      theme = button.dataset.theme;
      $$('[data-theme]', root).forEach((item) => item.classList.toggle('on', item === button));
      redraw();
    }));
    $$('[data-icon]', root).forEach((button) => button.addEventListener('click', () => {
      icon = button.dataset.icon;
      $$('[data-icon]', root).forEach((item) => item.classList.toggle('on', item === button));
      redraw();
    }));
    $('[data-maker-photo]', root).addEventListener('change', async (event) => {
      const file = event.target.files[0];
      photo = file ? await loadImage(file).catch(() => null) : null;
      // A small copy is kept so the photo survives a sign-in redirect.
      photoData = null;
      if (photo && persistKey) {
        try { photoData = (await encode(scaledCanvas(photo, 900), 'image/jpeg', 400_000).then(dataUrl)); } catch (_) { photoData = null; }
      }
      redraw();
    });
    $('[data-maker-phone]', root).addEventListener('change', redraw);
    $$('[data-ai-style], [data-ai-lang]', root).forEach((select) => select.addEventListener('change', redraw));
    $$('[name^="mk_"]', root).forEach((input) => { input.addEventListener('input', redraw); input.addEventListener('change', redraw); });
    const blob = () => new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
    $('[data-maker-use]', root)?.addEventListener('click', async (event) => {
      const button = event.currentTarget;
      if (!onUse) return;
      button.disabled = true;
      try { await onUse(canvas); } catch (problem) { toast(errorText(problem), true); }
      button.disabled = false;
    });
    $('[data-maker-publish]', root)?.addEventListener('click', async (event) => {
      const button = event.currentTarget;
      if (!state.session) { persist(); askLogin('signInOwner'); return; }
      button.disabled = true;
      try { await onPublish?.(canvas, makerValues(root, shop, readText)); } catch (problem) { toast(errorText(problem), true); }
      button.disabled = false;
    });
    $('[data-maker-download]', root).addEventListener('click', async () => {
      if (requireLogin && !state.session) { persist(); askLogin('signInDownload'); return; }
      const made = await blob();
      if (!made) return;
      const link = document.createElement('a');
      link.href = URL.createObjectURL(made);
      link.download = `${shop.slug || 'offer'}-poster.png`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 2000);
    });
    const copy = async () => {
      const text = $('[data-ai-prompt]', root).value;
      try { await navigator.clipboard.writeText(text); } catch (_) {
        const box = $('[data-ai-prompt]', root); box.select();
        try { document.execCommand('copy'); } catch (__) { /* The text stays selected for manual copy. */ }
      }
      toast(t('promptCopied'));
    };
    $('[data-ai-copy]', root).addEventListener('click', copy);
    // Opening ChatGPT / Gemini copies the prompt first, so the owner only has to paste.
    $$('[data-ai-open]', root).forEach((link) => link.addEventListener('click', copy));
    if (persistKey) restore().then((restored) => { redraw(); return restored; }); else redraw();
    return { show, redraw, restore };
  }

  const POSTER_DRAFT_KEY = 'oor-offers-poster-maker';
  // ---------- about / pricing / FAQ and contact ----------
  const CONTACT = { phone: '+916382595243', show: '63825 95243', wa: '916382595243', email: 'rightconnect.co@gmail.com' };
  const waLink = (text) => `https://wa.me/${CONTACT.wa}?text=${encodeURIComponent(text)}`;
  async function renderAbout() {
    const root = $('#view-about');
    let config = state.config;
    if (!config) { try { config = await loadConfig(); } catch (_) { config = null; } }
    const p = (paise, fallback) => (config ? rupees(paise) : fallback);
    const card = (ic, title, text) => `<div class="info-card"><span class="ic" aria-hidden="true">${ic}</span><strong>${esc(title)}</strong><p>${esc(text)}</p></div>`;
    const faq = [
      ['Is it free for customers?', 'Yes. Anyone can see offers, menus and shop details without signing in. Sign in with Google only to like or report an offer.'],
      ['How do I find offers near me?', 'Set your PIN code or area at the top. Offers from your area come first, then nearby towns. Use the tabs for Trending, Live now, New, Ending soon and Festival offers.'],
      ['How do I redeem an offer?', 'Visit the shop, show the offer on your phone, and use the coupon code if there is one. Each shop decides the terms; call or WhatsApp the shop from its page if you have a question.'],
      ['How does a shop join?', `Open Shop owners, sign in with Google and add your shop — it is free. Your first ${config?.free_publishes ?? 3} offers are free, then ₹${p(config?.pack_amount_paise, 99)} per offer for ${config?.pack_days ?? 30} days. No monthly fee and no auto-renewal.`],
      ['What is the table QR?', 'A QR card the shop prints for its tables and counter. Customers scan it to see the menu, send private feedback and enter the shop\'s lucky draw with their bill number and mobile.'],
      ['How does the lucky draw work?', 'The shop sets the prize and the last date. Customers enter by giving a rating, a short review, their bill number and mobile number — one entry per mobile. The shop picks one winner at random and calls them.'],
      ['Is my mobile number shared?', 'Only with the shop you gave it to, and only if you tick the consent box. The shop may contact you about its own offers and lucky draws. Ask the shop or us to remove it any time.'],
      ['I don\'t have a poster. What can I do?', 'Use the free poster maker, or copy our ready prompt into ChatGPT or Gemini. You can also WhatsApp us and we will help you set up your offer.'],
      ['How do refunds work?', 'Plans are one-time purchases for fixed days. If you are charged but the plan does not start, or charged twice, we refund it. See the Refunds & cancellations page for details.'],
    ];
    root.innerHTML = `<div class="info-page">
      <div class="info-hero"><h1>Your town's offers, in one place</h1>
        <p>RightOffers helps people find today's offers, menu cards and lucky draws from shops near them — and helps local shops get more customers without big ad budgets.</p>
        <div class="actions"><button class="pill-btn glow" type="button" data-goto="offers">🔥 See today's offers</button><button class="pill-btn" type="button" data-goto="business">🏪 Add your shop — free</button></div></div>
      <section class="info-sec" id="customers"><h2>For customers</h2><div class="info-cards">
        ${card('📍', 'Offers near you', 'Set your PIN code and see shops from your own area first.')}
        ${card('🟢', 'Live right now', 'See which offers are on now, crowded, ending soon or out of stock today.')}
        ${card('📋', 'Menus & contact', 'Menu cards, call, WhatsApp, directions and online order — all on the shop page.')}
        ${card('🎁', 'Lucky draws', 'Scan a shop\'s table QR, share feedback with your bill and win prizes.')}</div></section>
      <section class="info-sec" id="owners"><h2>For shop owners</h2><div class="info-cards">
        ${card('🎁', `First ${config?.free_publishes ?? 3} offers free`, 'See real views and calls before you pay anything.')}
        ${card('🎨', 'Free poster maker', 'Make a bright offer poster in a minute, or use our ChatGPT / Gemini prompt.')}
        ${card('📱', 'Table QR card', 'Printable QR for menu, private feedback, lucky draws and a customer list.')}
        ${card('📊', 'Results you can see', 'Views, likes, calls, WhatsApp clicks and directions for every offer.')}</div></section>
      <section class="info-sec" id="how"><h2>How the table QR works</h2><div class="steps-row">
        <div>The shop prints its table QR card from the Shop owners tab.</div>
        <div>Customers scan it: the menu opens, no app or login needed.</div>
        <div>They rate &amp; review — add bill number and mobile to join the lucky draw.</div>
        <div>The owner reads feedback, picks a random winner and shares new offers.</div></div></section>
      <section class="info-sec" id="pricing"><h2>Simple pricing — no monthly fee</h2><div class="price-grid">
        <div class="price-card best"><span class="tag">Start here</span><h3>🎁 Free start</h3><div class="amt">₹0</div><div class="per">first ${config?.free_publishes ?? 3} offers · ${config?.free_days ?? 15} days each</div>
          <ul><li>Shop page with call, WhatsApp, directions</li><li>Free menu card</li><li>Free poster maker</li><li>Results card with views &amp; calls</li></ul></div>
        <div class="price-card"><h3>🖼️ Offer pack</h3><div class="amt">₹${p(config?.pack_amount_paise, 99)}</div><div class="per">${config?.pack_days ?? 30} days · one-time</div>
          <ul><li>1 offer card with up to 3 swipe images</li><li>${config?.pack_videos ?? 3} offer videos</li><li>Share links with WhatsApp preview</li><li>Daily hours &amp; today's status</li></ul></div>
        <div class="price-card"><h3>📱 Table QR plan</h3><div class="amt">₹${p(config?.qr_amount_paise, 99)}</div><div class="per">${config?.qr_days ?? 90} days · first ${config?.qr_trial_days ?? 30} days free</div>
          <ul><li>Private customer feedback</li><li>Lucky draws with random winner</li><li>Customer list + CSV download</li><li>Menu QR works forever</li></ul></div>
        <div class="price-card"><h3>🚀 Boost</h3><div class="amt">₹${p(config?.boost_amount_paise, 49)}</div><div class="per">${config?.boost_days ?? 3} days · one-time</div>
          <ul><li>Your offer at the top of your area</li><li>Big banner placements on request</li></ul></div></div>
        <p class="nums" style="margin-top:12px">Prices include taxes where applicable. Plans never renew automatically. <a href="/pages/refunds.html">Refunds &amp; cancellations</a></p></section>
      <section class="info-sec faq" id="faq"><h2>Frequently asked questions</h2>${faq.map(([q, a]) => `<details><summary>${esc(q)}</summary><p>${esc(a)}</p></details>`).join('')}</section>
      <section class="info-sec"><h2>Need help?</h2><p style="margin:0 0 12px;color:var(--muted)">We can make your poster and set up your shop for you.</p>
        <div class="actions"><a class="pill-btn glow" href="${waLink('Hi, I need help with RightOffers')}" target="_blank" rel="noopener">💬 WhatsApp us</a><button class="pill-btn" type="button" data-goto="contact">All contact options</button></div></section>
    </div>`;
  }
  function renderContact() {
    const topics = [['🏪', 'Add my shop', 'Hi, I want to add my shop to RightOffers.'], ['🎨', 'Make my poster', 'Hi, please help me make an offer poster.'],
      ['💳', 'Payment / refund', 'Hi, I need help with a payment on RightOffers.'], ['📱', 'Table QR / lucky draw', 'Hi, I need help with the table QR or lucky draw.'],
      ['🚩', 'Report an offer', 'Hi, I want to report an offer on RightOffers.'], ['📣', 'Big banner / advertise', 'Hi, I want a big banner for my shop.']];
    $('#view-contact').innerHTML = `<div class="info-page">
      <div class="info-hero"><h1>Contact us</h1><p>Shop owners and customers — call or WhatsApp us. We help with shop setup, posters, payments, table QR and anything else.</p></div>
      <section class="info-sec"><h2>Reach us</h2><div class="contact-grid">
        <a class="contact-card" href="tel:${CONTACT.phone}"><span class="ic" aria-hidden="true">📞</span><strong>Call</strong><span>+91 ${CONTACT.show}</span></a>
        <a class="contact-card" href="${waLink('Hi, I need help with RightOffers')}" target="_blank" rel="noopener"><span class="ic" aria-hidden="true">💬</span><strong>WhatsApp</strong><span>+91 ${CONTACT.show} · fastest reply</span></a>
        <a class="contact-card" href="mailto:${CONTACT.email}?subject=${encodeURIComponent('RightOffers')}"><span class="ic" aria-hidden="true">✉️</span><strong>Email</strong><span>${CONTACT.email}</span></a>
        <div class="contact-card"><span class="ic" aria-hidden="true">📍</span><strong>Business</strong><span>RightOffers — a RightConnect service · Tamil Nadu, India</span></div></div></section>
      <section class="info-sec"><h2>Quick WhatsApp — choose a topic</h2><div class="topic-row">${topics.map(([ic, label, text]) => `<a class="pill-btn" href="${waLink(text)}" target="_blank" rel="noopener">${ic} ${esc(label)}</a>`).join('')}</div></section>
      <section class="info-sec"><h2>Useful links</h2><div class="topic-row">
        <button class="pill-btn" type="button" data-goto="business">🏪 Shop owners</button><a class="pill-btn" href="/pages/offers.html?view=about#pricing" data-goto="about">💰 Pricing</a>
        <a class="pill-btn" href="/pages/offers.html?view=about#faq" data-goto="about">❓ FAQ</a><a class="pill-btn" href="/pages/terms.html">Terms &amp; conditions</a>
        <a class="pill-btn" href="/pages/refunds.html">Refunds &amp; cancellations</a><a class="pill-btn" href="/pages/privacy.html">Privacy policy</a></div></section>
    </div>`;
  }
  function renderPosterTab() {
    const root = $('#view-poster');
    if (root.dataset.ready) return;
    root.dataset.ready = '1';
    const config = state.config;
    const price = config ? rupees(config.pack_amount_paise) : 99;
    root.innerHTML = `<section class="poster-hero">
        <span class="kicker-gold">${esc(t('posterKicker'))}</span>
        <h1>${esc(t('posterHeadline'))}</h1>
        <p>${esc(t('posterSub'))}</p>
        <ul class="poster-perks"><li>${esc(t('posterPerk1'))}</li><li>${esc(t('posterPerk2'))}</li><li>${esc(t('posterPerk3'))}</li></ul>
      </section>
      <div class="poster-studio">${posterMakerHtml(true, { shopFields: true, publish: true })}</div>
      <section class="poster-cta"><div><h2>📣 ${esc(t('posterCtaTitle'))}</h2><p>${esc(t('posterCtaText', { p: price, d: config?.pack_days || 30 }))}</p></div>
        <button type="button" class="pill-btn glow" data-cta-publish>${esc(t('publishThis'))}</button></section>`;
    const field = (name) => root.querySelector(`[name="mk_${name}"]`);
    // A live view of the typed shop details, used by the poster and the AI prompt.
    const shop = {
      get name() { return field('shop').value.trim() || t('yourShopName'); },
      get area() { return field('area').value.trim(); },
      district: '',
      get phone() { return field('phone').value.replace(/[^\d+]/g, ''); },
      whatsapp: '',
      get category() { return field('cat').value; },
      get slug() { return (field('shop').value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'offer'); },
    };
    const maker = wirePosterMaker(root, shop, {
      requireLogin: true,
      persistKey: POSTER_DRAFT_KEY,
      onPublish: async (canvas, values) => {
        state.pendingPoster = { made: await preparePosterImage(canvas), title: values.title, discount: values.discount, details: values.details,
          coupon: values.coupon, endsOn: field('ends').value };
        state.pendingPosterToasted = false;
        showView('business');
      },
    });
    $('[data-cta-publish]', root).addEventListener('click', () => $('[data-maker-publish]', root).click());
    if (!config) loadConfig().then((loaded) => { $('.poster-cta p', root).textContent = t('posterCtaText', { p: rupees(loaded.pack_amount_paise), d: loaded.pack_days }); }).catch(() => {});
    root.posterMaker = maker;
    prefillPosterShop();
  }
  // Signed-in owners: fill empty shop fields from their shop (never overwrites what they typed).
  async function prefillPosterShop() {
    const root = $('#view-poster');
    if (!state.session || !root.dataset.ready || root.querySelector('[name="mk_shop"]').value) return;
    if (!state.dashboard) {
      try { state.dashboard = await api('/offers/owner', { auth: true }); } catch (_) { return; }
    }
    const own = state.dashboard.is_admin ? null : state.dashboard.shops.find((item) => item.status === 'active');
    const field = (name) => root.querySelector(`[name="mk_${name}"]`);
    if (!own || field('shop').value) return;
    field('shop').value = own.name;
    if (!field('area').value) field('area').value = own.area || own.district || '';
    if (!field('phone').value) field('phone').value = own.whatsapp || own.phone || '';
    field('cat').value = own.category;
    root.posterMaker?.redraw();
  }
  // After "Publish this offer": open the new-offer form with the poster (one shop), or guide the owner.
  function handlePendingPoster() {
    if (!state.pendingPoster || !state.dashboard || $('.scrim')) return;
    const shops = state.dashboard.shops.filter((shop) => shop.status === 'active');
    if (!state.dashboard.is_admin && shops.length === 1) { offerForm(shops[0]); toast(t('posterReadyOne')); return; }
    if (state.pendingPosterToasted) return;
    state.pendingPosterToasted = true;
    toast(shops.length ? t('posterReadyMany') : t('posterNeedShop'));
  }

  function posterMakerSheet(shop) {
    const canPublish = shop.status === 'active';
    const sheet = openSheet(`<h2>${esc(t('makerTitle'))} · ${esc(shop.name)}</h2>${posterMakerHtml(true, { publish: canPublish, publishLabel: t('useForOffer') })}
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('close'))}</button></div>`);
    $('.sheet', sheet).classList.add('wide');
    // No download and upload again: the poster and its text go straight into the New offer form.
    wirePosterMaker(sheet, shop, canPublish ? {
      onPublish: async (canvas, values) => {
        state.pendingPoster = { made: await preparePosterImage(canvas), title: values.title, discount: values.discount, details: values.details,
          coupon: values.coupon, endsOn: sheet.querySelector('[name="mk_ends"]')?.value || '' };
        state.payNext = false;
        offerForm(shop);
        toast(t('posterAdded'));
      },
    } : {});
  }

  // ---------- owner analytics ----------
  const num = (value) => Number(value || 0).toLocaleString('en-IN');
  const hourText = (hour) => new Date(2000, 0, 1, hour).toLocaleTimeString('en-IN', { hour: 'numeric', hour12: true }).replace(':00', '');
  function changeHtml(now, before, days) {
    if (!now && !before) return '';
    if (!before) return `<em class="an-chg up">${esc(t('anNew'))}</em>`;
    const pct = Math.round(((now - before) / before) * 100);
    return `<em class="an-chg ${pct >= 0 ? 'up' : 'down'}" title="${esc(t('anVsPrev', { n: days }))}">${pct >= 0 ? '▲' : '▼'} ${Math.abs(pct)}%</em>`;
  }
  function dailyChartHtml(series) {
    const contacts = (d) => (d.calls || 0) + (d.whatsapp || 0) + (d.maps || 0) + (d.orders || 0);
    const max = Math.max(1, ...series.map((d) => Math.max(d.views || 0, (d.opens || 0) + (d.shop_views || 0), contacts(d))));
    const w = 640, h = 180, gap = series.length > 40 ? 1 : 3, bw = w / series.length;
    const y = (v) => h - (v / max) * (h - 8);
    const bars = series.map((d, i) => {
      const x = i * bw + gap / 2, width = Math.max(1, bw - gap);
      const label = `${fmtDate(d.day)}: ${num(d.views)} ${t('anLegendViews')}, ${num(d.opens)} ${t('anLegendOpens')}, ${num(contacts(d))} ${t('anLegendContacts')}`;
      return `<g><title>${esc(label)}</title><rect x="${x}" y="${y(d.views || 0)}" width="${width}" height="${h - y(d.views || 0)}" rx="2" class="b-views"/>
        <rect x="${x + width * 0.25}" y="${y(d.opens || 0)}" width="${width * 0.5}" height="${h - y(d.opens || 0)}" rx="2" class="b-opens"/></g>`;
    }).join('');
    const line = series.map((d, i) => `${i ? 'L' : 'M'}${(i + 0.5) * bw},${y(contacts(d))}`).join(' ');
    const first = series[0]?.day, last = series[series.length - 1]?.day;
    return `<svg class="an-chart" viewBox="0 0 ${w} ${h + 18}" role="img" aria-label="${esc(t('anDaily'))}">${bars}
        <path d="${line}" class="l-contacts" fill="none"/>
        <text x="0" y="${h + 14}" class="an-axis">${esc(fmtDate(first))}</text><text x="${w}" y="${h + 14}" text-anchor="end" class="an-axis">${esc(fmtDate(last))}</text></svg>
      <p class="an-legend"><i class="k-views"></i>${esc(t('anLegendViews'))} <i class="k-opens"></i>${esc(t('anLegendOpens'))} <i class="k-contacts"></i>${esc(t('anLegendContacts'))}</p>`;
  }
  function hoursHtml(hours, peak) {
    const max = Math.max(1, ...hours);
    return `<div class="an-hours">${hours.map((v, h) => `<span class="${peak !== null && (h === peak || h === (peak + 1) % 24) ? 'peak' : ''}" style="--v:${(v / max).toFixed(3)}" title="${esc(`${hourText(h)}: ${num(v)}`)}"></span>`).join('')}</div>
      <div class="an-hour-axis"><span>12 AM</span><span>6 AM</span><span>12 PM</span><span>6 PM</span><span>11 PM</span></div>
      ${peak !== null ? `<p class="an-note">⏰ ${esc(t('anPeak', { h: `${hourText(peak)}–${hourText((peak + 2) % 24)}` }))}</p>` : ''}`;
  }
  function analyticsHtml(shop, data) {
    const tot = data.totals, prev = data.previous;
    const contacts = (x) => x.calls + x.whatsapp + x.maps + x.orders;
    const kpi = (value, before, label) => `<div class="stat"><strong>${num(value)}</strong><span>${esc(label)}</span>${changeHtml(value, before, data.days)}</div>`;
    const steps = [[tot.views, 'anFunnelViews'], [tot.opens, 'anFunnelOpens'], [tot.shop_views, 'anFunnelShop'], [contacts(tot), 'anFunnelContact']];
    const top = Math.max(1, ...steps.map(([v]) => v));
    const funnel = steps.map(([value, key], i) => {
      const before = i ? steps[i - 1][0] : 0;
      return `<div class="an-step"><div class="an-step-bar" style="--w:${Math.max(2, (value / top) * 100).toFixed(1)}%"></div>
        <span>${esc(t(key))}</span><b>${num(value)}</b>${i && before ? `<small>${Math.round((value / before) * 100)}%</small>` : '<small></small>'}</div>`;
    }).join('');
    const quiet = !tot.views && !tot.opens && !tot.shop_views && !contacts(tot);
    const best = data.offers.filter((o) => o.period_opens || o.period_views).sort((a, b) => (b.period_opens * 3 + b.period_views) - (a.period_opens * 3 + a.period_views))[0];
    const offers = data.offers.map((o) => `<div class="an-offer${best && o.offer_id === best.offer_id ? ' best' : ''}">
        <div><strong>${esc([o.discount_label, o.title].filter(Boolean).join(' · '))}</strong>
          <span class="status ${o.status === 'live' ? 'live' : o.status === 'hidden' ? 'hidden' : 'ended'}">${esc(t(`anSt_${o.status}`))}</span>
          ${best && o.offer_id === best.offer_id ? `<span class="an-best">${esc(t('anBest'))}</span>` : ''}
          <small>${esc(fmtDate(o.starts_at))} – ${esc(fmtDate(o.ends_at))}${o.period_views || o.period_opens ? ` · ${esc(t('anInPeriod', { v: num(o.period_views), o: num(o.period_opens) }))}` : ''}</small></div>
        <div class="an-offer-nums"><span>👁 ${num(o.views)}</span><span>👆 ${num(o.opens)}</span><span>❤ ${num(o.likes)}</span><span>↗ ${num(o.shares)}</span>
          ${o.redeemed ? `<span>🎯 ${num(o.redeemed)}</span>` : ''}${o.open_rate !== null ? `<span class="an-rate">${esc(t('anOpenRate', { p: o.open_rate }))}</span>` : ''}</div></div>`).join('');
    return `<div class="an-range" role="group">${[7, 30, 90].map((n) => `<button type="button" class="pill-btn small" data-an-days="${n}" aria-pressed="${n === data.days}">${esc(t('anDays', { n }))}</button>`).join('')}</div>
      ${quiet ? `<p class="locked-note">${esc(t('anEmpty'))}</p>` : ''}
      <div class="stats">${kpi(tot.views, prev.views, t('anViews'))}${kpi(tot.opens, prev.opens, t('anOpens'))}${kpi(tot.shop_views, prev.shop_views, t('anShopViews'))}${kpi(contacts(tot), contacts(prev), t('anContacts'))}</div>
      <h3>${esc(t('anDaily'))}</h3>${dailyChartHtml(data.series)}
      <h3>${esc(t('anFunnel'))}</h3><div class="an-funnel">${funnel}</div>
      <h3>${esc(t('anHours'))}</h3>${hoursHtml(data.hours, data.peak_hour)}
      <h3>${esc(t('anAreas'))}</h3>${data.areas.length ? `<div class="an-areas">${data.areas.map((a) => `<div><span>📍 ${esc(a.name || `${a.area}xxx`)}</span><b>${num(a.hits)}</b></div>`).join('')}</div>` : `<p class="an-note">${esc(t('anNoAreas'))}</p>`}
      <h3>${esc(t('anOffers'))}</h3>${offers ? `<div class="an-offers">${offers}</div>` : `<p class="an-note">${esc(t('anNoOffers'))}</p>`}
      <p class="an-note">💡 ${esc(t('anTip'))}</p>`;
  }
  async function analyticsSheet(shop, days = 30) {
    if (!shop) return;
    const sheet = openSheet(`<h2>${esc(t('anTitle'))} · ${esc(shop.name)}</h2><div class="an-body"><p class="an-note">${esc(t('anLoading'))}</p></div>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('close'))}</button></div>`);
    $('.sheet', sheet).classList.add('wide', 'analytics');
    const body = $('.an-body', sheet);
    const load = async (n) => {
      body.setAttribute('aria-busy', 'true');
      try {
        body.innerHTML = analyticsHtml(shop, await api(`/offers/owner/shops/${shop.id}/analytics?days=${n}`, { auth: true }));
      } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; }
      body.removeAttribute('aria-busy');
    };
    body.addEventListener('click', (event) => { const button = event.target.closest('[data-an-days]'); if (button) load(Number(button.dataset.anDays)); });
    await load(days);
  }

  // ---------- owner offer videos ----------
  function videoSectionHtml(shop, planActive) {
    const config = state.config;
    const rows = shop.videos.map((video) => {
      const ended = new Date(video.ends_at).getTime() <= Date.now();
      const status = video.status === 'hidden' ? 'hidden' : ended ? 'ended' : 'live';
      return `<div class="owner-offer owner-video"><div class="pic"><img src="${esc(safeUrl(video.cover_url))}" alt="" loading="lazy" referrerpolicy="no-referrer"></div>
        <div><h3>${esc(video.title)}</h3>
          <span class="status ${status}">${esc(status === 'live' ? t('live') : status === 'ended' ? t('ended') : t('hidden'))}</span>
          <span class="nums">${esc(status === 'live' ? endsText(video.ends_at) : fmtDate(video.ends_at))} · ▶ ${esc(t('playsLabel', { n: video.play_count }))} · ❤ ${esc(t('likesLabel', { n: video.like_count || 0 }))} · ↗ ${esc(t('sharesLabel', { n: video.share_count || 0 }))}</span>
          ${video.hidden_reason ? `<div class="nums" style="color:var(--danger-text)">${esc(video.hidden_reason)}</div>` : ''}
          <div class="actions">${status === 'live' ? `<button class="pill-btn small" type="button" data-video="${esc(video.id)}" data-owner-video="1">▶</button>
            <button class="pill-btn small" type="button" data-edit-video="${esc(video.id)}" data-shop-id="${esc(shop.id)}">✎ ${esc(t('edit'))}</button>
            <button class="pill-btn small" type="button" data-video-share="${esc(video.id)}">↗ ${esc(t('share'))}</button>` : ''}
            ${status !== 'hidden' || state.dashboard?.is_admin ? `<button class="pill-btn small danger" type="button" data-del-video="${esc(video.id)}">🗑 ${esc(t('remove'))}</button>` : ''}</div>
        </div></div>`;
    }).join('');
    let action = '';
    if (!planActive) action = `<p class="locked-note">${esc(t('videoLocked', { n: config.pack_videos }))}</p>`;
    else if (shop.free_video_slots > 0 && shop.status === 'active') action = `<div class="actions"><button class="pill-btn glow small" type="button" data-new-video="${esc(shop.id)}">${esc(t('addVideo'))}</button><span class="nums" style="align-self:center">${esc(t('videoSlotsLine', { f: shop.free_video_slots }))}</span></div>`;
    else if (shop.status === 'active') action = `<p class="locked-note">${esc(t('videoSlotsFull'))}</p>`;
    return `<h3 style="margin:22px 0 4px">${esc(t('videosTitleOwner'))}</h3>
      <p style="margin:0;color:var(--muted);font-size:13px">${esc(t('videosHelp', { n: config.pack_videos }))}</p>
      ${rows ? `<div class="owner-offers">${rows}</div>` : ''}${action}`;
  }
  function ownerVideo(id) {
    for (const shop of state.dashboard?.shops || []) {
      const video = shop.videos.find((item) => item.id === id);
      if (video) return video;
    }
    return null;
  }
  function videoForm(shop, video) {
    const maxDay = video ? video.max_end_date : shop.video_last_end_date;
    const sheet = openSheet(`<form novalidate><h2>${esc(video ? t('editVideo') : t('newVideo'))} · ${esc(shop.name)}</h2>
      ${video ? '' : `<div class="field"><label for="video-url">${esc(t('videoLink'))}</label><input id="video-url" name="source_url" type="url" required maxlength="500" placeholder="https://youtube.com/shorts/…"></div>`}
      <div class="field"><label for="video-title">${esc(t('videoTitle'))}</label><input id="video-title" name="title" required maxlength="80" value="${esc(video?.title || '')}"></div>
      <div class="field"><label for="video-desc">${esc(t('videoDesc'))}</label><textarea id="video-desc" name="description" maxlength="300">${esc(video?.description || '')}</textarea></div>
      <div class="field"><label for="video-ends">${esc(t('endsOnLabel'))}</label><input id="video-ends" name="ends_on" type="date" min="${isoDay(new Date())}" ${maxDay ? `max="${esc(maxDay)}"` : ''} value="${video ? esc(isoDay(new Date(video.ends_at))) : ''}">
        <small>${esc(t('endsHelp', { x: state.config.default_days, d: maxDay ? fmtDate(maxDay) : '—' }))}${planLimitNote(maxDay, video?.starts_at)}</small></div>
      ${video ? '' : `<div class="field"><span>${esc(t('videoCover'))}</span><label class="poster-drop video-drop"><span>📷</span><input type="file" accept="image/*" name="cover"></label></div>`}
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(video ? t('save') : t('publish'))}</button></div></form>`);
    const form = $('form', sheet);
    const errorBox = $('.error', form);
    const fail = (message) => { errorBox.textContent = message; errorBox.hidden = false; };
    let cover = null;
    if (!video) {
      form.cover.addEventListener('change', async () => {
        const file = form.cover.files[0];
        if (!file) return;
        try {
          const blob = await encode(posterCanvas(await loadImage(file), 540, 960), 'image/jpeg', 140_000);
          cover = await dataUrl(blob);
          const drop = $('.video-drop', form);
          $('img', drop)?.remove();
          drop.insertAdjacentHTML('afterbegin', `<img src="${cover}" alt="">`);
        } catch (problem) { cover = null; fail(errorText(problem)); }
      });
    }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      errorBox.hidden = true;
      const body = { title: form.title.value.trim(), description: form.description.value.trim(), ends_on: form.ends_on.value || null };
      if (!video) Object.assign(body, { source_url: form.source_url.value.trim(), cover });
      const submit = $('button[type=submit]', form);
      submit.disabled = true;
      try {
        replaceShop(await api(video ? `/offers/owner/videos/${video.id}` : `/offers/owner/shops/${shop.id}/videos`, { method: video ? 'PUT' : 'POST', auth: true, body }));
        sheet.closeSheet();
        state.videos = []; stripCache = { key: null, videos: [] };
        toast(t('saved'));
      } catch (problem) { fail(errorText(problem)); submit.disabled = false; }
    });
  }

  // ---------- admin: give pack, big banner ----------
  function grantForm(shop, kind = 'posters') {
    const config = state.config;
    const qr = kind === 'qr';
    const sheet = openSheet(`<form><h2>${esc(qr ? t('qrGrant') : t('grantTitle'))} · ${esc(shop.name)}</h2><p>${esc(t('grantHelp'))}</p>
      <div class="row2"><div class="field"><label for="grant-amount">${esc(t('grantAmount'))}</label><input id="grant-amount" name="amount" type="number" min="0" step="1" required value="${rupees(qr ? config.qr_amount_paise : config.pack_amount_paise)}"></div>
        <div class="field"><label for="grant-days">${esc(t('grantDays'))}</label><input id="grant-days" name="days" type="number" min="1" max="365" placeholder="${qr ? config.qr_days : config.pack_days}"></div></div>
      <div class="row2" ${qr ? 'hidden' : ''}><div class="field"><label for="grant-slots">${esc(t('grantSlots'))}</label><input id="grant-slots" name="slots" type="number" min="1" max="20" placeholder="${config.pack_posters}"></div>
        <div class="field"><label for="grant-videos">${esc(t('grantVideos'))}</label><input id="grant-videos" name="video_slots" type="number" min="0" max="20" placeholder="${config.pack_videos}"></div></div>
      <div class="field"><label for="grant-note">${esc(t('grantNote'))}</label><input id="grant-note" name="note" maxlength="200"></div>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('grantPack'))}</button></div></form>`);
    const form = $('form', sheet);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const number = (input) => (input.value === '' ? null : Number(input.value));
      try {
        replaceShop(await api(`/offers/owner/shops/${shop.id}/packs/grant`, { method: 'POST', auth: true, body: {
          kind, amount_paise: Math.round(Number(form.amount.value || 0) * 100), note: form.note.value.trim(),
          slots: qr ? null : number(form.slots), video_slots: qr ? null : number(form.video_slots), days: number(form.days) } }));
        sheet.closeSheet();
        toast(t('packGiven'));
      } catch (problem) { const box = $('.error', form); box.textContent = errorText(problem); box.hidden = false; }
    });
  }
  function bannerForm(shop, offer) {
    const sheet = openSheet(`<form><h2>${esc(t('bannerTitle'))}</h2><p>${esc(offer.title)} · ${esc(shop.name)}<br>${esc(t('bannerHelp'))}</p>
      <div class="row2"><div class="field"><label for="banner-pin">${esc(t('bannerPin'))}</label><input id="banner-pin" name="pincode" inputmode="numeric" pattern="[1-9][0-9]{5}" maxlength="6" required value="${esc(shop.pincode)}"></div>
        <div class="field"><label for="banner-days">${esc(t('bannerDays'))}</label><input id="banner-days" name="days" type="number" min="1" max="90" value="7" required></div></div>
      <div class="row2"><div class="field"><label for="banner-amount">${esc(t('bannerAmount'))}</label><input id="banner-amount" name="amount" type="number" min="0" step="1" value="0" required></div>
        <div class="field"><label for="banner-position">${esc(t('bannerPosition'))}</label><input id="banner-position" name="position" type="number" min="0" max="9" value="0"></div></div>
      <div class="field"><label for="banner-note">${esc(t('grantNote'))}</label><input id="banner-note" name="note" maxlength="200"></div>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('bannerBtn'))}</button></div></form>`);
    const form = $('form', sheet);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      try {
        replaceShop(await api(`/offers/owner/offers/${offer.id}/banners`, { method: 'POST', auth: true, body: {
          pincode: form.pincode.value.trim(), days: Number(form.days.value), amount_paise: Math.round(Number(form.amount.value || 0) * 100),
          position: Number(form.position.value || 0), note: form.note.value.trim() } }));
        sheet.closeSheet();
        toast(t('bannerAdded'));
      } catch (problem) { const box = $('.error', form); box.textContent = errorText(problem); box.hidden = false; }
    });
  }

  // ---------- today's status ----------
  async function sendToday(offerId, body) {
    replaceShop(await api(`/offers/owner/offers/${offerId}/today`, { method: 'PUT', auth: true, body }));
    state.offers = [];
    toast(t('statusSaved'));
  }
  function setToday(offerId, status) {
    if (status !== 'starts_at') {
      sendToday(offerId, { status }).catch((problem) => toast(errorText(problem), true));
      return;
    }
    const sheet = openSheet(`<form><h2>${esc(t('startsTitle'))}</h2><p>${esc(t('startsHelp'))}</p>
      <div class="actions" style="justify-content:flex-start">${[1, 2, 3].map((n) => `<button type="button" class="pill-btn" data-in="${n * 60}">${esc(t('startsIn', { n }))}</button>`).join('')}</div>
      <div class="field"><label for="starts-at">${esc(t('startsAtLabel'))}</label><input id="starts-at" name="at" type="time" step="900" required></div>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('save'))}</button></div></form>`);
    const form = $('form', sheet);
    const fail = (problem) => { const box = $('.error', form); box.textContent = errorText(problem); box.hidden = false; };
    const send = async (body) => {
      try { await sendToday(offerId, { status: 'starts_at', ...body }); sheet.closeSheet(); } catch (problem) { fail(problem); }
    };
    $$('[data-in]', form).forEach((button) => button.addEventListener('click', () => send({ in_minutes: Number(button.dataset.in) })));
    form.addEventListener('submit', (event) => { event.preventDefault(); if (form.at.value) send({ at: form.at.value }); });
  }

  // ---------- publish: review & pay (drafts survive a reload, e.g. after switching to a UPI app) ----------
  const DRAFT_KEY = 'oor-offers-draft';
  function saveDraft(draft) { try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft)); return true; } catch (_) { return false; } }
  function loadDraft() { try { return JSON.parse(sessionStorage.getItem(DRAFT_KEY) || 'null'); } catch (_) { return null; } }
  function clearDraft() { try { sessionStorage.removeItem(DRAFT_KEY); } catch (_) { /* Nothing saved. */ } }

  async function publishDraft(shopId, draft, onStep) {
    let saved = await api(`/offers/owner/shops/${shopId}/offers`, { method: 'POST', auth: true, body: draft.body });
    clearDraft();
    let extraFailed = null;
    if (draft.extras?.length) {
      onStep?.(t('uploadingImages'));
      const created = saved.offers[0];
      for (const extra of draft.extras) {
        try { saved = await api(`/offers/owner/offers/${created.id}/images`, { method: 'POST', auth: true, body: extra }); } catch (problem) { extraFailed = problem; break; }
      }
    }
    replaceShop(saved);
    state.offers = [];
    return extraFailed;
  }

  function draftNoteHtml(shop) {
    const draft = loadDraft();
    if (!draft || draft.shopId !== shop.id) return '';
    const text = shop.free_slots > 0 ? t('draftPaidNote', { t: draft.title || '' }) : t('draftNote', { t: draft.title || '' });
    return `<div class="draft-note"><span>${esc(text)}</span><span class="actions" style="margin:0">
      <button class="pill-btn small glow" type="button" data-draft-resume="${esc(shop.id)}">${esc(t('draftResume'))}</button>
      <button class="pill-btn small ghost" type="button" data-draft-discard>${esc(t('discardDraft'))}</button></span></div>`;
  }

  function previewOffer(shop, draft) {
    const body = draft.body;
    const endsAt = body.ends_on ? new Date(`${body.ends_on}T23:59:00+05:30`) : new Date(Date.now() + (state.config?.default_days || 15) * 86_400_000);
    const count = 1 + (draft.extras?.length || 0);
    return {
      id: 'preview', slug: 'preview', title: body.title, details: body.details, discount_label: body.discount_label, coupon_code: body.coupon_code,
      order_url: body.order_url, video_url: body.video_url, festival: body.festival, tags: body.tags || [], poster_url: '', thumb_url: '',
      redeem_limit: body.redeem_limit || null, redeem_count: 0, redeem_mode: body.redeem_mode || 'visit', book_whatsapp: null,
      images: Array.from({ length: count }, (_, index) => ({ id: index ? `extra${index}` : 'cover', url: '', thumb_url: '' })),
      starts_at: new Date().toISOString(), ends_at: endsAt.toISOString(), created_at: new Date().toISOString(), boosted: false, like_count: 0,
      open_time: body.open_time, close_time: body.close_time, live_state: 'live', live_time: null,
      shop: { slug: shop.slug, name: shop.name, category: shop.category, area: shop.area, district: shop.district, pincode: shop.pincode },
    };
  }

  // Shows the card people will see plus a summary, then pays (or uses a free slot / admin pack) and publishes.
  function openReview(host, shop, draft, { onBack = null, standalone = false } = {}) {
    const config = state.config;
    const isAdmin = Boolean(state.dashboard?.is_admin);
    const offer = previewOffer(shop, draft);
    const price = rupees(config.pack_amount_paise);
    const hasSlot = () => (ownerShop(shop.id) || shop).free_slots > 0;
    let free = !hasSlot() && !state.payNext && freeReady(ownerShop(shop.id) || shop);
    $('.review', host)?.remove();
    const box = document.createElement('div');
    box.className = 'review';
    const primary = () => {
      if (hasSlot()) return `<button class="pill-btn glow" type="button" data-review-go>${esc(t('publishNow'))}</button>`;
      if (free) return `<button class="pill-btn glow free-btn" type="button" data-review-go>${esc(t('publishFree', { i: (ownerShop(shop.id) || shop).free_used + 1, n: config.free_publishes }))}</button>`;
      if (isAdmin) return `<label class="review-amount">₹ <input type="number" min="0" step="1" value="${price}" data-review-amount aria-label="${esc(t('grantAmount'))}"></label>
        <button class="pill-btn glow" type="button" data-review-go>${esc(t('giveAndPublish'))}</button>`;
      return `<button class="pill-btn glow pay-btn" type="button" data-review-go ${config.available ? '' : 'disabled'}>${esc(t('payPublish', { p: price }))}</button>`;
    };
    const render = () => { box.innerHTML = `<h2>${esc(t('reviewTitle'))}</h2><p>${esc(t('reviewHelp'))}</p>
      <div class="review-grid"><div class="preview-card">${cardHtml(offer)}</div>
        <div><ul class="review-list">
          <li>🏪 ${esc(shop.name)}${shop.area ? ` · 📍 ${esc(shop.area)}` : ''}</li>
          <li>${esc(t('reviewImages', { n: offer.images.length }))}</li>
          <li>🕛 ${esc(hoursText(offer))}</li>
          <li>${esc(t('reviewTill', { d: fmtDate(offer.ends_at) }))}</li>
          ${offer.coupon_code ? `<li>${esc(t('reviewCoupon', { c: offer.coupon_code }))}</li>` : ''}
          ${offer.festival ? `<li>🎉 ${esc(t(`fest_${offer.festival}`))}</li>` : ''}
          ${offer.order_url ? `<li>${esc(t('reviewOrder'))}</li>` : ''}
          ${offer.video_url ? `<li>${esc(t('reviewVideo'))}</li>` : ''}
        </ul>
        ${hasSlot() ? '' : free ? `<div class="pay-box free"><strong>FREE</strong><span>${esc(t('freeIncludes', { v: config.free_videos, d: config.free_days }))}</span></div>`
          : `<div class="pay-box"><strong>₹${price}</strong><span>${esc(t('payIncludes', { v: config.pack_videos, d: config.pack_days }))}</span></div>`}
        <p class="error" hidden></p>
        <div class="actions">${standalone ? `<button class="pill-btn ghost" type="button" data-review-discard>${esc(t('discardDraft'))}</button>` : `<button class="pill-btn" type="button" data-review-back>${esc(t('backToEdit'))}</button>`}${primary()}</div>
        <p class="nums">${esc(hasSlot() || isAdmin ? '' : free ? t('freeNote', { n: config.free_publishes, p: price, pd: config.pack_days }) : config.available ? t('payNote') : t('payOffline'))}</p>
        ${isAdmin || free || hasSlot() ? '' : `<p class="nums">By paying you agree to the <a href="/pages/terms.html" target="_blank" rel="noopener">Terms</a> and <a href="/pages/refunds.html" target="_blank" rel="noopener">Refund policy</a>.</p>`}
        ${isAdmin ? '' : `<p class="review-help">${esc(t('contactPay'))} <span class="actions" style="margin:6px 0 0">${contactLinksHtml()}</span></p>`}</div></div>`;
    // The card preview uses the prepared images directly (data URLs are not allowed in normal card markup).
    const sources = [draft.body, ...(draft.extras || [])];
    $$('.poster img', box).forEach((img, index) => { if (sources[index]) img.src = sources[index].thumb; });
    $('.card', box).classList.add('in');
    wireShots(box);
    wire(); };
    host.append(box);
    host.scrollTop = 0;
    const wire = () => {
    const errorBox = $('.error', box);
    const fail = (message) => { errorBox.textContent = message; errorBox.hidden = false; };
    const go = $('[data-review-go]', box);
    const label = go.textContent;
    const busy = (text) => { go.disabled = true; go.textContent = text; };
    const idle = () => { go.disabled = false; go.textContent = label; };
    const finish = async (message) => {
      try {
        const extraFailed = await publishDraft(shop.id, draft, busy);
        host.closest('.scrim')?.closeSheet?.();
        toast(extraFailed ? `${t('extraImageFailed')} ${errorText(extraFailed)}` : message, Boolean(extraFailed));
      } catch (problem) {
        idle();
        // The server said no free offer is left: switch this screen to the paid button.
        if (free && problem.status === 402) {
          free = false;
          const current = ownerShop(shop.id);
          if (current) current.free_left = 0;
          render();
          const shown = $('.error', box);
          shown.textContent = errorText(problem) || t('freeGone');
          shown.hidden = false;
          return;
        }
        fail(errorText(problem));
      }
    };
    $('[data-review-back]', box)?.addEventListener('click', () => { box.remove(); onBack?.(); });
    $('[data-review-discard]', box)?.addEventListener('click', () => {
      if (!confirm(t('confirmDiscard'))) return;
      clearDraft(); host.closest('.scrim')?.closeSheet?.(); renderBusiness();
    });
    go.addEventListener('click', async () => {
      errorBox.hidden = true;
      if (hasSlot()) { busy(t('publishing')); await finish(t('liveNow')); return; }
      if (free) { busy(t('publishing')); await finish(t('liveFree')); return; }
      if (isAdmin) {
        busy(t('publishing'));
        try {
          replaceShop(await api(`/offers/owner/shops/${shop.id}/packs/grant`, { method: 'POST', auth: true, body: {
            amount_paise: Math.round(Number($('[data-review-amount]', box).value || 0) * 100), note: 'Given while publishing' } }));
        } catch (problem) { idle(); fail(errorText(problem)); return; }
        await finish(t('liveNow'));
        return;
      }
      if (!saveDraft(draft)) saveDraft({ ...draft, extras: [] });
      busy(t('payOpening'));
      buy(shop.id, 'posters', null, {
        onPaid: async () => { busy(t('publishing')); await finish(t('paidLive')); },
        onPending: () => { idle(); fail(`${t('payPending')} ${t('draftSaved')}`); },
        onDismiss: idle,
      });
    });
    };
    render();
  }

  function resumeDraft(shop) {
    const draft = loadDraft();
    if (!draft || draft.shopId !== shop.id) return;
    const scrim = openSheet('');
    const host = $('.sheet', scrim);
    host.classList.add('wide');
    host.innerHTML = '';
    openReview(host, shop, draft, { standalone: true });
  }

  // ---------- payments ----------
  async function buy(shopId, kind = 'posters', offerId = null, opts = {}) {
    if (!state.session) { askLogin('signInOwner'); opts.onDismiss?.(); return; }
    toast(t('payOpening'));
    try {
      await loadScript(RAZORPAY_CHECKOUT);
      if (!window.Razorpay) throw new Error(t('payUnavailable'));
      const order = await api('/offers/owner/packs/order', { method: 'POST', auth: true, body: { shop_id: shopId, kind, offer_id: offerId } });
      const shop = ownerShop(shopId);
      const checkout = new window.Razorpay({
        key: order.key_id, order_id: order.order_id, amount: order.amount, currency: order.currency || 'INR', name: 'RightConnect · RightOffers',
        description: kind === 'boost' ? t('boost', { p: rupees(order.amount) })
          : `${shop?.name || ''} · ${kind === 'qr' ? t('qrPerPack', { d: order.days }) : order.extend ? t('extendTitle', { d: order.days }) : t('perPack', { n: order.slots, d: order.days })}`,
        theme: { color: '#ff4d8d' }, prefill: payerPrefill(),
        // Inside the RightOffers Android app, let checkout hand UPI payments to installed UPI apps.
        ...(/\bRightOffersAndroid\//.test(navigator.userAgent) ? { webview_intent: true } : {}),
        handler: (response) => confirmPayment(response, kind, opts),
        modal: { ondismiss: () => { toast(t('payCancelled')); opts.onDismiss?.(); } },
      });
      checkout.on('payment.failed', () => toast(t('payFailed'), true));
      checkout.open();
    } catch (problem) { toast(errorText(problem), true); opts.onDismiss?.(); }
  }
  function extendOffer(shopId, offerId) {
    const config = state.config;
    const offer = ownerShop(shopId)?.offers.find((item) => item.id === offerId);
    if (!offer || !confirm(t('extendConfirm', { o: offer.title, d: config.pack_days, p: rupees(config.pack_amount_paise) }))) return;
    buy(shopId, 'posters', offerId, { onPaid: (shop) => {
      const moved = shop.offers.find((item) => item.id === offerId);
      toast(moved ? t('extendPaid', { d: fmtDate(moved.ends_at) }) : t('paid'));
    } });
  }
  async function confirmPayment(response, kind, opts = {}) {
    toast(t('payVerifying'));
    try {
      const result = await api('/offers/owner/packs/verify', { method: 'POST', auth: true, body: {
        razorpay_order_id: response.razorpay_order_id, razorpay_payment_id: response.razorpay_payment_id, razorpay_signature: response.razorpay_signature } });
      if (result.status === 'paid') {
        replaceShop(result.shop);
        state.offers = [];
        if (opts.onPaid) { await opts.onPaid(result.shop); return; }
        toast(kind === 'boost' ? t('boostPaid') : kind === 'qr' ? t('qrPaid') : t('paid'));
        const shop = ownerShop(result.shop.id);
        if (kind === 'posters' && shop && shop.free_slots > 0) offerForm(shop);
      } else if (opts.onPending) opts.onPending(); else toast(t('payPending'));
    } catch (_) {
      if (opts.onPending) opts.onPending(); else toast(t('payPending'), true);
    }
  }

  // ---------- table QR: menu + private reviews ----------
  const QR_LIB = 'https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js';
  const DEVICE_KEY = 'oor-device';
  const qrLink = (shop) => `${location.origin}/m/${shop.slug}`;
  const shortTime = (value) => new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const starsText = (rating) => '★'.repeat(rating) + '☆'.repeat(5 - rating);
  // A random id kept in this browser so one person cannot send many reviews by refreshing (no login needed).
  function deviceId() {
    try {
      let id = localStorage.getItem(DEVICE_KEY);
      if (!id || !/^[A-Za-z0-9_-]{8,64}$/.test(id)) {
        id = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(18)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
        localStorage.setItem(DEVICE_KEY, id);
      }
      return id;
    } catch (_) { return null; }
  }
  async function startQrTrial(shopId, button) {
    button.disabled = true;
    try {
      replaceShop(await api(`/offers/owner/shops/${shopId}/qr/trial`, { method: 'POST', auth: true }));
      toast(t('qrTrialStarted', { d: state.config.qr_trial_days }), false, 5000);
    } catch (problem) { button.disabled = false; toast(errorText(problem), true); }
  }

  // Owner: private reviews with a star summary.
  function reviewHtml(review) {
    return `<article class="review${review.new ? ' new' : ''}"><div class="review-top"><span class="review-stars" aria-label="${review.rating} / 5">${starsText(review.rating)}</span>
      ${review.new ? `<b class="new-badge">${esc(t('reviewsNewTag'))}</b>` : ''}<time>${esc(shortTime(review.created_at))}</time>
      <button type="button" class="review-del" data-del-review="${esc(review.id)}" aria-label="${esc(t('remove'))}">✕</button></div>
      ${review.comment ? `<p>${esc(review.comment)}</p>` : ''}<small>— ${esc(review.name || t('anonymous'))}</small></article>`;
  }
  async function openReviews(shop) {
    const sheet = openSheet(`<h2>${esc(t('reviewsTitle'))} · ${esc(shop.name)}</h2><p class="nums">${esc(t('reviewsPrivate'))}</p>
      <div class="reviews-body"><div class="skeleton" style="height:140px" aria-hidden="true"></div></div>`, { onClose: () => renderBusiness() });
    $('.sheet', sheet).classList.add('wide');
    const body = $('.reviews-body', sheet);
    let page = 1;
    let shown = [];
    let data = null;
    const render = () => {
      if (!data.total) { body.innerHTML = `<div class="oo-empty">${esc(t('reviewsEmpty'))}</div>`; return; }
      const max = Math.max(...data.counts, 1);
      const rounded = Math.round(data.average);
      body.innerHTML = `<div class="review-summary"><div class="review-avg"><strong>${esc(String(data.average))}</strong><span>${starsText(rounded)}</span>
          <small>${esc(t('reviewsAvg', { a: data.average, n: data.total }))}</small></div>
        <div class="review-bars">${[5, 4, 3, 2, 1].map((star) => `<div><span>${star}★</span><i><b style="width:${Math.round((data.counts[star - 1] / max) * 100)}%"></b></i><span>${data.counts[star - 1]}</span></div>`).join('')}</div></div>
        <div class="review-list">${shown.map(reviewHtml).join('')}</div>
        ${shown.length < data.total ? `<div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-reviews-more>${esc(t('reviewsMore'))}</button></div>` : ''}`;
    };
    const load = async () => {
      const next = await api(`/offers/owner/shops/${shop.id}/reviews?page=${page}`, { auth: true });
      shown = shown.concat(next.results);
      data = next;
      render();
    };
    try { await load(); } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    const owned = ownerShop(shop.id);
    if (owned) owned.reviews_new = 0;
    body.addEventListener('click', async (event) => {
      const more = event.target.closest('[data-reviews-more]');
      const del = event.target.closest('[data-del-review]');
      if (more) {
        more.disabled = true;
        page += 1;
        try { await load(); } catch (problem) { page -= 1; more.disabled = false; toast(errorText(problem), true); }
      } else if (del && confirm(t('confirmReview'))) {
        try {
          await api(`/offers/owner/reviews/${del.dataset.delReview}`, { method: 'DELETE', auth: true });
          const removed = shown.find((review) => review.id === del.dataset.delReview);
          shown = shown.filter((review) => review !== removed);
          if (removed) data.counts[removed.rating - 1] -= 1;
          data.total = data.counts.reduce((sum, count) => sum + count, 0);
          data.average = data.total ? Math.round((data.counts.reduce((sum, count, i) => sum + (i + 1) * count, 0) / data.total) * 10) / 10 : null;
          if (owned) { owned.review_count = data.total; owned.review_avg = data.average; }
          render();
        } catch (problem) { toast(errorText(problem), true); }
      }
    });
  }

  // Owner: lucky draw (start, entries with masked mobiles, random pick on the server).
  function drawForm(shop) {
    const config = state.config;
    const today = new Date();
    const week = isoDay(new Date(today.getTime() + 7 * 86_400_000));
    const sheet = openSheet(`<form novalidate><h2>${esc(t('drawFormTitle'))} · ${esc(shop.name)}</h2>
      <div class="field"><label for="draw-prize">${esc(t('drawPrize'))}</label><input id="draw-prize" name="prize" required minlength="3" maxlength="80" placeholder="${esc(t('drawPrizePh'))}"></div>
      <div class="field"><label for="draw-details">${esc(t('drawDetails'))}</label><textarea id="draw-details" name="details" maxlength="300" rows="2" placeholder="${esc(t('drawDetailsPh'))}"></textarea></div>
      <div class="field"><label for="draw-ends">${esc(t('drawEnds'))}</label><input id="draw-ends" name="ends_on" type="date" required min="${isoDay(today)}" max="${isoDay(new Date(today.getTime() + config.max_draw_days * 86_400_000))}" value="${week}">
        <small>${esc(t('drawEndsHelp', { m: config.max_draw_days }))}</small></div>
      <p class="error" hidden></p>
      <div class="actions"><button type="button" class="pill-btn" data-close>${esc(t('cancel'))}</button><button class="pill-btn glow" type="submit">${esc(t('drawCreate'))}</button></div></form>`);
    const form = $('form', sheet);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const errorBox = $('.error', form);
      const submit = $('button[type=submit]', form);
      submit.disabled = true;
      try {
        replaceShop(await api(`/offers/owner/shops/${shop.id}/draws`, { method: 'POST', auth: true, body: {
          prize: form.prize.value.trim(), details: form.details.value.trim(), ends_on: form.ends_on.value } }));
        sheet.closeSheet();
        toast(t('drawStarted'), false, 5000);
      } catch (problem) { submit.disabled = false; errorBox.textContent = errorText(problem); errorBox.hidden = false; }
    });
  }
  function replaceDraw(draw) {
    for (const shop of state.dashboard?.shops || []) {
      const index = (shop.draws || []).findIndex((item) => item.id === draw.id);
      if (index >= 0) { shop.draws[index] = draw; renderBusiness(); return; }
    }
  }
  async function pickWinner(drawId, redraw) {
    if (!confirm(t(redraw ? 'drawConfirmRedraw' : 'drawConfirmPick'))) return;
    let draw;
    try { draw = await api(`/offers/owner/draws/${drawId}/pick${redraw ? '?redraw=true' : ''}`, { method: 'POST', auth: true }); } catch (problem) { toast(errorText(problem), true); return; }
    replaceDraw(draw);
    const winner = draw.winner;
    openSheet(`<div class="winner-reveal"><div class="confetti" aria-hidden="true">${'🎉✨🎊⭐'.repeat(4).split('').map((c, i) => `<i style="--i:${i}">${c}</i>`).join('')}</div>
      <span class="winner-trophy" aria-hidden="true">🏆</span><h2>${esc(t('drawPicked'))}</h2><p class="draw-prize">🎁 ${esc(draw.prize)}</p>
      <div class="winner-box"><strong>${esc(winner.name || t('anonymous'))}</strong><span>${esc(t('luckyBill'))}: <b>${esc(winner.bill_no)}</b></span><span>📞 ${esc(winner.mobile)}</span></div>
      <p class="qr-note">${esc(t('drawWinnerHelp'))}</p>
      <div class="actions" style="justify-content:center"><a class="pill-btn glow" href="tel:+91${esc(winner.mobile)}">${esc(t('drawCall'))}</a><button class="pill-btn" type="button" data-close>${esc(t('close'))}</button></div></div>`);
  }
  async function openDrawEntries(drawId) {
    const sheet = openSheet(`<h2>${esc(t('drawEntriesTitle'))}</h2><p class="nums">${esc(t('drawMasked'))}</p><div class="entries-body"><div class="skeleton" style="height:120px" aria-hidden="true"></div></div>`);
    $('.sheet', sheet).classList.add('wide');
    const body = $('.entries-body', sheet);
    let page = 1;
    let rows = [];
    const load = async () => {
      const data = await api(`/offers/owner/draws/${drawId}/entries?page=${page}`, { auth: true });
      rows = rows.concat(data.results);
      body.innerHTML = rows.length ? `<p class="draw-prize">🎁 ${esc(data.draw.prize)} · ${esc(t('drawEntries', { n: data.total }))}</p>
        <div class="entries-table" role="table">${rows.map((entry) => `<div role="row" class="${entry.winner ? 'win' : ''}${entry.disqualified ? ' out' : ''}">
          <span role="cell"><b>${esc(entry.bill_no)}</b></span><span role="cell">${esc(entry.mobile)}</span><span role="cell">${esc(entry.name || '—')}</span>
          <span role="cell">${esc(shortTime(entry.created_at))}${entry.winner ? ' 🏆' : ''}${entry.disqualified ? ` · ${esc(t('drawNotValid'))}` : ''}</span></div>`).join('')}</div>
        ${rows.length < data.total ? `<div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-entries-more>${esc(t('reviewsMore'))}</button></div>` : ''}`
        : `<div class="oo-empty">${esc(t('drawNoEntries'))}</div>`;
    };
    try { await load(); } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    body.addEventListener('click', async (event) => {
      const more = event.target.closest('[data-entries-more]');
      if (!more) return;
      more.disabled = true; page += 1;
      try { await load(); } catch (problem) { page -= 1; more.disabled = false; toast(errorText(problem), true); }
    });
  }

  // Owner: customers who left their mobile (with consent) on the review form: call / WhatsApp, CSV for broadcasts.
  async function openContacts(shop) {
    const sheet = openSheet(`<h2>${esc(t('contactsTitle'))} · ${esc(shop.name)}</h2><p class="nums">${esc(t('contactsHelp'))}</p>
      <div class="actions"><button class="pill-btn glow" type="button" data-contacts-csv>${esc(t('contactsCsv'))}</button></div>
      <div class="contacts-body"><div class="skeleton" style="height:120px" aria-hidden="true"></div></div>`, { onClose: () => renderBusiness() });
    $('.sheet', sheet).classList.add('wide');
    const body = $('.contacts-body', sheet);
    let page = 1;
    let rows = [];
    let total = 0;
    const waText = encodeURIComponent(t('contactsWaText', { s: shop.name }));
    const render = () => {
      body.innerHTML = rows.length ? `<p class="draw-prize">${esc(t('contactsCount', { n: total }))}</p><div class="contacts-list">${rows.map((row) => `<div class="contact-row">
          <div><strong>${esc(row.name || t('anonymous'))}</strong><small>📞 ${esc(row.mobile)} · ${esc(t('contactsVisits', { n: row.visits }))} · ${esc(shortTime(row.last_seen_at))}</small></div>
          <div class="actions" style="margin:0"><a class="pill-btn small" href="tel:+91${esc(row.mobile)}" aria-label="${esc(t('call'))}">📞</a>
            <a class="pill-btn small wa" href="https://wa.me/91${esc(row.mobile)}?text=${waText}" target="_blank" rel="noopener" aria-label="WhatsApp">💬</a>
            <button class="review-del" type="button" data-del-contact="${esc(row.id)}" aria-label="${esc(t('remove'))}">✕</button></div></div>`).join('')}</div>
        ${rows.length < total ? `<div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-contacts-more>${esc(t('reviewsMore'))}</button></div>` : ''}`
        : `<div class="oo-empty">${esc(t('contactsEmpty'))}</div>`;
    };
    const load = async () => {
      const data = await api(`/offers/owner/shops/${shop.id}/contacts?page=${page}`, { auth: true });
      rows = rows.concat(data.results); total = data.total; render();
    };
    try { await load(); } catch (problem) { body.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    $('[data-contacts-csv]', sheet).addEventListener('click', async (event) => {
      const button = event.currentTarget; button.disabled = true;
      try {
        const data = await api(`/offers/owner/shops/${shop.id}/contacts?export=true`, { auth: true });
        const cell = (value) => `"${String(value ?? '').replace(/"/g, '""')}"`;
        const csv = ['Name,Mobile,Visits,First visit,Last visit', ...data.results.map((row) => [row.name, `+91${row.mobile}`, row.visits,
          new Date(row.created_at).toLocaleDateString('en-CA'), new Date(row.last_seen_at).toLocaleDateString('en-CA')].map(cell).join(','))].join('\r\n');
        saveBlob(new Blob([`\ufeff${csv}`], { type: 'text/csv;charset=utf-8' }), `${shop.slug}-customers.csv`);
      } catch (problem) { toast(errorText(problem), true); }
      button.disabled = false;
    });
    body.addEventListener('click', async (event) => {
      const more = event.target.closest('[data-contacts-more]');
      const del = event.target.closest('[data-del-contact]');
      if (more) {
        more.disabled = true; page += 1;
        try { await load(); } catch (problem) { page -= 1; more.disabled = false; toast(errorText(problem), true); }
      } else if (del && confirm(t('contactsConfirmDelete'))) {
        try {
          await api(`/offers/owner/contacts/${del.dataset.delContact}`, { method: 'DELETE', auth: true });
          rows = rows.filter((row) => row.id !== del.dataset.delContact); total -= 1;
          const owned = ownerShop(shop.id); if (owned) owned.contact_count = total;
          render();
        } catch (problem) { toast(errorText(problem), true); }
      }
    });
  }

  // Owner: printable table QR card (made in the browser; the QR opens /m/<shop code>, so it never needs reprinting).
  const QR_THEMES = {
    midnight: { bg: ['#060b1d', '#13204a', '#26173f'], frame: '#e8be5c', gold: ['#fbe7a6', '#d9a842'], text: '#ffffff', sub: 'rgba(255,255,255,.8)', dark: '#0b1430', chip: 'rgba(255,255,255,.1)', chipLine: 'rgba(232,190,92,.55)', glow: 'rgba(232,190,92,.28)' },
    festive: { bg: ['#33000b', '#7d001d', '#b3122e'], frame: '#ffd36b', gold: ['#fff0b8', '#f1b42c'], text: '#ffffff', sub: 'rgba(255,240,225,.88)', dark: '#5c0016', chip: 'rgba(255,255,255,.12)', chipLine: 'rgba(255,211,107,.6)', glow: 'rgba(255,200,90,.3)' },
    clean: { bg: ['#ffffff', '#fbf8f0', '#f3ecdc'], frame: '#c9952f', gold: ['#24366e', '#0b1430'], text: '#0b1430', sub: '#55607a', dark: '#0b1430', chip: '#f3ecdb', chipLine: 'rgba(201,149,47,.6)', glow: 'rgba(201,149,47,.18)' },
  };
  let qrLibLoading = null;
  function loadQrLib() {
    qrLibLoading ||= loadScript(QR_LIB).then(() => {
      if (typeof window.qrcode !== 'function') { $(`script[src="${QR_LIB}"]`)?.remove(); throw new Error(t('qrFailed')); }
      return window.qrcode;
    }).catch(() => { qrLibLoading = null; throw new Error(t('qrFailed')); });
    return qrLibLoading;
  }
  // QR modules with rounded finder eyes, on a white tile; a small category badge sits in the middle (level H tolerates it).
  function drawQr(ctx, qr, x, y, size, theme, icon) {
    const count = qr.getModuleCount();
    const cell = size / count;
    ctx.fillStyle = theme.dark;
    const eye = (row, col) => (row < 7 && col < 7) || (row < 7 && col >= count - 7) || (row >= count - 7 && col < 7);
    for (let row = 0; row < count; row += 1) {
      for (let col = 0; col < count; col += 1) {
        if (!eye(row, col) && qr.isDark(row, col)) ctx.fillRect(Math.floor(x + col * cell), Math.floor(y + row * cell), Math.ceil(cell) + 1, Math.ceil(cell) + 1);
      }
    }
    for (const [row, col] of [[0, 0], [0, count - 7], [count - 7, 0]]) {
      const ex = x + col * cell; const ey = y + row * cell;
      ctx.fillStyle = theme.dark; roundRect(ctx, ex, ey, cell * 7, cell * 7, cell * 2); ctx.fill();
      ctx.fillStyle = '#ffffff'; roundRect(ctx, ex + cell, ey + cell, cell * 5, cell * 5, cell * 1.4); ctx.fill();
      ctx.fillStyle = theme.dark; roundRect(ctx, ex + cell * 2, ey + cell * 2, cell * 3, cell * 3, cell); ctx.fill();
    }
    const radius = size * 0.105;
    const cx = x + size / 2; const cy = y + size / 2;
    ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(cx, cy, radius + cell * 0.8, 0, Math.PI * 2); ctx.fill();
    const ring = ctx.createLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius);
    ring.addColorStop(0, theme.frame); ring.addColorStop(1, theme.dark);
    ctx.lineWidth = cell * 0.9; ctx.strokeStyle = ring; ctx.beginPath(); ctx.arc(cx, cy, radius, 0, Math.PI * 2); ctx.stroke();
    ctx.font = `${Math.round(radius * 1.15)}px ${EMOJI_FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(icon, cx, cy + radius * 0.06);
  }
  // A white margin of 3 QR squares on each side so printed cards scan reliably.
  const quietZone = (box, qr) => Math.round((box / (qr.getModuleCount() + 6)) * 3);
  function goldFill(ctx, theme, x0, x1) {
    const gradient = ctx.createLinearGradient(x0, 0, x1, 0);
    gradient.addColorStop(0, theme.gold[0]); gradient.addColorStop(0.5, theme.gold[1]); gradient.addColorStop(1, theme.gold[0]);
    return gradient;
  }
  function drawQrCard(canvas, shop, qr, options) {
    const theme = QR_THEMES[options.theme] || QR_THEMES.midnight;
    const sticker = options.format === 'sticker';
    const W = sticker ? 1200 : 1240; const H = sticker ? 1200 : 1748;
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext('2d');
    const bg = ctx.createLinearGradient(0, 0, W * 0.6, H);
    bg.addColorStop(0, theme.bg[0]); bg.addColorStop(0.55, theme.bg[1]); bg.addColorStop(1, theme.bg[2]);
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const glow = ctx.createRadialGradient(W / 2, H * 0.08, 10, W / 2, H * 0.08, W * 0.75);
    glow.addColorStop(0, theme.glow); glow.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = glow; ctx.fillRect(0, 0, W, H);
    const inset = sticker ? 30 : 44;
    ctx.lineWidth = 6; ctx.strokeStyle = theme.frame; roundRect(ctx, inset, inset, W - inset * 2, H - inset * 2, 46); ctx.stroke();
    ctx.globalAlpha = 0.5; ctx.lineWidth = 2; roundRect(ctx, inset + 18, inset + 18, W - (inset + 18) * 2, H - (inset + 18) * 2, 34); ctx.stroke(); ctx.globalAlpha = 1;
    ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    const icon = CATEGORY_ICONS[shop.category] || '🏪';
    const headline = (options.headline || t('qrHeadlineDefault')).trim();
    if (sticker) {
      ctx.fillStyle = theme.text; fitFont(ctx, shop.name, W - 180, 76, 40); ctx.fillText(shop.name, W / 2, 140);
      ctx.fillStyle = goldFill(ctx, theme, 200, W - 200); fitFont(ctx, headline, W - 220, 64, 36); ctx.fillText(headline, W / 2, 222);
      const box = 800; const bx = (W - box) / 2; const by = 262;
      ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 40; ctx.fillStyle = '#ffffff'; roundRect(ctx, bx, by, box, box, 40); ctx.fill(); ctx.restore();
      const pad = quietZone(box, qr);
      drawQr(ctx, qr, bx + pad, by + pad, box - pad * 2, theme, icon);
      ctx.fillStyle = theme.sub; ctx.font = '700 36px Outfit, system-ui, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
      ctx.fillText(`${t('qrChipMenu')}  ·  ${t('qrChipReview')}`, W / 2, 1128);
      return canvas;
    }
    ctx.save(); ctx.fillStyle = theme.chip; ctx.beginPath(); ctx.arc(W / 2, 214, 82, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 5; ctx.strokeStyle = theme.frame; ctx.stroke(); ctx.restore();
    ctx.font = `88px ${EMOJI_FONT}`; ctx.textBaseline = 'middle'; ctx.fillText(icon, W / 2, 220); ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = theme.text;
    const nameSize = fitFont(ctx, shop.name, W - 240, 96, 56);
    if (ctx.measureText(shop.name).width > W - 240) {
      ctx.font = `900 60px Outfit, system-ui, sans-serif`;
      wrapText(ctx, shop.name, W - 240, 2).forEach((line, i) => ctx.fillText(line, W / 2, 372 + i * 66));
    } else ctx.fillText(shop.name, W / 2, 380 + (96 - nameSize) / 3);
    const place = [shop.area, shop.district].filter(Boolean).join(', ');
    if (place) { ctx.fillStyle = theme.sub; ctx.font = '600 34px Outfit, system-ui, sans-serif'; ctx.fillText(`📍 ${place}`, W / 2, 470); }
    ctx.fillStyle = goldFill(ctx, theme, W / 2 - 90, W / 2 + 90); roundRect(ctx, W / 2 - 90, 500, 180, 6, 3); ctx.fill();
    ctx.fillStyle = goldFill(ctx, theme, 140, W - 140); fitFont(ctx, headline.toUpperCase(), W - 220, 108, 60); ctx.fillText(headline.toUpperCase(), W / 2, 620);
    ctx.fillStyle = theme.sub; ctx.font = '600 44px Outfit, system-ui, sans-serif'; ctx.fillText(t('qrSubDefault'), W / 2, 684);
    const box = 728; const bx = (W - box) / 2; const by = 728;
    ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.4)'; ctx.shadowBlur = 50; ctx.shadowOffsetY = 16; ctx.fillStyle = '#ffffff'; roundRect(ctx, bx, by, box, box, 40); ctx.fill(); ctx.restore();
    ctx.lineWidth = 4; ctx.strokeStyle = theme.frame; roundRect(ctx, bx - 12, by - 12, box + 24, box + 24, 50); ctx.stroke();
    const pad = quietZone(box, qr);
    drawQr(ctx, qr, bx + pad, by + pad, box - pad * 2, theme, icon);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const chips = [t('qrChipMenu'), t('qrChipReview'), ...(shop.offer_count || shop.offers?.length ? [t('qrChipOffers')] : [])];
    ctx.font = '800 34px Outfit, system-ui, sans-serif';
    const widths = chips.map((chip) => ctx.measureText(chip).width + 64);
    let cx = (W - (widths.reduce((a, b) => a + b, 0) + (chips.length - 1) * 22)) / 2;
    chips.forEach((chip, i) => {
      ctx.fillStyle = theme.chip; roundRect(ctx, cx, 1500, widths[i], 72, 36); ctx.fill();
      ctx.lineWidth = 2; ctx.strokeStyle = theme.chipLine; ctx.stroke();
      ctx.fillStyle = theme.text; ctx.fillText(chip, cx + widths[i] / 2, 1537);
      cx += widths[i] + 22;
    });
    if (options.phone && shop.phone) { ctx.fillStyle = theme.text; ctx.font = '800 40px Outfit, system-ui, sans-serif'; ctx.fillText(`📞 ${shop.phone.replace(/^(\d{5})(\d{5})$/, '$1 $2')}`, W / 2, 1622); }
    ctx.fillStyle = theme.sub; ctx.font = '600 24px Outfit, system-ui, sans-serif'; ctx.fillText('RightOffers · RightConnect', W / 2, 1672);
    return canvas;
  }
  function saveBlob(blob, name) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  }
  async function qrCardSheet(shop) {
    const keys = Object.keys(QR_THEMES);
    const sheet = openSheet(`<h2>${esc(t('qrCardTitle'))} · ${esc(shop.name)}</h2><p>${esc(t('qrCardHelp'))}</p>
      <div class="qr-maker"><div class="qr-preview"><canvas aria-label="${esc(t('qrCardTitle'))}"></canvas></div>
        <div class="qr-controls">
          <div class="field"><span>${esc(t('qrStyle'))}</span><div class="chip-row" data-qr-themes>${keys.map((key, i) => `<button type="button" data-theme-key="${key}" aria-pressed="${i === 0}"><i class="swatch sw-${key}"></i>${esc(t(`qrTheme${key[0].toUpperCase()}${key.slice(1)}`))}</button>`).join('')}</div></div>
          <div class="field"><span>${esc(t('qrFormat'))}</span><div class="chip-row" data-qr-formats><button type="button" data-format="table" aria-pressed="true">${esc(t('qrFormatTable'))}</button><button type="button" data-format="sticker" aria-pressed="false">${esc(t('qrFormatSticker'))}</button></div></div>
          <div class="field"><label for="qr-headline">${esc(t('qrHeadline'))}</label><input id="qr-headline" maxlength="24" value="${esc(t('qrHeadlineDefault'))}"></div>
          <label class="qr-check"><input type="checkbox" data-qr-phone checked> ${esc(t('qrShowPhone'))}</label>
          <p class="error" hidden></p>
          <div class="actions"><button class="pill-btn glow" type="button" data-qr-png disabled>${esc(t('qrDownloadPng'))}</button><button class="pill-btn" type="button" data-qr-pdf disabled>${esc(t('qrDownloadPdf'))}</button></div>
          <p class="qr-link nums">🔗 ${esc(qrLink(shop))}</p>
        </div></div>`);
    $('.sheet', sheet).classList.add('wide');
    const canvas = $('canvas', sheet);
    const errorBox = $('.error', sheet);
    const options = { theme: keys[0], format: 'table', headline: t('qrHeadlineDefault'), phone: true };
    let qr = null;
    const draw = () => { if (qr) drawQrCard(canvas, shop, qr, options); };
    try {
      const make = await loadQrLib();
      qr = make(0, 'H');
      qr.addData(qrLink(shop));
      qr.make();
      draw();
      $$('[data-qr-png], [data-qr-pdf]', sheet).forEach((button) => { button.disabled = false; });
    } catch (problem) { errorBox.textContent = errorText(problem); errorBox.hidden = false; return; }
    const pick = (group, attr, key) => { $$(`[${attr}]`, $(group, sheet)).forEach((button) => button.setAttribute('aria-pressed', String(button.getAttribute(attr) === key))); };
    $('[data-qr-themes]', sheet).addEventListener('click', (event) => { const b = event.target.closest('[data-theme-key]'); if (!b) return; options.theme = b.dataset.themeKey; pick('[data-qr-themes]', 'data-theme-key', options.theme); draw(); });
    $('[data-qr-formats]', sheet).addEventListener('click', (event) => { const b = event.target.closest('[data-format]'); if (!b) return; options.format = b.dataset.format; pick('[data-qr-formats]', 'data-format', options.format); draw(); });
    $('#qr-headline', sheet).addEventListener('input', (event) => { options.headline = event.target.value; draw(); });
    $('[data-qr-phone]', sheet).addEventListener('change', (event) => { options.phone = event.target.checked; draw(); });
    const fileName = (ext) => `${shop.slug}-table-qr${options.format === 'sticker' ? '-sticker' : ''}.${ext}`;
    $('[data-qr-png]', sheet).addEventListener('click', async (event) => {
      const button = event.currentTarget; const label = button.textContent;
      button.disabled = true; button.textContent = t('qrMaking');
      const png = await toBlob(canvas, 'image/png');
      button.disabled = false; button.textContent = label;
      if (png) saveBlob(png, fileName('png')); else toast(t('qrFailed'), true);
    });
    $('[data-qr-pdf]', sheet).addEventListener('click', async (event) => {
      const button = event.currentTarget; const label = button.textContent;
      button.disabled = true; button.textContent = t('qrMaking');
      try {
        const { PDFDocument } = await loadPdfLib();
        const doc = await PDFDocument.create();
        const image = await doc.embedPng(new Uint8Array(await (await toBlob(canvas, 'image/png')).arrayBuffer()));
        // A6 table card (105 × 148 mm) or a 100 mm square sticker, in PDF points.
        const [w, h] = options.format === 'sticker' ? [283.46, 283.46] : [297.64, 419.53];
        doc.addPage([w, h]).drawImage(image, { x: 0, y: 0, width: w, height: h });
        saveBlob(new Blob([await doc.save()], { type: 'application/pdf' }), fileName('pdf'));
      } catch (_) { toast(t('qrFailed'), true); }
      button.disabled = false; button.textContent = label;
    });
  }

  // Customer: the page the table QR opens (no login). Menu always; review when the shop's QR plan is on.
  async function openQrPage(slug) {
    const root = $('#view-qr');
    root.innerHTML = '<div class="qr-page"><div class="skeleton" style="height:320px;margin-top:18px" aria-hidden="true"></div></div>';
    try { state.qr = await api(`/offers/qr/${encodeURIComponent(slug)}`); } catch (problem) {
      root.innerHTML = `<div class="qr-page"><div class="oo-empty"><strong>${esc(t('qrNotActive'))}</strong></div><a class="qr-more" href="/pages/offers.html">${esc(t('qrMoreOffers'))}</a></div>`;
      return;
    }
    const key = `oor-scan-${slug}`;
    let counted = false;
    try { counted = Boolean(sessionStorage.getItem(key)); sessionStorage.setItem(key, '1'); } catch (_) { /* Count it anyway. */ }
    if (!counted) trackShop(slug, 'scan');
    renderQrPage(new URLSearchParams(location.search).get('go'));
  }
  function renderQrPage(panel) {
    const shop = state.qr;
    const root = $('#view-qr');
    const wa = shop.whatsapp || shop.phone;
    const pages = shop.menu.length;
    root.innerHTML = `<div class="qr-page">
      <div class="qr-hero"><span class="mc-icon" aria-hidden="true">${CATEGORY_ICONS[shop.category] || '🏪'}</span>
        <h1>${esc(shop.name)}</h1><p class="sub">📍 ${esc([shop.area, shop.district].filter(Boolean).join(', ') || shop.address)}</p>
        <p class="qr-welcome">${esc(t('qrWelcome'))}</p></div>
      ${shop.last_winner ? `<div class="qr-winner">${esc(t('qrWinner', { p: shop.last_winner.prize, n: shop.last_winner.name || t('qrWinnerAnon'), b: shop.last_winner.bill_hint }))}</div>` : ''}
      ${shop.draw && shop.reviews_open ? `<button type="button" class="qr-draw-banner" data-qr-go="review"><span class="qdb-gift" aria-hidden="true">🎁</span>
        <span><strong>${esc(t('qrDrawBanner', { p: shop.draw.prize }))}</strong><small>${esc(t('qrDrawBannerHelp', { d: fmtDate(shop.draw.ends_at) }))}</small></span></button>` : ''}
      <div class="qr-choices n${1 + (shop.reviews_open ? 1 : 0) + (shop.loyalty ? 1 : 0)}">
        <button type="button" class="qr-choice" data-qr-go="menu" aria-pressed="false"><span class="qc-icon" aria-hidden="true">📖</span><strong>${esc(t('qrSeeMenu'))}</strong><small>${esc(pages ? t('qrMenuPages', { n: pages }) : t('qrNoMenuYet'))}</small></button>
        ${shop.reviews_open ? `<button type="button" class="qr-choice${shop.draw ? ' gold' : ''}" data-qr-go="review" aria-pressed="false"><span class="qc-icon" aria-hidden="true">⭐</span><strong>${esc(t('qrRate'))}</strong><small>${esc(shop.draw ? t('qrRateDraw') : t('qrRateSmall'))}</small></button>` : ''}
        ${shop.loyalty ? `<button type="button" class="qr-choice gold" data-qr-go="loyalty" aria-pressed="false"><span class="qc-icon" aria-hidden="true">🎟️</span><strong>${esc(t('loyCardBtn').replace('🎟️ ', ''))}</strong><small>${esc(tiersText(shop.loyalty))}</small></button>` : ''}
      </div>
      <div id="qr-panel" class="qr-panel-body"></div>
      <div class="qr-contact actions">
        <a class="pill-btn" href="tel:+91${esc(shop.phone)}" data-track="call">📞 ${esc(t('call'))}</a>
        <a class="pill-btn" href="https://wa.me/91${esc(wa)}" target="_blank" rel="noopener" data-track="whatsapp">💬 ${esc(t('whatsapp'))}</a>
        ${safeUrl(shop.maps_url) ? `<a class="pill-btn" href="${esc(safeUrl(shop.maps_url))}" target="_blank" rel="noopener" data-track="maps">🧭 ${esc(t('maps'))}</a>` : ''}
        ${safeUrl(shop.order_url) ? `<a class="pill-btn" href="${esc(safeUrl(shop.order_url))}" target="_blank" rel="noopener nofollow">🛒 ${esc(t('orderOnline'))}</a>` : ''}
      </div>
      ${shop.offer_count ? `<div class="actions" style="justify-content:center"><button class="pill-btn glow" type="button" data-shop="${esc(shop.slug)}">${esc(t('qrOffersToday', { n: shop.offer_count }))}</button></div>` : ''}
      <a class="qr-more" href="/pages/offers.html">${esc(t('qrMoreOffers'))}</a></div>`;
    $$('[data-track]', root).forEach((link) => link.addEventListener('click', () => trackShop(shop.slug, link.dataset.track)));
    if (panel === 'draw') panel = 'review';
    if (panel === 'stamp') panel = 'loyalty';
    if (panel === 'menu' || panel === 'review' || panel === 'loyalty') showQrPanel(panel, false);
  }
  function showQrPanel(name, scroll = true) {
    const shop = state.qr;
    const box = $('#qr-panel');
    if (!shop || !box) return;
    $$('.qr-choice[data-qr-go]').forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.qrGo === name)));
    if (name === 'review' && shop.reviews_open) { box.innerHTML = reviewFormHtml(shop); wireReviewForm(box, shop); }
    else if (name === 'loyalty' && shop.loyalty) loyaltyPanel(box, shop);
    else box.innerHTML = qrMenuHtml(shop);
    if (scroll) box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  // ---------- loyalty: the customer's own cards (Google sign-in) ----------
  async function loadMyCards(force = false) {
    if (!state.session) return [];
    if (!state.myCards || force) state.myCards = await api('/offers/loyalty/cards', { auth: true });
    return state.myCards;
  }
  function loyChartHtml(mode, months) {
    const top = Math.max(...months.map((m) => m.amount), 1);
    return `<div class="loy-chart" role="img" aria-label="${esc(t('loyMonthly'))}">${months.map((m) => {
      const label = new Date(`${m.month}-01T00:00`).toLocaleDateString('en-IN', { month: 'short' });
      return `<div class="loy-col"><span class="loy-val">${m.amount ? esc(mode === 'visits' ? String(m.amount) : `₹${m.amount >= 1000 ? `${(m.amount / 1000).toFixed(m.amount >= 10000 ? 0 : 1)}k` : m.amount}`) : ''}</span>
        <i style="height:${Math.round((m.amount / top) * 100)}%"></i><small>${esc(label)}</small></div>`;
    }).join('')}</div>`;
  }
  function myCardHtml(card, { withShop = true } = {}) {
    const mode = card.mode || 'spend';
    const nextNeed = card.next?.need || card.ready.at(-1)?.need || 1;
    const percent = card.next ? Math.min(100, Math.round((card.balance / nextNeed) * 100)) : 100;
    const sixMonths = card.months.reduce((sum, m) => sum + m.amount, 0);
    return `<article class="loy-card${card.ready.length ? ' ready' : ''}" data-my-card="${esc(card.id)}">
      ${withShop ? `<div class="loy-card-head"><span class="mc-icon" aria-hidden="true">${CATEGORY_ICONS[card.shop.category] || '🏪'}</span>
        <div><strong>${esc(card.shop.name)}</strong><small>📍 ${esc([card.shop.area, card.shop.district].filter(Boolean).join(', '))}</small></div>
        <button class="pill-btn small ghost" type="button" data-shop="${esc(card.shop.slug)}">${esc(t('loyOpenShop'))}</button></div>` : ''}
      <div class="loy-balance"><strong>${esc(loyAmount(mode, card.balance))}</strong><span>${esc(t(mode === 'visits' ? 'loyBalanceVisits' : 'loyBalanceSpend'))}</span></div>
      ${card.tiers.length ? `<div class="loy-bar" aria-hidden="true"><i style="width:${percent}%"></i></div>
        <p class="loy-goal${card.ready.length ? ' ready' : ''}">${esc(loyGoalText(mode, card))}</p>
        ${card.ready.length ? `<p class="nums">${esc(t('loyShowAtCounter'))}</p>` : ''}
        <div class="loy-tiers">${card.tiers.map((tier) => `<span class="${card.balance >= tier.need ? 'on' : ''}">${card.balance >= tier.need ? '✓' : '🎁'} ${esc(loyAmount(mode, tier.need))} · ${esc(tier.reward)}</span>`).join('')}</div>`
        : `<p class="nums">${esc(t('loyClosed'))}</p>`}
      ${card.open ? '' : card.tiers.length ? `<p class="nums">${esc(t('loyClosed'))}</p>` : ''}
      <details class="loy-more"><summary>${esc(t('loyMonthly'))} · ${esc(loyAmount(mode, sixMonths))} ${esc(t(mode === 'visits' ? 'loyTotalVisits' : 'loyTotalSpend'))}</summary>
        ${loyChartHtml(mode, card.months)}
        ${card.recent.length ? `<h4>${esc(t('loyRecent'))}</h4><div class="loy-entries">${card.recent.map((entry) => `<div class="loy-entry ${entry.kind}"><span>${esc(loyEntryText(mode, entry))}</span><time>${esc(shortTime(entry.created_at))}</time></div>`).join('')}</div>` : ''}
        <p class="nums">📞 ${esc(card.mobile)} · ${esc(t('loyaltyExpiry'))}</p>
        <button class="link-btn" type="button" data-my-leave="${esc(card.id)}">${esc(t('loyLeave'))}</button></details>
    </article>`;
  }
  async function leaveMyCard(cardId) {
    const card = state.myCards?.find((item) => item.id === cardId);
    if (!card || !confirm(t('loyConfirmLeave', { s: card.shop.name }))) return false;
    await api(`/offers/loyalty/cards/${cardId}`, { method: 'DELETE', auth: true });
    state.myCards = state.myCards.filter((item) => item.id !== cardId);
    toast(t('loyLeft'));
    return true;
  }
  // Shop page sheet or table-QR panel: sign in → create the card (mobile + name) → show it.
  async function loyaltyPanel(host, shop) {
    const loyalty = shop.loyalty;
    const intro = `<h2 class="qr-panel-title">${esc(t('loyJoinTitle', { s: shop.name }))}</h2><p class="nums">${esc(t('loyJoinHelp'))}</p>
      <div class="loy-tiers">${loyalty.tiers.map((tier) => `<span>🎁 ${esc(loyAmount(loyalty.mode, tier.need))} · ${esc(tier.reward)}</span>`).join('')}</div>`;
    if (!state.session) {
      host.innerHTML = `${intro}<p class="nums">${esc(t('loySignInHelp'))}</p><button class="pill-btn glow" type="button" data-loy-signin style="width:100%">${esc(t('loySignIn'))}</button>`;
      $('[data-loy-signin]', host).addEventListener('click', () => {
        // Come back to this panel after Google sign-in.
        if (state.view === 'qr') history.replaceState(null, '', `${location.pathname}?qr=${encodeURIComponent(shop.slug)}&go=loyalty`);
        signIn();
      });
      return;
    }
    host.innerHTML = '<div class="skeleton" style="height:160px" aria-hidden="true"></div>';
    let cards;
    try { cards = await loadMyCards(true); } catch (problem) { host.innerHTML = `<p class="error">${esc(errorText(problem))}</p>`; return; }
    const mine = cards.find((card) => card.shop.slug === shop.slug);
    const wire = () => $('[data-my-leave]', host)?.addEventListener('click', async (event) => {
      try { if (await leaveMyCard(event.currentTarget.dataset.myLeave)) loyaltyPanel(host, shop); } catch (problem) { toast(errorText(problem), true); }
    });
    if (mine) { host.innerHTML = `<h2 class="qr-panel-title">${esc(t('loyJoinTitle', { s: shop.name }))}</h2>${myCardHtml(mine, { withShop: false })}`; wire(); return; }
    const name = state.session.user?.user_metadata?.full_name || state.session.user?.user_metadata?.name || '';
    const useVerified = state.waSignin;
    host.innerHTML = `${intro}<form class="rate-form" novalidate>
      ${useVerified ? `<p class="nums">${esc(t('loyVerifiedUse', { m: verifiedMobile() ? ` (+91 ${verifiedMobile()})` : '' }))}</p>` : ''}
      <div class="row2">${useVerified ? '' : `<div class="field"><label for="loy-mobile">${esc(t('loyMobile'))}</label><input id="loy-mobile" name="mobile" type="tel" inputmode="numeric" maxlength="14" autocomplete="tel-national" placeholder="98XXXXXXXX" required></div>`}
        <div class="field"><label for="loy-name">${esc(t('loyName'))}</label><input id="loy-name" name="name" maxlength="40" autocomplete="name" value="${esc(name.slice(0, 40))}"></div></div>
      <label class="qr-check lucky-consent"><input type="checkbox" name="consent"> <span>${esc(t('loyConsent', { s: shop.name }))}</span></label>
      <p class="error" hidden></p>
      <button class="pill-btn glow" type="submit" style="width:100%;margin-top:12px">${esc(t('loyJoin'))}</button></form>`;
    const form = $('form', host);
    const errorBox = $('.error', form);
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const fail = (message) => { errorBox.textContent = message; errorBox.hidden = false; };
      const mobile = useVerified ? null : cleanMobile(form.mobile.value.trim());
      if (!useVerified && !validMobile(mobile)) return fail(t('luckyNeedMobile'));
      if (!form.consent.checked) return fail(t('luckyConsentNeeded'));
      const submit = $('button[type=submit]', form);
      submit.disabled = true; submit.textContent = t('loyJoining');
      try {
        const card = await api('/offers/loyalty/cards', { method: 'POST', auth: true, body: { shop: shop.slug, mobile, name: form.name.value.trim() } });
        state.myCards = [card, ...(state.myCards || []).filter((item) => item.id !== card.id)];
        toast(t('loyJoined'));
        host.innerHTML = `<h2 class="qr-panel-title">${esc(t('loyJoinTitle', { s: shop.name }))}</h2><p class="draw-prize">${esc(t('loyJoined'))}</p>${myCardHtml(card, { withShop: false })}`;
        wire();
      } catch (problem) {
        submit.disabled = false; submit.textContent = t('loyJoin');
        fail(errorText(problem));
      }
    });
  }
  async function renderMyCards() {
    const root = $('#view-cards');
    const head = `<div class="page-head"><h1>${esc(t('loyMyTitle'))}</h1><p class="nums">${esc(t('loyMySub'))}</p></div>`;
    if (!state.session) {
      root.innerHTML = `${head}<div class="oo-empty"><strong>${esc(t('loyMySignIn'))}</strong><p>${esc(t('loySignInHelp'))}</p>
        <div class="actions" style="justify-content:center"><button class="pill-btn glow" type="button" data-loy-signin>${esc(t('google'))}</button></div></div>`;
      $('[data-loy-signin]', root).addEventListener('click', () => signIn());
      return;
    }
    root.innerHTML = `${head}<div class="skeleton" style="height:220px" aria-hidden="true"></div>`;
    let cards;
    try { cards = await loadMyCards(true); } catch (problem) { root.innerHTML = `${head}<p class="error">${esc(errorText(problem))}</p>`; return; }
    const ready = cards.filter((card) => card.ready.length).length;
    root.innerHTML = `${head}${ready ? `<div class="qr-winner">${esc(t('loyMyReady', { n: ready }))}</div>` : ''}
      ${cards.length ? `<div class="loy-grid">${cards.map((card) => myCardHtml(card)).join('')}</div>` : `<div class="oo-empty">${esc(t('loyMyEmpty'))}</div>`}`;
    $$('[data-my-leave]', root).forEach((button) => button.addEventListener('click', async () => {
      try { if (await leaveMyCard(button.dataset.myLeave)) renderMyCards(); } catch (problem) { toast(errorText(problem), true); }
    }));
  }
  function qrMenuHtml(shop) {
    if (!shop.menu.length) return `<div class="oo-empty">${esc(t('qrMenuEmpty'))}</div>`;
    return `<h2 class="qr-panel-title">📖 ${esc(t('menu'))}</h2>${shop.menu.some((page) => page.kind === 'image') ? `<p class="nums">${esc(t('qrTapZoom'))}</p>` : ''}
      <div class="qr-menu">${shop.menu.map((page, i) => page.kind === 'pdf'
        ? `<a class="qr-menu-pdf" href="${esc(safeUrl(page.url))}" target="_blank" rel="noopener">${menuCoverHtml(shop, page)}</a>`
        : `<a href="${esc(safeUrl(page.url))}" target="_blank" rel="noopener"><img src="${esc(safeUrl(page.url))}" alt="${esc(t('qrMenuPage', { n: i + 1 }))}" loading="${i < 2 ? 'eager' : 'lazy'}" decoding="async"></a>`).join('')}</div>`;
  }
  // Under the review: while a lucky draw runs, bill number + mobile enter it (rating + review + bill + mobile are all
  // needed); otherwise the mobile only joins the shop's offers list. Both need the consent tick.
  function reviewExtraHtml(shop) {
    const draw = shop.draw;
    return `<div class="rate-extra${draw ? ' lucky' : ''}">
      <div class="rate-extra-head"><span aria-hidden="true">${draw ? '🎁' : '📲'}</span><div>
        <strong>${esc(draw ? t('rateDrawTitle', { p: draw.prize }) : t('rateOffersTitle', { s: shop.name }))}</strong>
        <small>${esc(draw ? t('rateDrawHelp', { d: fmtDate(draw.ends_at) }) : t('rateOffersHelp'))}</small></div></div>
      ${draw?.details ? `<p class="lucky-details">${esc(draw.details)}</p>` : ''}
      ${draw && state.waSignin ? `<p class="nums">${esc(t('luckyVerifiedUse'))}</p>` : ''}
      <div class="row2">${draw ? `<div class="field"><label for="rate-bill">${esc(t('luckyBill'))}</label><input id="rate-bill" name="bill_no" maxlength="24" autocomplete="off" autocapitalize="characters" placeholder="${esc(t('luckyBillPh'))}"></div>` : ''}
        <div class="field"><label for="rate-mobile">${esc(t('luckyMobile'))}${draw ? '' : ` ${esc(t('optional'))}`}</label><input id="rate-mobile" name="mobile" type="tel" inputmode="numeric" maxlength="14" autocomplete="tel-national" placeholder="98XXXXXXXX" value="${esc(draw && state.waSignin ? verifiedMobile() : '')}"></div></div>
      <label class="qr-check lucky-consent"><input type="checkbox" name="consent"> <span>${esc(t('rateConsent', { s: shop.name }))}</span></label></div>`;
  }
  const cleanMobile = (value) => value.replace(/[\s-]/g, '');
  const validMobile = (value) => /^(\+?91|0)?[6-9]\d{9}$/.test(cleanMobile(value));
  // What is wrong with the optional part, or null. During a draw: either leave bill + mobile empty, or give everything.
  function reviewExtraProblem(shop, form) {
    const mobile = form.mobile.value.trim();
    const bill = form.bill_no ? form.bill_no.value.trim() : '';
    if (shop.draw && (bill || mobile)) {
      if (form.comment.value.trim().length < 10) return t('rateDrawNeedReview');
      if (!bill) return t('luckyNeedBill');
      if (!validMobile(mobile)) return t('luckyNeedMobile');
    } else if (mobile && !validMobile(mobile)) return t('luckyNeedMobile');
    if (mobile && !form.consent.checked) return t('luckyConsentNeeded');
    return null;
  }
  function reviewFormHtml(shop) {
    const labels = t('rateLabels').split('|');
    return `<form class="rate-form" novalidate><h2 class="qr-panel-title">${esc(t('rateTitle'))}</h2>
      <div class="stars-pick" role="radiogroup" aria-label="${esc(t('rateTitle'))}">${labels.map((label, i) => `<button type="button" role="radio" aria-checked="false" data-star="${i + 1}" aria-label="${i + 1} · ${esc(label)}">★</button>`).join('')}</div>
      <p class="star-label" aria-live="polite">&nbsp;</p>
      <div class="rate-tags">${t('rateTags').split('|').map((tag) => `<button type="button" data-rate-tag aria-pressed="false">${esc(tag)}</button>`).join('')}</div>
      <div class="field"><label for="rate-comment">${esc(shop.draw ? t('rateCommentDraw') : t('rateComment'))}</label><textarea id="rate-comment" name="comment" maxlength="400" rows="3"></textarea></div>
      <div class="field"><label for="rate-name">${esc(t('rateName'))}</label><input id="rate-name" name="name" maxlength="40" autocomplete="given-name"></div>
      ${reviewExtraHtml(shop)}
      <p class="error" hidden></p>
      <button class="pill-btn glow rate-send" type="submit">${esc(t('rateSend'))}</button>
      <p class="nums" style="text-align:center;margin-top:10px">${esc(t('ratePrivate'))}</p></form>`;
  }
  function wireReviewForm(box, shop) {
    const form = $('form', box);
    const labels = t('rateLabels').split('|');
    const errorBox = $('.error', form);
    let rating = 0;
    form.addEventListener('click', (event) => {
      const star = event.target.closest('[data-star]');
      const tag = event.target.closest('[data-rate-tag]');
      if (star) {
        rating = Number(star.dataset.star);
        $$('[data-star]', form).forEach((button) => {
          button.classList.toggle('on', Number(button.dataset.star) <= rating);
          button.setAttribute('aria-checked', String(Number(button.dataset.star) === rating));
        });
        $('.star-label', form).textContent = labels[rating - 1];
        errorBox.hidden = true;
      } else if (tag) tag.setAttribute('aria-pressed', String(tag.getAttribute('aria-pressed') !== 'true'));
    });
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!rating) { errorBox.textContent = t('rateChoose'); errorBox.hidden = false; return; }
      const extraError = reviewExtraProblem(shop, form);
      if (extraError) { errorBox.textContent = extraError; errorBox.hidden = false; return; }
      const mobile = cleanMobile(form.mobile.value.trim());
      const bill = form.bill_no ? form.bill_no.value.trim() : '';
      const tags = $$('[data-rate-tag][aria-pressed="true"]', form).map((tag) => tag.textContent.trim());
      const text = form.comment.value.trim();
      const comment = [tags.join(' · '), text].filter(Boolean).join(' — ').slice(0, 500);
      const submit = $('button[type=submit]', form);
      submit.disabled = true; submit.textContent = t('rateSending');
      try {
        const result = await api(`/offers/qr/${encodeURIComponent(shop.slug)}/reviews`, { method: 'POST', body: {
          rating, comment, name: form.name.value.trim(), device: deviceId(), bill_no: bill || null, mobile: mobile || null, consent: Boolean(mobile && form.consent.checked) } });
        box.innerHTML = `<div class="rate-done"><span class="rate-done-icon" aria-hidden="true">${result.draw_entered ? '🎉' : '🙏'}</span><h2>${esc(t('rateThanks', { s: shop.name }))}</h2>
          ${result.draw_entered ? `<div class="rate-entered"><strong>${esc(t('rateEntered', { b: result.bill_no }))}</strong><small>${esc(t('rateEnteredHelp', { d: fmtDate(result.draw_ends_at) }))}</small></div>`
            : result.contact_saved ? `<p>${esc(t('rateContactSaved', { s: shop.name }))}</p>` : ''}
          ${result.google_review_url && safeUrl(result.google_review_url) ? `<p>${esc(t('rateGoogleHelp'))}</p><a class="pill-btn glow" href="${esc(safeUrl(result.google_review_url))}" target="_blank" rel="noopener">${esc(t('rateGoogle'))}</a>` : ''}
          <div class="actions" style="justify-content:center"><button class="pill-btn" type="button" data-qr-go="menu">📖 ${esc(t('qrSeeMenu'))}</button></div></div>`;
      } catch (problem) {
        submit.disabled = false; submit.textContent = t('rateSend');
        errorBox.textContent = errorText(problem); errorBox.hidden = false;
      }
    });
  }

  // ---------- events ----------
  function viewerList() {
    return state.view === 'shop' && state.shop ? state.shop.offers : state.offers;
  }
  document.addEventListener('click', (event) => {
    const dot = event.target.closest('[data-shot]');
    if (dot) {
      const strip = dot.closest('.poster, .stage')?.querySelector('.shots');
      if (strip) {
        $$('i', dot.parentElement).forEach((item) => item.classList.toggle('on', item === dot));
        strip.scrollTo({ left: strip.clientWidth * Number(dot.dataset.shot), behavior: 'smooth' });
      }
      return;
    }
    // The publish preview card is for looking only (its swipe dots are handled above).
    if (event.target.closest('.preview-card')) return;
    const target = event.target.closest('button, a, label, [data-open], [data-video]');
    if (!target) return;
    const data = target.dataset;
    if (data.open) {
      const offer = findOffer(data.open);
      if (offer) openViewer(offer, target.closest('#spotlight') && state.spotlight ? state.spotlight : viewerList());
    } else if (data.shop) {
      event.preventDefault();
      closeSheet();
      openShop(data.shop);
    } else if (data.like) vote(data.like, 1, target);
    else if (data.dislike) vote(data.dislike, -1, target);
    else if (data.share) { const offer = findOffer(data.share); if (offer) shareOffer(offer); }
    else if (data.videoLike) likeVideo(data.videoLike, target);
    else if (data.videoShare) { const video = findVideo(data.videoShare) || ownerVideo(data.videoShare); if (video) shareVideo(video); }
    else if (data.report) openReport(data.report);
    else if (data.coupon) {
      navigator.clipboard?.writeText(data.coupon).then(() => toast(t('copied')), () => toast(data.coupon));
      if (state.viewer) track('click', [state.viewer.offer.id]);
    } else if (data.goto) {
      if (target.tagName === 'A') event.preventDefault();
      if (data.goto === 'back') history.back();
      else {
        showView(data.goto);
        const hash = target.tagName === 'A' ? new URL(target.href).hash : '';
        if (hash) requestAnimationFrame(() => $(hash)?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
      }
    } else if (data.video) { const video = findVideo(data.video) || ownerVideo(data.video); if (video) playVideo(video); }
    else if (data.step) stepViewer(Number(data.step));
    else if ('viewerClose' in data) closeViewer();
    else if (data.tab) {
      state.tab = data.tab;
      renderFilters();
      $('#spotlight').hidden = data.tab !== 'trending' || !plainFeed();
      loadOffers(true);
    } else if ('cat' in data) {
      if (target.closest('#shop-chips')) { state.shopCategory = data.cat; renderFilters(); loadShops(true); }
      else { state.category = data.cat; state.product = ''; renderFilters(); $('#spotlight').hidden = true; loadOffers(true); }
    } else if ('topRated' in data) {
      state.shopTopRated = !state.shopTopRated;
      renderFilters();
      loadShops(true);
    } else if ('deal' in data || 'minPct' in data) {
      // Deal-type chip (one at a time) or minimum discount; "All deals" clears both.
      if ('minPct' in data) { const pct = Number(data.minPct); state.minDiscount = state.minDiscount === pct ? 0 : pct; }
      else if (!data.deal) { state.deal = ''; state.minDiscount = 0; }
      else state.deal = state.deal === data.deal ? '' : data.deal;
      renderFilters();
      $('#spotlight').hidden = !plainFeed() || state.tab !== 'trending';
      loadOffers(true);
    } else if ('product' in data) {
      // From the product chip row, or a tag in the offer viewer (which also picks that shop's category).
      state.product = data.product;
      if (data.productCat) { state.category = data.productCat; closeViewer(); if (state.view !== 'offers') showView('offers'); }
      renderFilters();
      $('#spotlight').hidden = !plainFeed() || state.tab !== 'trending';
      loadOffers(true);
      if (data.productCat) $('#chips')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    } else if ('newShop' in data) shopForm(null);
    else if (data.editShop) shopForm(ownerShop(data.editShop));
    else if (data.newOffer) { state.payNext = 'payNext' in data; offerForm(ownerShop(data.newOffer)); }
    else if (data.editOffer) { const shop = ownerShop(data.shopId); offerForm(shop, shop.offers.find((offer) => offer.id === data.editOffer)); }
    else if (data.buy) buy(data.buy);
    else if (data.boost) buy(data.shopId, 'boost', data.boost);
    else if (data.extend) extendOffer(data.shopId, data.extend);
    else if (data.today) setToday(data.offerId, data.today);
    else if (data.pause) ownerAction(() => api(`/offers/owner/offers/${data.pause}/pause`, { method: 'PUT', auth: true, body: { paused: data.paused === 'true' } }));
    else if (data.delImage) { if (confirm(t('confirmImage'))) ownerAction(() => api(`/offers/owner/offers/${data.offerId}/images/${data.delImage}`, { method: 'DELETE', auth: true })); }
    else if (data.posterMaker) posterMakerSheet(ownerShop(data.posterMaker));
    else if (data.analytics) analyticsSheet(ownerShop(data.analytics));
    else if (data.draftResume) resumeDraft(ownerShop(data.draftResume));
    else if ('draftDiscard' in data) { if (confirm(t('confirmDiscard'))) { clearDraft(); renderBusiness(); } }
    else if (data.grant) grantForm(ownerShop(data.grant));
    else if (data.grantQr) grantForm(ownerShop(data.grantQr), 'qr');
    else if (data.qrTrial) startQrTrial(data.qrTrial, target);
    else if (data.qrBuy) buy(data.qrBuy, 'qr');
    else if (data.qrCard) qrCardSheet(ownerShop(data.qrCard));
    else if (data.reviews) openReviews(ownerShop(data.reviews));
    else if (data.qrGo) showQrPanel(data.qrGo);
    else if (data.drawNew) drawForm(ownerShop(data.drawNew));
    else if (data.contacts) openContacts(ownerShop(data.contacts));
    else if (data.loyaltyEdit) loyaltyForm(ownerShop(data.loyaltyEdit));
    else if (data.loyaltyList) openLoyalty(ownerShop(data.loyaltyList));
    else if ('verifyShop' in data) ensureMobile('signInOwner').then((mobile) => { if (mobile) { state.dashboard = null; renderBusiness(); } });
    else if (data.redeemCode) getRedeemCode(data.redeemCode, target);
    else if (data.redeem) { const shop = ownerShop(data.shopId); openRedemptions(shop, shop.offers.find((offer) => offer.id === data.redeem)); }
    else if (data.drawEntries) openDrawEntries(data.drawEntries);
    else if (data.drawPick) pickWinner(data.drawPick, false);
    else if (data.drawRedraw) pickWinner(data.drawRedraw, true);
    else if (data.drawCancel) { if (confirm(t('drawConfirmCancel'))) ownerAction(() => api(`/offers/owner/draws/${data.drawCancel}/cancel`, { method: 'POST', auth: true })); }
    else if (data.banner) { const shop = ownerShop(data.shopId); bannerForm(shop, shop.offers.find((offer) => offer.id === data.banner)); }
    else if (data.delBanner) ownerAction(() => api(`/offers/owner/banners/${data.delBanner}`, { method: 'DELETE', auth: true }));
    else if (data.newVideo) videoForm(ownerShop(data.newVideo));
    else if (data.editVideo) videoForm(ownerShop(data.shopId), ownerVideo(data.editVideo));
    else if (data.delVideo) { if (confirm(t('confirmDelete'))) ownerAction(() => api(`/offers/owner/videos/${data.delVideo}`, { method: 'DELETE', auth: true })); }
    else if ('hoursPreset' in data) {
      const form = target.closest('form');
      form.querySelector('[name=hours_mode][value=set]').checked = true;
      form.open_time.value = '12:00'; form.close_time.value = '22:00';
      form.querySelector('.hours-inputs').hidden = false;
    }
    else if (data.tagPick) target.setAttribute('aria-pressed', String(target.getAttribute('aria-pressed') !== 'true'));
    else if (data.relaunch) ownerAction(() => api(`/offers/owner/offers/${data.relaunch}/relaunch`, { method: 'POST', auth: true, body: {} }));
    else if (data.delOffer) { if (confirm(t('confirmDelete'))) ownerAction(() => api(`/offers/owner/offers/${data.delOffer}`, { method: 'DELETE', auth: true })); }
    else if (data.delMenu) ownerAction(() => api(`/offers/owner/menu/${data.delMenu}`, { method: 'DELETE', auth: true }));
    else if (data.shareOwnerShop) { const shop = state.dashboard.shops.find((item) => item.slug === data.shareOwnerShop); shareLink(`/s/${shop.slug}`, `🏪 ${shop.name} — ${t('offers')} & ${t('menu')}`); }
    else if (data.shareOwnerOffer) { const shop = ownerShop(data.shopId); const offer = shop.offers.find((item) => item.id === data.shareOwnerOffer); shareOffer({ ...offer, shop }); }
    else if (data.view && target.closest('.switcher')) { closeViewer(false); showView(data.view); }
  });
  document.addEventListener('submit', (event) => {
    const form = event.target.closest('[data-admin-search]');
    if (!form) return;
    event.preventDefault();
    state.adminQuery = form.q.value.trim();
    state.dashboard = null;
    renderBusiness();
  });
  document.addEventListener('keydown', (event) => {
    if ((event.key === 'Enter' || event.key === ' ') && event.target.matches?.('.poster[data-open], .poster[data-video]')) {
      event.preventDefault();
      event.target.click();
    }
  });
  document.addEventListener('change', (event) => {
    const input = event.target;
    if (input.name === 'hours_mode') input.closest('form').querySelector('.hours-inputs').hidden = input.value !== 'set';
    if (input.name === 'redeem_on') input.closest('form').querySelector('.redeem-modes').hidden = !input.checked;
    if (input.dataset.menuImage && input.files.length) {
      const files = Array.from(input.files);
      const pdf = files.find((file) => file.type === 'application/pdf');
      if (pdf) uploadMenuPdf(input.dataset.menuImage, pdf);
      else uploadMenuImages(input.dataset.menuImage, files);
    }
    if (input.dataset.addImage && input.files.length) addOfferImages(input.dataset.addImage, Array.from(input.files).slice(0, 2));
    if (input.dataset.menuPdf && input.files[0]) uploadMenuPdf(input.dataset.menuPdf, input.files[0]);
    if (input.dataset.menuImage || input.dataset.menuPdf || input.dataset.addImage) input.value = '';
  });
  function debounce(fn, wait) { let timer; return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), wait); }; }
  const searchOffers = debounce(() => { state.q = $('#search').value.trim(); $('#spotlight').hidden = true; loadOffers(true); }, 350);
  const searchShops = debounce(() => { state.shopQ = $('#shop-search').value.trim(); loadShops(true); }, 350);
  $('#search').addEventListener('input', searchOffers);
  $('#search-form').addEventListener('submit', (event) => { event.preventDefault(); searchOffers(); });
  $('#shop-search').addEventListener('input', searchShops);
  $('#shop-search-form').addEventListener('submit', (event) => { event.preventDefault(); searchShops(); });
  $('#more').addEventListener('click', () => loadOffers());
  $('#more-videos').addEventListener('click', () => loadVideos());
  $('#more-shops').addEventListener('click', () => loadShops());
  if ('IntersectionObserver' in window) {
    new IntersectionObserver((entries) => { if (entries.some((entry) => entry.isIntersecting) && !$('#more').hidden && state.view === 'offers') loadOffers(); }, { rootMargin: '400px' }).observe($('#more'));
  }
  $('#login').addEventListener('click', () => signIn());
  $('#logout').addEventListener('click', async () => { closeAccountMenu(); if (state.client) await state.client.auth.signOut(); await applySession(null); });
  $('#account').addEventListener('click', (event) => { event.stopPropagation(); toggleAccountMenu(); });
  $('#account-verify').addEventListener('click', async () => { closeAccountMenu(); if (await ensureMobile('waNeedTitle')) renderAccount(); });
  // Any choice in the menu, a click outside it, or Escape closes it.
  $('#account-menu').addEventListener('click', (event) => { if (event.target.closest('[role="menuitem"]')) setTimeout(closeAccountMenu, 0); });
  document.addEventListener('click', (event) => { if (!event.target.closest('#account-wrap')) closeAccountMenu(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !$('#account-menu').hidden) { closeAccountMenu(); $('#account').focus(); } });
  window.addEventListener('popstate', route);

  // ---------- theme, hero stats, area prompt, back to top, countdowns ----------
  function applyTheme(theme) {
    const night = theme === 'night';
    document.documentElement.dataset.theme = night ? 'night' : 'light';
    $('#theme-color').content = night ? '#07070c' : '#0b1430';
    const button = $('#theme');
    button.textContent = night ? '☀️' : '🌙';
    button.setAttribute('aria-pressed', String(night));
    button.setAttribute('aria-label', night ? t('lightMode') : t('nightMode'));
    button.title = button.getAttribute('aria-label');
  }
  $('#theme').addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'night' ? 'light' : 'night';
    try { localStorage.setItem(THEME_KEY, next); } catch (_) { /* Private mode: theme lasts for this visit. */ }
    applyTheme(next);
  });
  function renderHeroStats(total) {
    const box = $('#hero-stats');
    const area = placeLabel();
    box.innerHTML = `<span>🔥 ${esc(t('liveCount', { n: '@N@' })).replace('@N@', `<b>${Number(total) || 0}</b>`)}</span>${area ? `<span>📍 ${esc(t('nearLabel', { p: area }))}</span>` : ''}`;
    box.hidden = false;
  }
  let locationChip = null;
  function renderLocPrompt() {
    const slot = $('#loc-prompt');
    slot.innerHTML = place() || !locationChip ? '' : `<div class="loc-prompt"><span>${esc(t('locPromptText'))}</span>
      <button class="pill-btn small glow" type="button" data-open-location>${esc(t('locPromptBtn'))}</button></div>`;
    $('[data-open-location]', slot)?.addEventListener('click', () => locationChip.open());
  }
  const toTop = $('#to-top');
  window.addEventListener('scroll', () => { toTop.classList.toggle('show', window.scrollY > 900); }, { passive: true });
  toTop.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
  setInterval(() => {
    $$('[data-countdown]').forEach((node) => { node.textContent = countdownText(node.dataset.countdown); });
  }, 1000);

  // ---------- start ----------
  applyLanguage();
  applyTheme(document.documentElement.dataset.theme);
  renderFilters();
  if (window.RCLocation) {
    locationChip = window.RCLocation.mountChip($('#loc-slot'), {
      getAccount: () => null,
      onChange: async () => {
        renderHeroTown();
        stripCache = { key: null, videos: [] };
        state.offers = []; state.shops = []; state.videos = [];
        renderLocPrompt();
        if (state.view === 'shop' && state.shop) return;
        showView(state.view, { push: false });
      },
    });
  }
  renderLocPrompt();
  renderHeroTown();
  const returnTo = sessionStorage.getItem(RETURN_KEY);
  if (returnTo !== null) {
    sessionStorage.removeItem(RETURN_KEY);
    if (!location.search && returnTo) history.replaceState(null, '', `${location.pathname}${returnTo}${location.hash}`);
  }
  route();
  initAuth();
})();
