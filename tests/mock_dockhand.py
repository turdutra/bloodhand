"""A stand-in for Dockhand's API with made-up containers. Usage: mock_dockhand.py PORT
Shell commands really run, on this machine. Shapes follow the manual and its OpenAPI document; they were not recorded from a real Dockhand."""
import hashlib, json, random, re, subprocess, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs, unquote

TOKEN = "dh_mock"
C = [dict(id=f"{i:012x}", name=n, image=im, state=s, status=st) for i, (n, im, s, st) in enumerate([
    ("jellyfin", "jellyfin/jellyfin:latest", "running", "Up 3 days (healthy)"),
    ("immich-server", "ghcr.io/immich-app/immich-server:release", "running", "Up 3 days (healthy)"),
    ("immich-postgres", "postgres:16", "running", "Up 3 days"),
    ("bookstack", "lscr.io/linuxserver/bookstack:latest", "running", "Up 2 hours (unhealthy)"),
    ("whisper", "whisper:local", "exited", "Exited (137) 5 hours ago"),
    ("audiobookshelf", "ghcr.io/advplyr/audiobookshelf:latest", "running", "Up 6 days"),
    ("odd name <b>&", "test:1", "running", "Up 1 minute"),
], 1)]
UPDATES = {"jellyfin", "audiobookshelf"}
HELD = {"immich-server"}
STACKS = {"immich": "immich", "jellyfin": "jellyfin", "whisper": "whisper", "books": "bookstack"}
FILES = {"compose": {}, "env/raw": {"immich": "# keep me\nDB_PASSWORD=x\n"}}
TAGS = {"immich": [1]}
CALLS = []
SLOW = 0.8
BROKEN = set()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, status, v):
        b = json.dumps(v).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def text(self, t):
        b = t.encode(); self.send_response(200); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def go(self):
        u = urlsplit(self.path); q = parse_qs(u.query); one = lambda k: q.get(k, [""])[0]; p = u.path
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        if p == "/calls": return self.out(200, CALLS)
        if p == "/fresh-updates": UPDATES.update({"jellyfin", "audiobookshelf"}); return self.out(200, {})
        if p == "/break": BROKEN.clear(); BROKEN.update(q.get("p", [])); return self.out(200, {})
        if p in BROKEN: return self.out(500, {"error": "database is locked"})
        if self.headers.get("Authorization") != f"Bearer {TOKEN}": return self.out(401, {"error": "Unauthorized"})
        if self.command != "GET": CALLS.append([self.path, body])
        if p == "/api/environments": return self.out(200, [{"id": 1, "name": "nas"}, {"id": 2, "name": "pi"}])
        if p == "/api/tags": return self.out(200, {"tags": [{"id": 1, "name": "photos", "color": "#00f"}, {"id": 2, "name": "media", "color": "#f00"}]})
        if p == "/api/stacks/scan": return self.out(200, {"discovered": [{"name": "old", "composePath": "/mnt/old/compose.yaml"}], "adopted": [], "skipped": [], "errors": []})
        if p == "/api/stacks/adopt": return self.out(200, {"adopted": [json.loads(body)["stacks"][0]["name"]], "failed": []})
        if m := re.fullmatch(r"/api/containers/([^/]+)/exec/run", p):
            if one("envId") != "1": return self.out(400, {"error": "envId missing"})
            r = subprocess.run(json.loads(body)["cmd"], capture_output=True, text=True, timeout=20)
            return self.out(200, {"stdout": r.stdout, "stderr": r.stderr, "exitCode": r.returncode})
        if q.get("env") == ["2"]: return self.out(200, [])
        if q.get("env") != ["1"]: return self.out(400, {"error": "env missing"})
        if p == "/api/containers": return self.out(200, C)
        if p == "/api/containers/pending-updates":
            return self.out(200, {"pendingUpdates": [dict(containerId=c["id"], containerName=c["name"], currentImage=c["image"], hasImageUpdate=c["name"] in UPDATES, **({"releaseAgeRemainingHours": 12} if c["name"] in HELD else {})) for c in C if c["name"] in UPDATES | HELD]})
        if p == "/api/containers/check-updates": return self.out(200, {"success": True})
        if p == "/api/containers/batch-update":
            for c in C:
                if c["id"] in json.loads(body)["containerIds"]: UPDATES.discard(c["name"]); c["id"] = "f" + c["id"][1:]
            return self.out(200, {"success": True})
        if p == "/api/containers/stats":
            return self.out(200, [dict(id=c["id"], name=c["name"], stack=next((k for k, v in STACKS.items() if c["name"].startswith(v)), None), cpuPercent=round(random.uniform(.5, 9), 2), memoryUsage=random.randint(300, 420) << 20, memoryLimit=32 << 30) for c in C if c["state"] == "running"])
        if p == "/api/stack-tags": return self.out(200, TAGS)
        if p == "/api/stacks" and self.command == "POST":
            j = json.loads(body); STACKS[j["name"]] = "\0"; FILES["compose"][j["name"]] = j["compose"]; return self.out(200, {"success": True})
        if p == "/api/stacks":
            return self.out(200, [dict(name=n, status="running", containers=[c["id"] for c in C if c["name"].startswith(v)],
                containerDetails=[c for c in C if c["name"].startswith(v)]) for n, v in STACKS.items()])
        if m := re.fullmatch(r"/api/stacks/([^/]+)", p):
            if self.command == "DELETE": STACKS.pop(unquote(m[1]), None); return self.out(200, {"success": True})
        if m := re.fullmatch(r"/api/stacks/([^/]+)/(compose|env/raw)", p):
            n = unquote(m[1]); f = FILES[m[2]]; text = f.get(n, "services:\n  app:\n    image: x\n" if m[2] == "compose" else ""); h = hashlib.sha1(text.encode()).hexdigest()
            if self.command == "GET": return self.out(200, {"content": text, "hash": h})
            j = json.loads(body)
            if j.get("expectedHash", h) != h: return self.out(409, {"error": "The file changed on disk since you opened it"})
            f[n] = j["content"]; return self.out(200, {"success": True})
        if m := re.fullmatch(r"/api/stacks/([^/]+)/tags", p): TAGS[unquote(m[1])] = json.loads(body)["tagIds"]; return self.out(200, {"tagIds": TAGS[unquote(m[1])]})
        if m := re.fullmatch(r"/api/stacks/([^/]+)/validate", p):
            bad = "image:" not in json.loads(body)["compose"]
            return self.out(200, {"findings": [{"ruleId": "x", "severity": "error", "message": "service has no image", "hint": "Add image.", "line": 2}] if bad else [], "counts": {}})
        if re.fullmatch(r"/api/stacks/([^/]+)/delete-preview", p): return self.out(200, {"stackName": "x", "stackDir": "/data/stacks/x", "namedVolumes": ["x_data"], "canDeleteFiles": True})
        if re.fullmatch(r"/api/stacks/([^/]+)/deploys", p): return self.out(200, {"runs": [{"id": 7, "triggeredBy": "manual", "triggeredAt": "2026-12-24T10:00:00Z", "status": "success"}, {"id": 6, "triggeredBy": "webhook", "triggeredAt": "2026-12-20T10:00:00Z", "status": "failed", "errorMessage": "pull access denied"}]})
        if re.fullmatch(r"/api/stacks/([^/]+)/deploys/7/log", p): return self.text("Container web Recreated\nContainer web Started\n")
        if m := re.fullmatch(r"/api/stacks/([^/]+)/(start|stop|restart|deploy|down)", p):
            time.sleep(SLOW)
            if unquote(m[1]) == "broken": return self.out(200, {"success": False, "error": "compose file has an error"})
            return self.out(200, {"success": True, "output": "done"})
        if m := re.fullmatch(r"/api/containers/([^/]+)/inspect", p):
            return self.out(200, {"Id": m[1], "State": {"StartedAt": "2026-12-24T10:00:00Z"}, "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}}, "NetworkSettings": {"Ports": {"8096/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8096"}]}, "Networks": {"media": {"IPAddress": "172.20.0.6"}}}, "Mounts": [{"Source": "/mnt/pool/jellyfin/config", "Destination": "/config", "RW": True}]})
        if re.fullmatch(r"/api/containers/([^/]+)/files", p): return self.out(200, {"path": one("path"), "entries": [{"name": "notes.txt", "type": "file", "size": 2100}, {"name": "etc", "type": "directory", "size": 0}]})
        if re.fullmatch(r"/api/containers/([^/]+)/files/content", p): return self.out(200, {"content": "hello <b>\n", "path": one("path")} if self.command == "GET" else {"success": True})
        if re.fullmatch(r"/api/containers/([^/]+)/files/(create|delete)", p): return self.out(200, {"success": True})
        if m := re.fullmatch(r"/api/containers/([^/]+)/(logs|start|stop|restart|pause|unpause)", p):
            c = next((c for c in C if c["id"] == m[1]), None)
            if not c: return self.out(404, {"error": "No such container"})
            if m[2] == "logs":
                n = int(q["tail"][0])
                return self.out(200, {"logs": "".join(f"\x1b[32m{time.strftime('%H:%M:%S', time.gmtime(time.time()-3*i))}\x1b[0m INFO  request {i} handled for {c['name']} <ok>\r\n" for i in range(min(n, 400), 0, -1))})
            if c["name"] == "bookstack" and m[2] == "stop": return self.out(409, {"error": "This container is protected"})
            c["state"], c["status"] = ("exited", "Exited (0) 1 second ago") if m[2] == "stop" else ("paused", "Up 1 minute (Paused)") if m[2] == "pause" else ("running", "Up 1 second")
            return self.out(200, {"success": True})
        self.out(404, {"error": "not mocked"})
    do_GET = do_POST = do_PUT = do_DELETE = go

class Quiet(ThreadingHTTPServer):
    # BloodHand drops calls it no longer needs.
    def handle_error(self, *a):
        if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(*a)

Quiet(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
