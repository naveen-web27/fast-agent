# 10. Backlog — Not Started

Status: ❌ Not started. These are referenced in [PRODUCT.md](../../PRODUCT.md) or implied by the schema but have no backend or frontend work yet.

## Saved Profiles / Comparison List — ✅ Completed (Sept 2026)

- `saved_profiles` table ([005_saved_profiles.sql](../../db/migrations/005_saved_profiles.sql)), `SavedProfile` model, and endpoints `POST/DELETE /api/v1/profiles/{id}/save` + `GET /api/v1/profiles/saved` (paginated).
- Frontend: Save/Unsave toggle on every profile card and the profile detail page; the "Saved" tab in [marketplace.html](../../frontend/pages/marketplace.html) now renders real bookmarked profiles instead of a static placeholder.

## Shareable Profile Links — ✅ Completed (Sept 2026)

- Opening a profile pushes `?profile=<id>` into the URL (`history.pushState`); loading that URL directly (e.g. shared after a YouTube mention) or hitting browser back/forward deep-links straight into the profile, unauthenticated.
- Added a "Copy profile link" button on the profile detail page.

## Interest-Based Recommendations

- `users.interests` is captured and editable, but nothing consumes it.
- Needed: `GET /recommendations?interests=...` or a `recommended_profiles` field on the future customer dashboard.

## Advanced Search Filtering

- Tracked in detail in [02-discover-marketplace.md](02-discover-marketplace.md) — service, language, experience range, rating, response time, availability filters.

## Dispute Resolution / Support

- No dispute model tied to requests or reviews.
- Needed: `POST /disputes`, `GET/PATCH /disputes/{id}` (admin), `GET /admin/disputes`.

## Analytics & Reporting

- No event logging (profile views, request funnel, completion rate).
- No `GET /expert/analytics`, `GET /customer/analytics`, `GET /organization/analytics`, or platform-wide admin analytics.

## Availability Scheduling

- Referenced in expert onboarding intent (PRODUCT.md) but no `availability` table/model/endpoints — needed before appointments can be auto-suggested.

## WhatsApp sign-in follow-ups

- WhatsApp sign-in is built on our own server (codes and sessions in `auth_*` tables → WhatsApp Cloud API, see [01-auth-onboarding.md](01-auth-onboarding.md)). Next: move Google sign-in off Supabase the same way.
- **Admin verification of shops** (next step after the ✅ Verified shop badge, which only proves the owner's number):
  an admin checks GST/shop licence or visits, sets an `admin_verified_at` on `offer_shops`, and the badge becomes
  "✅ RightOffers verified". Needs a migration, an admin action in the offers console and a second badge style.
- Let admin-added shops be claimed by the owner's WhatsApp-verified number (today only by Google email).
- Merge a Google login and a WhatsApp login of the same person into one account.
