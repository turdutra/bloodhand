# webapp

What a small web app needs around its pages.

- `serve(port, routes, limits, signals)`: requests go to your `http.WorkerHandler`, after your
  `Gate` let them through (it sees a request before its body is read); stops on SIGTERM
- `query`, `form`, `param`, `error`, `see_other`, `harden` (security headers, no inline script)
- `Manifest`, `live_service_worker`, `png`: installing the app on a phone
