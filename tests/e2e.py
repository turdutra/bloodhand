"""Runs the built program against tests/mock_dockhand.py. Usage: e2e.py [PROGRAM]"""
import json, os, pathlib, subprocess, sys, time, urllib.error, urllib.request

root = pathlib.Path(__file__).resolve().parent.parent
prog = sys.argv[1] if len(sys.argv) > 1 else str(root / "bloodhand")
MOCK, PORT, PW = 18971, 18970, "a long test password"
BASE = f"http://127.0.0.1:{PORT}"

class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None
opener = urllib.request.build_opener(Stay)

def call(path, method="GET", data=None, base=BASE, **h):
    r = urllib.request.Request(base + path, method=method, data=data, headers={k.replace("_", "-"): v for k, v in h.items()})
    try: x = opener.open(r, timeout=20)
    except urllib.error.HTTPError as e: x = e
    return x.status, x.read().decode("utf-8", "replace"), x.headers

n = 0
def ok(name, cond, extra=""):
    global n; n += 1
    if not cond: sys.exit(f"FAIL: {name} {extra}")

def start(token="dh_mock", **more):
    env = dict(os.environ, DOCKHAND_URL=f"http://127.0.0.1:{MOCK}/", DOCKHAND_TOKEN=token, APP_PASSWORD=PW, PUBLIC_URL="https://dock.example.net", PORT=str(PORT)); env.update(more)
    p = subprocess.Popen([prog], env=env, stderr=subprocess.PIPE, text=True)
    for _ in range(100):
        if p.poll() is not None: return p
        try:
            if call("/health")[0] == 200: return p
        except OSError: time.sleep(0.05)
    sys.exit("the program did not start")

