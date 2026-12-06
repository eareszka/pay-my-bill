# Threat Model & Abuse Cases

| # | Abuse case | Actor | Mitigation | Sprint |
|---|---|---|---|---|
| T1 | Fake "I sent it" to farm XP or leaderboard rank | Donor | Confirmed-only scoring (ADR 0004) | 2 |
| T2 | Sock-puppet ring confirming each other's donations | Colluding accounts | Verified email required; 3-day account-age gate for boards; per-pair weekly cap ($200) with admin flag; per-IP signup limit (#137); admin queue flags donors when 3+ of the people they helped got gifts from no one outside the donor's own recipients or banned accounts, and joined within 24 hours, with one-click ban of the group (#140) | 1, 5 |
| T3 | Business, startup, or investment fundraising | Poster | $1,000 ask cap; at most 2 open posts; keyword flag (with look-alike, leetspeak, and spacing folded, #158) → review queue; reports; bans | 1, 5 |
| T4 | Scam posts (fake sob stories) | Poster | Reports; admin removal; repeat-dispute flags; visible poster history | 5 |
| T5 | Harassment in posts or thank-yous | Any | Reports; admin removal; Community Rules; objectionable-word list with disguises folded: a matching post waits for review, and a matching results update, bio, city, payer name, payment handle, or new username is refused (#355); new usernames can't read as staff (#355) | 5, 8 |
| T6 | Account takeover changes payment handles | Attacker | Hashed passwords; email notice when a handle changes; rate-limited login | 1 |
| T7 | Malicious upload (post photo, later thank-you photo) | Any | 8 MB and 40-megapixel limits checked before decoding; only JPEG, PNG, or WebP; every photo re-encoded to WebP by Pillow, so the stored file is never the upload; random filenames; served from R2 or a fixed-pattern route, never executable (ADR 0015) | 5 |
| T8 | XSS / CSRF | Attacker | Jinja autoescaping; CSRF tokens on all forms | 1 |
| T9 | Leaked secrets | Developer error | `.env` is gitignored; gitleaks pre-commit hook; env-only config | 0 |
| T10 | Location privacy | — | Region is self-reported (city/state only); no GPS | 1 |
| T11 | Round-tripping money between accounts to climb leaderboards | Colluding accounts | Rank by distinct recipients helped, not dollars (ADR 0009); per-pair weekly cap flag | 3 |
| T12 | Post, collect, and vanish | Poster | Required results update within 7 days; overdue blocks new posts; follow-through stat on profile (ADR 0008) | 4 |
| T13 | Minors on the platform | Under-18 user | 18+ attestation at signup; ToS states the age rule; accounts removed when reported | 2 |
| T17 | Harmful or identifying photos: nudity, other people, documents, or hidden location data | Poster | Location and camera data stripped on upload; the post form asks for no personal details; "Inappropriate photo" report reason; admins remove the photo alone or the whole post; deleting a post or account deletes its photos (ADR 0015) | 5 |
| T16 | Fake feedback to reach the top of the board | Poster, friends | Only gifts and reactions from accounts verified and 3+ days old when they acted count, positive feedback needs a counted update and is capped, 🤨 can't be erased, and overdue posters are out (ADR 0013). Stronger limits come with the admin queue | Later |
| T14 | Sensitive health or financial details exposed in posts or updates | Poster (self) | Privacy note on the post form; receipts never required (ADR 0008); edit and delete for posts and accounts | 2 |
| T15 | Donations left `pending` forever, so donors never get credit | Recipient (neglect) | Confirm reminders; auto-expire `pending` after 14 days with no credit | 2 |
| T18 | Flooding posters with "I sent it" claims, each of which emails them | Any verified user | 20 app-gift claims per giver in any 24 hours, checked with the giver's row locked (#346); one pending claim per post; claims count only once confirmed (T1) | 8 |
| T19 | Oversized or odd input that ties up the server or ends in an error page | Any visitor or signed-in user | Amounts are refused past 9 whole-dollar digits before any arithmetic, and the tip choice is compared as text (#343); requests are capped at 1 MB | 8 |
| T20 | Account pages seen by the next person on a shared device | Next user of the browser | Signed-in responses carry `Cache-Control: no-store`; a page a browser still restores from its back/forward cache reloads once its login has ended or changed, so Back after logout asks for a login (#344); logout clears the whole session (#171) | 8 |
| T21 | Flooding someone's inbox with password-reset or verification emails | Anyone | Reset emails capped at 3 per account an hour from any network, counted with the account's row locked, with the same reply past the cap (#345). Past the cap, the inbox already holds that hour's links, which work for an hour until the password changes, so asking for someone else's resets can't lock them out; verification emails 3 an hour (#14); reset requests also throttled per address and network | 8 |
