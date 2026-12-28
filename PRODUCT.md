# RightConnect

RightConnect is a trust marketplace for complex purchases. Customers discover verified experts and companies, compare credible signals, and coordinate a guided introduction before choosing a provider.

## Product Roles

### Customer

- Search by service, location, language, availability, and trust signals.
- Compare independent experts and companies.
- Request an introduction, consultation, or quote.
- Track each request, appointment, and outcome.
- Leave a review only after a verified interaction.

### Expert

- Publish a profile with services, experience, languages, coverage area, credentials, social links, and availability.
- Publish linked YouTube/Instagram video showcases with a thumbnail/poster and description: 2 per profile on Free, or 10 with active Pro.
- Receive suitable customer requests.
- Accept, decline, or propose a meeting time.
- Build a reputation through verified outcomes and customer reviews.

### Company

- Publish a company profile and service catalogue.
- Company admins can publish linked video showcases: 2 per profile on Free, or 10 with active Enterprise.
- Manage team members, enquiries, and partner experts.
- Respond to qualified requests and keep the customer informed.

### Worker (service partner)

- Local workers such as cooks, drivers, sales staff and helpers publish a work profile with skills, area and expected pay.
- Show availability with a light: available now, busy until a date, or not looking.
- Build a trusted work history: skills confirmed by a verified employer show as verified; others are self-declared.
- Receive hire requests or apply to job posts; contact details are shared after acceptance; employers review completed work.

### Local shop (Namma Ooru Offers)

- Shop owners sign in with Google, add their shop (contact, address, PIN code, Google Maps, online order link). Their first 3 offers are free (one at a time, 15 days each) and show a results card with views and calls; after that they pay ₹99 for one offer card (up to 3 swipe images) and 3 offer videos for 30 days. Offers can be turned off and on.
- Each shop gets a printable table QR (3 designs, PNG or print PDF). Diners scan it without login to see the menu and send private star reviews to the owner (happy ones are pointed to the shop's Google review link). Shops can run a lucky draw from the same QR: diners enter by giving a rating, a review, their bill number and mobile (with consent; one entry per mobile) and the owner picks a random winner. Without a draw, diners can leave their mobile to get the shop's offers, and the owner gets a customer list with CSV export. Reviews and lucky draws need the table QR plan: 30 days free (starts by itself with the first review or draw), then ₹99 for 90 days; the menu QR always works.
- Each offer runs 15 days by default and at most 30; coupon codes and online order links are supported; the menu card is free after the first payment; ₹49 boosts an offer to the top of its area.
- Customers order on WhatsApp from the shop page (pick up, home delivery or table booking, as the owner allows) with zero commission; RightOffers only counts the orders. With the table QR plan, shops can run a loyalty card per visit or per spend with up to 3 rewards (e.g. ₹1,000 → dessert): customers create their card with Google sign-in and their mobile, the owner adds visits or bill amounts by mobile and gives rewards, and customers see all their cards and monthly spend under My loyalty cards. Owners can also limit an offer to its first N customers (walk-in or booked on WhatsApp): they record each customer's mobile (email optional) and visitors see how many spots are left until it shows All claimed. People can sign in with Google or with a code on WhatsApp; once WhatsApp sign-in is set up, loyalty cards, lucky draws, claim codes for first-N offers and free offers use the WhatsApp-verified mobile, and shops whose number is the owner's verified WhatsApp show ✅ Verified shop.
- Anyone browses offers by PIN code without logging in (Trending, New, Ending soon, Most liked, Festival) and shares posters on WhatsApp; likes, dislikes and reports need Google sign-in, and dislikes are visible only to admins.

### Platform Admin

- Verify identity, credentials, and business information.
- Moderate profiles and reviews.
- Resolve disputes and prevent misleading claims.

## First Release Pages

1. Discover: search and compare verified experts and companies.
2. Profile: experience, evidence, reviews, service fit, and introduction request.
3. Request workspace: customer, expert, and company coordination in one timeline.
4. Customer dashboard: active requests, saved profiles, appointments, and reviews.
5. Expert dashboard: incoming leads, availability, profile completion, and reviews.
6. Company dashboard: request pipeline, team, and response quality.
7. Admin verification: applications, evidence checks, and review moderation.
8. Namma Ooru Offers (`/pages/offers.html`): local shop offer posters, shops & menu cards, and the shop-owner dashboard.

## Authentication And Onboarding

Every person first authenticates with Google or a WhatsApp one-time code, then completes the minimum form for their role.

### Customer

- Authenticate with Google or a WhatsApp code.
- Provide display name, city, and preferred language.
- Immediately search, save profiles, request an introduction, and review completed interactions.

### Expert

- Authenticate with Google or a WhatsApp code.
- Provide professional name, service category, location, languages, years of experience, and short introduction.
- Add credential details, professional links, and availability.
- Profile remains pending until an admin verifies submitted evidence.

### Company

- Authenticate as an authorized representative.
- Provide company name, business email, website, service category, operating locations, and representative contact.
- Add business registration or relevant licences for verification.
- Organization stays pending until the business evidence is reviewed.

### Production Authentication Choice

Use Supabase Auth for the first production release:

- Enable Google OAuth for the Google button.
- Implement WhatsApp code delivery through an approved WhatsApp provider or a custom OTP service; Supabase does not natively send WhatsApp OTPs.
- Validate OTPs server-side, rate-limit requests, and never accept a code only in the browser.
- Store the selected role and onboarding state in PostgreSQL after verified authentication.

## Trust Model

Profiles should never rank only by followers. The initial trust score uses verified customer interactions, completed outcomes, response quality, verified credentials, and social proof. Social and YouTube links are supporting evidence, not a substitute for verified service quality.

## Interaction Flow

1. Customer describes a need.
2. RightConnect suggests verified experts and companies.
3. Customer chooses a profile or asks RightConnect to match one.
4. The selected expert/company accepts the request.
5. Everyone sees the request timeline, notes, and booked consultation.
6. The customer confirms an outcome and leaves a verified review.

## Visual Direction

The product uses an original work-focused interface: a deep navy navigation rail, calm white content surfaces, teal primary actions, amber rating details, and green verification status. It takes broad inspiration from modern SaaS clarity, not from third-party markup, assets, or copy.

## Data Plan

Use PostgreSQL through Supabase or Neon for the production prototype. The first schema should contain users, profiles, organizations, services, credentials, social_links, requests, request_participants, appointments, reviews, and verification_checks.