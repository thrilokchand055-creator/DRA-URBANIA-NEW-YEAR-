# DRA Urbania – New Year 2027 Registration App
Streamlit + Supabase. Two separate apps share one database: **`app.py`** (public resident registration) and **`admin_app.py`** (private admin dashboard).

## Files
`app.py` (resident wizard) · `admin_app.py` (admin entry) · `admin.py` (dashboard code) · `database.py` · `payment.py` · `theme.py` (CSS) · `schema.sql` · `seed_apartments.sql` · `apartments_master.csv`

## 1. Supabase setup
1. Create a project at supabase.com.
2. SQL Editor → run `schema.sql`, then `seed_apartments.sql` (125 flats).
3. Settings → API: copy **Project URL** and the **service_role** key (keep it secret; never share or commit it).
4. RLS is enabled with no public policies, so only your Streamlit server (service key) can read/write. Storage bucket `payment-screenshots` is private.

## 2. Admin login
Generate a hash locally:
```
python -c "import hashlib,os;s=os.urandom(8).hex();print('pbkdf2\$200000\$'+s+'\$'+hashlib.pbkdf2_hmac('sha256',b'YOUR_PASSWORD',s.encode(),200000).hex())"
```
Run in SQL Editor (roles: `superadmin` = verify + edit, `verifier` = verify, `viewer` = read-only):
```
insert into admin_users (username, role, password_hash) values ('admin','superadmin','<hash>');
```
Deploy `admin_app.py` as its own app (step 5) and open its URL.

## 3. UPI / GPay
Set `UPI_ID`, `UPI_PAYEE_NAME` in secrets. The QR code and PAY button are generated automatically from the UPI ID (₹500 pre-filled). No image file needed.

## 4. Apartment master list
Edit `apartments_master.csv`, import via Supabase Table Editor → apartments → Import CSV (columns `block,wing,house_number`), or add rows with SQL. Set `is_active=false` to hide a flat.

## 5. Deploy
1. Create a NEW GitHub repo `dra-urbania-newyear`, push these files (do not push `secrets.toml`).
2. share.streamlit.io → New app → repo, main file `app.py` (residents). Share this link.
3. Create a SECOND app from the same repo with main file `admin_app.py` (admin). Keep this link private.
4. For both apps: Advanced settings → Secrets: paste `.streamlit/secrets.toml.example` with real values.

## Payment flow
Resident selects **Paid** (UTR required, screenshot optional) → status *Pending Verification*, or **Pay later** → *Not Paid*. Only an admin can set *Verified / Rejected*; all changes are audit-logged.

## Admin 'All Data' tab
Shows every row of registrations, payment_logs, apartments and audit_logs live from Supabase, with CSV/Excel export and payment screenshots. Screenshots upload from the Paid option in step 2 and are stored in the private bucket.

## Telegram alerts
1. Telegram → @BotFather → /newbot → copy the token.
2. Add the bot to your committee group (or message it), then open `https://api.telegram.org/bot<TOKEN>/getUpdates` to read the `chat.id`.
3. Put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in the **resident app's** secrets.
When a resident submits with **Paid** selected, the group gets the registration number, flat, UTR, dinner details and the screenshot. Alerts are best-effort: if Telegram is down, the registration is still saved.
