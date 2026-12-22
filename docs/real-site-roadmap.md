# BookBazz: road map to a real website

Branch `real-site`. The class project stays on `main` (tag `v1.0-class`). Copied from the Claude Doc of the same
name on 2026-12-19; keep this file up to date as phases finish (tick the boxes).

## Ground rules: the class version stays safe

1. The submitted version is tagged `v1.0-class`, so it can always be restored exactly.
2. All real-site work happens on the `real-site` branch. Render deploys the demo from `main` only.
3. The real site gets its own database, photo folder (`CLOUDINARY_FOLDER`) and secrets; never the demo's.
4. Demo bug fixes go on `main` first, then `git merge main` brings them into `real-site`.

## Phase 0: set up the real-site branch

- [x] Tag `v1.0-class` and create the `real-site` branch
- [x] One switch, `DEMO_MODE`: demo data and "Try the demo" only on the demo site; off by default in production.
      Sign-up refuses the demo email domain
- [x] Allowed site addresses (CORS, the chat WebSocket, `CSRF_TRUSTED_ORIGINS`) read from settings
- [ ] A new free Neon project for the real site's database, and its own Cloudinary folder (needed at deploy, Phase 5)
- [x] `.env.example` and the README explain both setups

## Phase 1: secure accounts

- [x] Sending email: English + Hebrew templates, any SMTP service through settings
- [ ] The email service itself: a Brevo account (free: 300/day), its SMTP login in the server settings, one real test
- [x] Email verification: a new account must confirm its email before it can list books or send messages
- [x] Password reset by email: a one-time, expiring link; never reveals whether an email has an account
- [x] Login limits: slow down, then block repeated wrong passwords, per account and per IP address
- [x] Tokens: short-lived access tokens, rotating revocable refresh tokens; "Log out" and a password change end the
      session on every device
- [x] Change password and change email on the profile (a new email is verified before it counts)
- [x] Delete my account: removes listings, photos, chats and alerts; the other person sees "Deleted user"
- [x] Download my data (own listings and messages)
- [x] Tests for every case above, including the attempts that must fail

## Phase 2: safety between users

- [x] Block a user: no messages, no trades, gone from their chats
- [x] Report a listing, a message or a user, with a reason (spam, scam, offensive, other)
- [x] Moderation screen in Django admin: open reports, hide a listing, suspend an account
- [x] Rate limits on sending messages, creating listings and starting trades
- [x] Photo checks: real images only, re-encoded, location data (EXIF GPS) removed
- [x] Safety tips next to the chat, in both languages
- [ ] Ratings after a confirmed trade (optional, after the rest)

## Phase 3: platform hardening

- [x] Refresh token in a secure, HTTP-only cookie instead of browser storage (`REFRESH_COOKIE`; needs the domain)
- [x] Security headers: HSTS, Content Security Policy, no framing, strict referrer policy
- [x] `python manage.py check --deploy` passes with the real site's settings, and CI runs it (inside the tests)
- [x] Dependency checks in CI: `pip-audit`, `npm audit`; Dependabot settings (GitHub uses them once they are on `main`)
- [x] Admin protection: own address (`ADMIN_URL`), limited tries, a second code from an app (`admin_2fa`)
- [x] Error reports without personal data (`SENTRY_DSN`)
- [x] Backups: `backup_db` and `restore_db`; a restore is tested on every push

On the real server, at deploy (Phase 5):

- [ ] Check that `CLIENT_IP_HEADER` gives the visitor's address and can't be faked
- [ ] New `SECRET_KEY` and API keys for the real site; choose `ADMIN_URL`; set up `admin_2fa`
- [ ] A Sentry account (free) and an uptime check on `/api/health/`
- [ ] Look up the database's own restore window, and restore one real backup
- [ ] When the domain has worked for a while: `SECURE_HSTS_SECONDS=31536000`, also in `render.yaml`

## Phase 4: privacy and legal (alongside, any time)

Israel's Privacy Protection Law (Amendment 13 in force since 14 Aug 2025) applies. Checklist, not legal advice.

- [x] Privacy policy (Hebrew + English), `/privacy`: what is collected, why, which services process it, how long, how to
      get or delete it (`frontend/src/legal/`)
- [x] Terms of use, `/terms`
- [x] Agreement checkbox at sign-up; the version and date are saved. Everyone is asked again when `TERMS_VERSION` changes
- [x] Minimum age 18 (Gemini API terms), confirmed with the same checkbox
- [x] AI data: Bazz and Read the cover say that an AI service gets it; the gender is sent only for Hebrew answers;
      OpenRouter may only use companies that don't collect the data (`data_collection: deny`)
- [x] Contact page, `/contact`; no tracking, so no cookie notice

Left for the owner, before the site opens:

- [ ] The contact email: `VITE_CONTACT_EMAIL` when building the website
- [ ] Is "Nitush" enough as the name of who runs the site, or should it be a full name?
- [ ] Someone who knows Israeli law reads both texts (also: is a database registration or a privacy officer needed?)
- [ ] Set `OPENROUTER_API_KEY` on the real site and no `GEMINI_API_KEY`: the free Gemini may use what it gets and isn't
      allowed for users in the EU, Switzerland or the UK. Keep input and output logging off in the OpenRouter account
- [ ] The company list in the policy matches the services really used at launch (Brevo and Sentry aren't connected yet)

## Phase 5: hosting, domain, email and costs (alongside)

- [ ] Always-on API server (Render Starter, $7/month per service; free instances sleep after 15 min)
- [ ] Domain (about $10-15/year for a .com), site at `bookbazz.com`, API at `api.bookbazz.com`
- [ ] Email from your own domain with SPF, DKIM and DMARC records
- [x] Visitors can browse the Market without logging in (they don't see who sells a book)
- [ ] Page titles and previews for search engines

## Phase 6: beta and launch

- [ ] Private beta: 10-20 friends for two weeks; a feedback link on every page
- [ ] Final security pass (Phases 1-3 checklists, `check --deploy`, audits, one tested restore)
- [ ] Launch checklist: domain live, emails arriving, legal pages up, monitoring on, `DEMO_MODE` off
- [ ] Two weeks after launch: review reports, errors and costs

Order: Phase 0, then 1, 2, 3 in order; 4 and 5 alongside; 6 when every checklist is done.
Phases 1 to 4 are built (2026-12-19). Next step: Phase 5 (hosting, domain, email). Accounts to open: Brevo, Sentry.
