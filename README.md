<p align="center"><img src="assets/bloodhand-logo.png" alt="" width="180"></p>

# BloodHand

A phone web app for [Dockhand](https://dockhand.pro), built around compose stacks: open a stack to see its
containers, CPU and memory, logs, compose and env files and deploys; open a container for its log, shell, files
and details. BloodHand is a separate, unofficial program that uses Dockhand's REST API and never touches the
Docker socket. Written in [Blood](https://github.com/anomalyco/blood), which is pre-alpha.

**Keep it on your LAN or VPN.** Whoever gets in has a shell in every container and can delete stacks.

## Settings

| Variable | Meaning |
|---|---|
| `DOCKHAND_URL` | Dockhand's address, such as `http://dockhand:3000` |
| `DOCKHAND_TOKEN` | API token from Dockhand's Profile page; leave empty if Dockhand has no login |
| `APP_PASSWORD` | The password for this app, 12 characters or more |
| `PUBLIC_URL` | The address you open on the phone |
| `PORT` | Default 8080 |

[compose.example.yml](compose.example.yml) is a ready stack.

## Develop

```sh
blood pkg fetch
blood check && blood test
blood build app.main -o bloodhand
python3 tests/e2e.py     # runs the program against a mock Dockhand
node tests/page.js       # runs the page script too; needs jsdom
```

## Packages for other projects

| Package | What it gives |
|---|---|
| [`pkg/dockhand`](pkg/dockhand) | Dockhand API client |
| [`pkg/webauth`](pkg/webauth) | One-password login without a database, guess limit, cross-site checks |
| [`pkg/webapp`](pkg/webapp) | HTTP server with workers, request helpers, security headers, phone install files |

They need the `http` grants shown in [workspace.blood](workspace.blood).
