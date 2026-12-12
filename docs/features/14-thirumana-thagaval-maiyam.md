# 14. Thirumana Thagaval Maiyam (marriage bureau)

Status: ✅ Done (office use; families do not browse each other)

A broker-run marriage bureau. Only the office (platform admins) sees profiles. Families register a bride (manapen) or groom (mappillai) through a public form; the office verifies them, checks porutham against other profiles and follows each pair through to the wedding.

## Workflow

```mermaid
flowchart LR
  F[Family fills /pages/thirumanam.html] -->|pending + photos| Q[Review queue]
  O[Office adds walk-in profile] -->|active| P[Profiles]
  Q -->|Verify| P
  Q -->|Hold / Reject| X[Not matched]
  P -->|⚡ Matches| M[Ranked recommendations]
  M --> C[Detailed comparison: 12 porutham, age gap, dosham, location, expectations, jathagam]
  C -->|Add to proposals| B[Proposals board]
  B --> S[Suggested → Biodata shared → Families talking → Ponnu paarthal → Nichayathartham → Married]
```

## Pages

| Page | Who | What |
|---|---|---|
| `/pages/thirumanam.html` | Families (no login) | 7-step mobile form in Tamil + English: basic, jathagam, education/job, family, contact, expectations, photos + consent. Draft kept in the tab's session storage; photos resized in the browser. Shows the profile code (e.g. `TM1023`) on success. |
| `ADMIN_PATH/matrimony` | Brokers (Basic auth + platform-admin Supabase session) | **Profiles** (search + filters, compare selection, CSV), **Review queue** (verify/hold/reject, duplicate detection, call/WhatsApp), **Match maker**, **Proposals** board, **Quick porutham** for walk-in enquiries (nothing saved). |

The broker console is also linked from the admin console header (**Thirumanam ↗**). Share the form link with families from **Copy form link**.

## Matching

Rules live in [rules.py](../../backend/app/features/matrimony/rules.py) (pure functions, unit-tested).

