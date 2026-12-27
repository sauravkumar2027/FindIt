# FindIt · Friends board

This version runs on one Windows laptop. Everyone who connects to the same host shares one board. The public Render demo and previous sample accounts are separate. No demo data is imported.

## Start and join

Double-click **Start.bat** at the repository root. Use Python 3.11 x64. A fresh copy needs an internet connection once for dependencies. Start the server on only one laptop.

1. **Laptop only** opens http://127.0.0.1:8780/ on the host. Use a private window to simulate a second friend, or sign out between accounts.
2. **Trusted Wi-Fi** prints and opens a local network address on the host. Share that address with friends connected to the same private network. Keep the laptop awake and the server running. This mode uses unencrypted HTTP. Use throwaway passwords, non-sensitive photos and test contact details. Avoid public Wi-Fi. Some hotspots or firewall rules prevent connections. This program does not change any firewall settings.
3. **Back up** creates a checked SQLite snapshot in data/backups. Copy snapshots to another private drive if you want protection from laptop failure.
4. **Change signup code** replaces the code for future registrations only. Existing accounts and reports stay intact.
5. **Class demonstration** launches an isolated temporary board with fictional roles and sample photos. It never opens the persistent database. Open http://127.0.0.1:8784/ and select Ravi.

Choose **New here? Create account**. Enter a display name, a unique email, a password and the signup code. The host finds the code in the startup window or data/signup-code.txt. Share the code privately. Returning users sign in with email and password alone. Email addresses are not verified. No password reset mail is sent.

Only one server needs to run. If a board is already open on port 8780, option 2 can run alongside option 1 using the same database and the laptop's private network address. Stop the Wi-Fi window with Ctrl+C when you finish testing.

## Try the full flow

- One member posts a **found** object with a photo. Other signed-in members can see it under Browse. Use Browse or Refresh to reload the list.
- A different member posts a **lost** report with another photo. Choose Photos only or Photos + details. Members can see up to five suggestions from other people.
- Open a found item and claim it with a detail omitted from the listing. The finder reviews the claim under My activity. Approval shares each party's email with the other and reserves the item. Other pending claims are rejected.
- After the handover, each reporter marks their report recovered. The item leaves the open board but stays in the reporting member's history.

## Keep your data

The friends/data directory holds the database, private signup code and any snapshots. It is excluded from the distribution ZIP. Keep using this folder. Extracting a new copy elsewhere will start a separate board. Accounts, reports, resized JPEGs and claims do not expire automatically. Login sessions expire after seven days. Host access to database files allows reading private reports and claim details. Do not upload the data directory to GitHub.

To restore a snapshot, stop all FindIt Friends servers. Rename the current data directory to preserve it. Create a new data folder and copy the verified backup into it as friends.db. Start the app. It will generate a fresh signup code.

## Tests

From the friends directory run `python -m unittest -v` and `python check_accounts.py` with the dependencies installed. The restart check uses a disposable data directory and two browser sessions. The model details are in REPORT.md.
