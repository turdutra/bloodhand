# BloodHand

A phone-first web UI for Dockhand, written in Blood. It runs in its own container next to Dockhand
and does everything through Dockhand's REST API; it never mounts the Docker socket.

Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list`
for all topics.

## Build for reuse
The pieces built here should be usable in other projects.
- `app/`: only what is specific to this app (pages, routes, settings, wiring).
- `pkg/<name>/`: one package per reusable piece. It never imports `app`, takes its settings as
  arguments (no environment variables or app names inside), and has its own tests and a short README.
- Before writing something general, look in `pkg/`, Blood's own packages (`blood guide packages`) and
  `../blood_rss` (Venna), in that order.
- Make a package when a piece has a clear use elsewhere; don't add options nobody needs yet.
- Another project uses one package through Git: `blood pkg add github:<owner>/<repo>@<tag> --path pkg/<name>`.

Packages:
- `pkg/dockhand`: Dockhand API client.
- `pkg/webauth`: one-password login, sessions, guess limit, cross-site checks.
- `pkg/webapp`: server, request helpers, security headers, phone install files.

## Build and test
- `blood check && blood test` after every edit.
- `blood build app.main -o bloodhand && python3 tests/e2e.py` (mock Dockhand, no real server)
- `node tests/page.js` runs the page script in jsdom (see its first lines).
- `python tools/make_icons.py` rewrites `app/icons.blood`.

## Design
- Stacks are the start page; containers are reached through their stack.
- Goal: everything Dockhand's Stacks tab does.
- Pages call Dockhand in parallel (`all { }`): only one branch may use `?`, because a failure cancels the others.
- Actions run as background jobs, so a locked phone or a proxy time-out does not matter.
- Common actions take one or two taps from the start page: the attention list, the Update button on a row, and the
  panel behind the three dots (`stack_panel`, `container_panel`), which the server renders fresh.
- A restart asks nothing but can be undone for 3 seconds; stop, delete, update and deploy ask first. Anything that would
  stop Dockhand, Hawser or this app (`own_branch`) always asks, and "Update all" leaves those three out.

## Look
- The logo is `assets/bloodhand-logo.png`. Home screen icon: the original on white. In the app: bone white on blood red.
- Dark by default; the light theme is a choice in the menu.
- Red (`--blood`) is the brand: header, login, update marks. No drips or other blood effects in
  the interface; only the logo has them. Main buttons are bone, so that red on a button always means
  stop or delete. Green, amber and bright red dots are only for state.

## Security rules
- In Dockhand's free edition an API token has full admin access. It stays on the server: never in a page,
  a log, an error message or Git.
- The server allows only a fixed list of actions (`Work` in `app/work.blood`, `save` in `app/main.blood`); it is not a
  general proxy to Dockhand's API.
- Do not read or copy Dockhand's source: its README forbids AI agents. Use the manual, the OpenAPI document that
  Dockhand serves with `FEAT_API_DOCS=true`, or answers from the owner's own server.
- Strangers are refused before their request's body is read (`webapp.Gate`); keep checks there quick.
- An error from Dockhand must never look like an empty file or list: saving would destroy the real one.
- Tailscale/LAN only, with its own login. Confirm before stopping anything.
- Blood's TLS is unaudited: reach Dockhand over a private Docker network, and leave HTTPS to the reverse
  proxy or Tailscale.

## Deployment
A Dockhand stack. See `compose.example.yml`.

Before changing dependencies, containers, CI or secrets, read "Dependency security" and "App safety" in `~/projects/apps/AGENTS.md`.