- **Star details**: when birth date, time and place are given, rasi, natchathiram, paadham, lagnam and chevvai / rahu-ketu dosham are calculated with the same engine as the paid Kattam report. Values entered from the family's jathagam take priority; a family star that differs from the calculation is flagged **re-check jathagam**. Birth places resolve from a list of Tamil Nadu district towns and major cities (aliases like Kovai, Trichy, Nellai); brokers can type exact latitude/longitude.
- **Dosham — entered vs calculated**: a chevvai or rahu-ketu dosham chosen as Yes/No (family jathagam or the office) is shown as entered. When it is left as "Don't know" and birth details exist, it is calculated, stored with source `computed` and always shown as **"May be — confirm with astrologer"** (or "Likely no — confirm with astrologer"): `Chevvai?` chips on cards, the drawer, the comparison table, a "dosham calculated" note on matches and in the WhatsApp/print biodata. In the editor a calculated dosham stays on "Don't know" (with the calculation shown underneath) so it is recalculated when birth details change; pick Yes/No only after the astrologer confirms. The Profiles filter separates **Yes (entered)** from **May be (calculated)**.
- **Score (0–100)**: porutham 45% (the 12-check engine from `/porutham/rasi`), age gap 20% (groom 2–6 years older is ideal), dosham 10% (same on both sides), location 10% (same district → state → country), expectations 15% (each side's partner age, caste and location wishes, groom taller). Parts with no data are left out and the rest re-weighted. A failed **Rajju** caps porutham at 40 and the overall score at 50.
- **Red flags** shown to the broker: no Rajju, same gothram/kootam, eka natchathiram, bride older, one-sided chevvai dosham, first marriage vs re-marriage, missing star.
- **Jathagam (kattam) checks** when both have full birth details: chevvai and rahu-ketu dosham balance, papa samyam, dasa sandhi.
- Recommendations only include **Active** (verified) profiles of the opposite gender.
- Moving a proposal to **Nichayathartham** marks both profiles Engaged; **Married** marks both Married, so they leave recommendations.

Outputs are a guide for the broker; families should still confirm with their astrologer.

## Privacy and safety

- All matrimony tables are admin-only (RLS on, no `anon`/`authenticated` grants). Photos are stored in Postgres (`matrimony_photos`, ≤500 KB + ≤40 KB thumbnail, JPEG/PNG/WebP checked by magic bytes) and served only through the admin API with `Cache-Control: private`.
- The public form requires consent, has a honeypot field and is rate limited (6 applications and 40 photos per IP per hour). Photos can only be attached with the one-time upload token returned by the submission, for two hours, while the profile is still pending.
- The WhatsApp biodata and print view leave out family phone numbers; contact goes through the bureau.
- Customer share links (below) expose only an explicit whitelist of fields. The master token is random, shown once and stored as a SHA-256 hash. Profile keys are HMACs of the hash, so they stop working when the master link is revoked or expires. Share routes never return phone, WhatsApp, email, birth place, time or coordinates, city, native place, addresses, expectations, notes, assets or fee data.

## Customer share links

- The broker ticks up to 20 matches in the console (`Select top 10` fills the top 10 visible matches), chooses an expiry (1, 3, 7 or 30 days, default 30) and an optional view limit, then creates one master link. The link is shown once; afterwards the console rebuilds per-profile links from their keys.
- Customer page: [thirumana-shortlist.html](../../frontend/pages/thirumana-shortlist.html), `?t=<token>` for the whole shortlist or `?s=&p=&k=` for one profile. It shows photos and jathagam thumbnails, the whitelisted profile details and the restrictions.
- Each profile can be shared on WhatsApp or copied, and removed from a link. A link can be revoked as a whole. Opening the master link counts one view; profile and photo requests do not count.
- Photos and jathagam for the whole shortlist download as one ZIP (`POST /shortlist/zip`), with one folder per profile (`TMxxxx Name/photo-1.jpg`, `jathagam-1.jpg`). The ZIP is broker-only; customers do not get it.
- Limitations: photos are not watermarked. Anyone holding a master link can forward it, and the view limit and expiry are the only controls.

## API

Public (`/api/v1/matrimony`): `POST /applications`, `POST /applications/{id}/photos`, `GET /share/{token}`, `GET /share/{token}/photos/{photo_id}?size=`, `GET /share/{share_id}/profiles/{profile_id}?k=`, `GET /share/{share_id}/profiles/{profile_id}/photos/{photo_id}?k=&size=`.

Admin (`/api/v1/admin/matrimony`, platform admin): `GET/POST /profiles`, `PUT/DELETE /profiles/{id}`, `POST /profiles/{id}/status`, `POST /profiles/{id}/photos`, `GET /photos/{id}?size=thumb|full`, `POST /photos/{id}/main`, `DELETE /photos/{id}`, `GET /profiles/{id}/matches`, `GET /match?a=&b=&language=ta|en`, `POST /quick-match`, `GET/POST /proposals`, `PATCH/DELETE /proposals/{id}`, `POST /profiles/{id}/shares`, `GET /profiles/{id}/shares`, `POST /shares/{id}/revoke`, `POST /shares/{id}/profiles/{profile_id}/revoke`, `POST /shortlist/zip`.

## Setup and checks

- Apply [034_matrimony.sql](../../db/migrations/034_matrimony.sql) and [035_matrimony_dosham_source.sql](../../db/migrations/035_matrimony_dosham_source.sql) on dev, then production, before deploying. 035 marks existing doshas on profiles with full birth details as calculated (shown as "confirm with astrologer"); set them to Yes/No in the editor once confirmed.
- Apply [036_matrimony_share_links.sql](../../db/migrations/036_matrimony_share_links.sql) on dev, then production, before deploying the share links.
- Tests: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_matrimony*.py' -v`.

## Not done / ideas

- SMS/WhatsApp notification to the family when verified or when a proposal moves.
- Payment collection for the registration fee (fee and paid flag are tracked manually today).
- Profiles are loaded once into the console and filtered in the browser; past ~10,000 profiles move filtering to the API.
- Photos in Postgres suit a single bureau; move to a private storage bucket if volume grows.