mock = subprocess.Popen([sys.executable, str(root / "tests/mock_dockhand.py"), str(MOCK)])
time.sleep(0.5)
app = start()
try:
    calls = lambda: json.loads(call("/calls", base=f"http://127.0.0.1:{MOCK}")[1])
    # Before login
    for p in ("/", "/s/immich", "/s/immich/env", "/c/jellyfin/shell", "/c/jellyfin/inspect"):
        s, _, h = call(p); ok(f"{p} needs login", s == 303 and h["Location"] == "/login")
    ok("log needs login", call("/data/log/jellyfin?env=1")[0] == 401)
    ok("shell needs login", call("/run/jellyfin?env=1", "POST", b'{"command":"id"}')[0] == 401)
    ok("action needs login", call("/do/c/jellyfin/stop?env=1", "POST")[0] == 401 and calls() == [])
    for p in ("/manifest.webmanifest", "/sw.js", "/app.css", "/app.js", "/theme.js", "/icons/192.png", "/icons/monochrome-512.png", "/icons/hand.png", "/icons/maskable-512.png"): ok(p, call(p)[0] == 200)
    ok("wrong password", call("/login", "POST", b"password=nope")[0] == 401)
    s, _, h = call("/login", "POST", b"password=" + PW.replace(" ", "+").encode())
    ok("login", s == 303 and "HttpOnly" in h["Set-Cookie"] and "Secure" in h["Set-Cookie"], h)
    ck = h["Set-Cookie"].split(";")[0]
    # Pages
    get = lambda p: call(p, Cookie=ck)
    s, t, h = get("/")
    ok("stacks are the start page", s == 200 and all(f"/s/{n}?env=1" in t for n in ("immich", "jellyfin", "whisper", "books")), t)
    ok("containers outside stacks are listed apart", "Not in a stack" in t.split("/c/audiobookshelf")[0] and "/c/immich-server" not in t)
    ok("escaped", "odd name &lt;b&gt;&amp;" in t and "odd name <b>" not in t)
    ok("updates: ready and held back", ">Update<" in t and ">Waiting<" in t and "#photos" in t and "tag-1" in t)
    ok("policy header", "default-src 'none'" in h["Content-Security-Policy"])
    ok("second environment", "no stacks" in get("/?env=2")[1])
    t = get("/s/immich?env=1")[1]; ok("stack page", "/c/immich-server?env=1" in t and "/do/s/immich/stop" in t and "held back" in t and 'value="1" checked' in t, t)
    ok("stack log, second container", "/data/log/immich-postgres?env=1" in get("/s/immich/log?env=1&c=immich-postgres")[1])
    ok("env file", "# keep me" in get("/s/immich/env?env=1")[1])
    ok("deploys", "pull access denied" in get("/s/immich/deploys?env=1")[1] and "web Started" in get("/s/immich/deploys/7?env=1")[1])
    ok("delete page", "x_data" in get("/s/immich/delete?env=1")[1])
    t = get("/c/jellyfin?env=1")[1]; ok("container page", "8096 to 8096/tcp" in t and "172.20.0.6" in t and "/s/jellyfin?env=1" in t and "Update jellyfin?" in t, t)
    ok("odd name page", get("/c/odd%20name%20%3Cb%3E%26?env=1")[0] == 200)
    ok("unknown container", "no container named" in get("/c/nope?env=1")[1])
    ok("files", "/c/jellyfin/files?env=1&amp;path=%2Fetc" in get("/c/jellyfin/files?env=1&path=/")[1] and "hello &lt;b&gt;" in get("/c/jellyfin/file?env=1&path=/notes.txt")[1])
    ok("inspect", "StartedAt" in get("/c/jellyfin/inspect?env=1")[1])
    s, t, _ = get("/data/log/jellyfin?env=1&tail=5"); ok("log", s == 200 and t.count("\n") == 5 and "\x1b" not in t and "<ok>" in t, repr(t))
    r = json.loads(get("/data/stats?env=1")[1]); ok("stats", {"name", "stack", "cpu", "memory"} <= set(r[0]) and any(x["stack"] == "immich" for x in r), r)
    # Parallel calls: a deleted environment, and one part failing
    ok("deleted environment falls back", "/s/immich?env=1" in get("/?env=9")[1])
    brk = lambda *ps: call("/break?" + "&".join("p=" + p for p in ps), base=f"http://127.0.0.1:{MOCK}")
    for p, path in (("/api/stacks", "/"), ("/api/containers", "/"), ("/api/environments", "/"), ("/api/stacks", "/s/immich?env=1")):
        brk(p); s, t, _ = get(path); ok(f"{path} says why when {p} fails", s == 502 and "database is locked" in t, t[-400:])
    brk("/api/tags", "/api/containers/pending-updates"); ok("page works without extras", "/s/immich?env=1" in get("/")[1] and get("/s/immich?env=1")[0] == 200)
    brk()
    # Smaller replies
    import gzip
    r = opener.open(urllib.request.Request(BASE + "/?env=1", headers={"Cookie": ck, "Accept-Encoding": "gzip"}))
    ok("pages are compressed", r.headers["Content-Encoding"] == "gzip" and b"immich" in gzip.decompress(r.read()))
    ok("unchanged page is not sent again", call("/?env=1", Cookie=ck, If_None_Match=r.headers["ETag"])[0] == 304)
    ok("no page without login, whatever the tag", call("/?env=1", If_None_Match=r.headers["ETag"])[0] == 303)
    ok("secrets are not compressed", "Content-Encoding" not in call("/s/immich/env?env=1", Cookie=ck, Accept_Encoding="gzip")[2])
    import re
    css = re.search(r"/app\.css\?v=\w+", get("/?env=1")[1])[0]
    ok("files are kept only at their version", "immutable" in call(css)[2]["Cache-Control"] and "immutable" not in call("/app.css?v=x")[2]["Cache-Control"])
    ok("log by old id falls back to the name", get("/data/log/jellyfin?env=1&id=gone&tail=5")[0] == 200)
    # What is refused
    same = dict(Cookie=ck, Sec_Fetch_Site="same-origin")
    post = lambda p, body=None: call(p, "POST", json.dumps(body).encode() if body is not None else None, **same)
    n0 = len(calls())
    ok("cross-site refused", call("/do/c/jellyfin/stop?env=1", "POST", Cookie=ck, Sec_Fetch_Site="cross-site")[0] == 403)
    ok("cross-site shell refused", call("/run/jellyfin?env=1", "POST", b'{"command":"id"}', Cookie=ck, Origin="https://evil.example")[0] == 403)
    ok("GET changes nothing", get("/do/c/jellyfin/stop?env=1")[0] in (404, 405))
    ok("unlisted actions", post("/do/c/jellyfin/remove?env=1")[0] == 404 and post("/do/s/immich/prune?env=1")[0] == 404 and post("/save/s/immich/other?env=1", {})[0] == 404)
    ok("empty compose refused", post("/save/s/immich/compose?env=1", {"content": " "})[0] == 400)
    ok("whole file system refused", all(post("/save/c/jellyfin/remove?env=1", {"path": p})[0] == 400 for p in ("/", "//", "/.", "/etc/..")))
    ok("nothing reached Dockhand", len(calls()) == n0, calls()[n0:])
    # Background jobs
    def job(path):
        s, t, _ = post(path); ok(path + " accepted", s == 202, t); i = json.loads(t)["id"]
        for _ in range(100):
            j = json.loads(get(f"/data/job/{i}")[1])
            if j["phase"] in ("done", "failed"): return j["phase"], j["message"]
            time.sleep(0.1)
        sys.exit("job did not end: " + path)
    done = ("done", "")
    ok("restart", job("/do/c/jellyfin/restart?env=1") == done and calls()[-1][0] == "/api/containers/000000000001/restart?env=1", calls())
    ok("stop", job("/do/c/jellyfin/stop?env=1") == done and "/do/c/jellyfin/start" in get("/c/jellyfin?env=1")[1])
    ok("pause", job("/do/c/immich-postgres/pause?env=1") == done and "unpause" in get("/c/immich-postgres?env=1")[1])
    ok("Dockhand's reason is shown", job("/do/c/bookstack/stop?env=1") == ("failed", "This container is protected"))
    ok("stack update takes only its ready containers", job("/do/s/jellyfin/update?env=1") == done and json.loads(calls()[-1][1]) == {"containerIds": ["000000000001"]})
    ok("no update left", post("/do/s/jellyfin/update?env=1")[0] == 502)
    ok("same address after the id changed", get("/c/jellyfin?env=1")[0] == 200)
    t0 = time.time(); s, t, _ = post("/do/s/immich/deploy?env=1"); ok("deploy answers at once", s == 202 and time.time() - t0 < 0.5)
    ok("second job on the same stack refused", post("/do/s/immich/stop?env=1")[0] == 409)
    ok("nor one on a container in it", post("/do/c/immich-server/restart?env=1")[0] == 409)
    ok("pages work meanwhile", get("/")[0] == 200); time.sleep(1.5)
    ok("deployed", json.loads(get(f"/data/job/{json.loads(t)['id']}")[1])["phase"] == "done" and json.loads(calls()[-1][1])["pull"] is True)
    ids = [json.loads(post(f"/do/s/s{i}/restart?env=1")[1])["id"] for i in range(8)]; time.sleep(3.5)
    ok("more jobs than runners all finish", all(json.loads(get(f"/data/job/{i}")[1])["phase"] == "done" for i in ids))
    ok("failure inside a 200", job("/do/s/broken/deploy?env=1") == ("failed", "compose file has an error"))
    ok("recreate and down", job("/do/s/immich/recreate?env=1") == done and "mode=recreate" in calls()[-1][0] and job("/do/s/immich/down?env=1") == done)
    ok("check", job("/do/check?env=1") == done)
    # Quick actions
    call("/fresh-updates", base=f"http://127.0.0.1:{MOCK}")
    t = get("/")[1]; ok("start page: what is broken, and update all", 'data-bad="whisper Exited (137"' in t and "/do/c/whisper/start?env=1" in t and "/do/update-all?env=1" in t)
    t = get("/panel/s/immich?env=1")[1]; ok("stack panel", "/do/s/immich/restart?env=1" in t and "/c/immich-server/shell?env=1" in t and "<html" not in t, t)
    t = get("/panel/c/odd%20name%20%3Cb%3E%26?env=1"); ok("container panel escapes", t[0] == 200 and "<b>&" not in t[1] and "/do/c/odd%20name%20%3Cb%3E%26/restart?env=1" in t[1], t[1])
    ok("no panel for strangers", call("/panel/s/immich?env=1")[0] == 303 and call("/do/update-all?env=1", "POST", b"")[0] == 401)
    had = len(calls()); r = job("/do/update-all?env=1"); ok("update all is one batch", r == done and len(calls()) == had + 1 and len(json.loads(calls()[-1][1])["containerIds"]) == 2, (r, calls()[had:]))
    ok("nothing left to update", post("/do/update-all?env=1")[0] == 502 and "update-all" not in get("/")[1])
    # Editing
    import html, re
    t = get("/s/immich/compose?env=1")[1]; hsh = re.search(r'name="hash" value="([^"]+)"', t)[1]
    new = "services:\n  app:\n    image: y # \u00e9 <&>\n"
    s, t, _ = post("/save/s/immich/compose?env=1", {"content": new, "hash": hsh}); ok("save compose", s == 200 and json.loads(t)["hash"] not in ("", hsh), t)
    ok("saved exactly", new == html.unescape(re.search(r"<textarea[^>]*>\n(.*?)</textarea>", get("/s/immich/compose?env=1")[1], re.S)[1]))
    s, t, _ = post("/save/s/immich/compose?env=1", {"content": "x", "hash": hsh}); ok("a change made elsewhere is not overwritten", s == 502 and "changed on disk" in t)
    ok("check compose", json.loads(post("/check/immich?env=1", {"content": "services:"})[1])["findings"][0]["line"] == 2)
    ok("tags", post("/save/s/books/tags?env=1", {"ids": ["2"]})[0] == 200 and json.loads(calls()[-1][1]) == {"tagIds": [2]})
    ok("untag", post("/save/s/books/tags?env=1", {})[0] == 200 and json.loads(calls()[-1][1]) == {"tagIds": []})
    ok("create stack", post("/save/new?env=1", {"name": "fresh", "content": new, "extra": "A=1\n"})[0] == 200 and json.loads(calls()[-1][1])["start"] is False and get("/s/fresh?env=1")[0] == 200)
    ok("delete keeps files by default", job("/do/s/fresh/delete?env=1") == done and "volumes=false&files=false" in calls()[-1][0] and get("/s/fresh?env=1")[0] == 502)
    ok("adopt", "/mnt/old/compose.yaml" in get("/adopt?env=1")[1] and post("/save/adopt?env=1", {"name": "old", "path": "/mnt/old/compose.yaml"})[0] == 200)
    ok("file save, create, remove", all(post(f"/save/c/jellyfin/{w}?env=1", {"path": "/a b&c", "content": "z", "kind": "file"})[0] == 200 for w in ("file", "create", "remove")) and "path=%2Fa%20b%26c" in calls()[-1][0], calls()[-3:])
    # Shell (the mock runs the commands on this machine)
    run = lambda c, cwd="/": json.loads(post("/run/jellyfin?env=1", {"command": c, "cwd": cwd})[1])
    ok("shell output", run("echo 'a  $b' \"q\"") == {"stdout": "a  $b q\n", "stderr": "", "exit_code": 0, "cwd": "/"}, run("echo 'a  $b' \"q\""))
    ok("shell keeps the directory", run("cd /usr && pwd")["cwd"] == "/usr" and run("pwd", "/usr")["stdout"] == "/usr\n")
    ok("shell errors", run("ls /nope")["stderr"] != "" and run("false")["exit_code"] == 1 and run("exit 3", "/usr") == {"stdout": "", "stderr": "", "exit_code": 3, "cwd": "/usr"})
    ok("the directory is not run as code", run("pwd", "/$(touch /tmp/dhm-injected)")["stdout"] == "" and not os.path.exists("/tmp/dhm-injected"))
    before = len(calls())
    for bad in ("..%2F..%2Fsettings", "%2e%2e"):
        s, t, _ = post(f"/do/s/{bad}/stop?env=1"); time.sleep(0.5); ok(f"stack name {bad} does not reach Dockhand", len(calls()) == before, calls()[before:])
    ok("output cannot fake the directory", run("echo --bloodhand-cwd--/tmp; exit 0", "/usr")["cwd"] == "/usr")
    gone = run("echo ran", "/no/such/dir")
    ok("no command in the wrong directory", gone["stdout"] == "" and "was not run" in gone["stderr"] and gone["exit_code"] == 1, gone)
    # Address, health, token, guessing
    ok("no login form at a plain address", call("/login")[0] == 421 and call("/login", Host="dock.example.net")[0] == 200)
    import socket
    def head_only(path, n):
        with socket.create_connection(("127.0.0.1", PORT), 5) as c:
            c.sendall(f"POST {path} HTTP/1.1\r\nHost: dock.example.net\r\nContent-Length: {n}\r\n\r\n".encode()); return c.recv(12)
    ok("a stranger's body is not read", head_only("/save/new?env=1", 1000000) == b"HTTP/1.1 401" and head_only("/login", 5000) == b"HTTP/1.1 413")
    ok("foreign host refused", call("/login", Host="evil.example")[0] == 421)
    ok("--health", subprocess.run([prog, "--health"], env=dict(os.environ, PORT=str(PORT))).returncode == 0)
    ok("token never sent to the phone", all("dh_mock" not in call(p, Cookie=ck)[1] for p in ("/", "/s/immich", "/c/jellyfin", "/app.js")))
    ok("guessing pauses", [call("/login", "POST", b"password=nope")[0] for _ in range(12)][-1] == 429)
    ok("sessions survive that", call("/", Cookie=ck)[0] == 200)
    app.terminate(); ok("stops on SIGTERM", app.wait(10) == 0)
    app = start(token="dh_wrong")
    s, t, _ = call("/", Cookie=ck); ok("session survives a restart; bad token is explained", s == 502 and "refused the API token" in t, t)
    app.terminate(); app.wait(10)
    app = start(DOCKHAND_URL="http://127.0.0.1:9")
    ok("Dockhand down", "did not answer" in call("/", Cookie=ck)[1])
    app.terminate(); app.wait(10)
    app = start(APP_PASSWORD="short"); ok("short password refused", app.poll() == 1)
    print(f"{n} end-to-end checks passed")
finally:
    app.kill(); mock.kill()
