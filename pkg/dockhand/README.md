# dockhand

A client for Dockhand's REST API: environments, containers, logs, stacks and image updates.

```blood
let d = dockhand.Config { base_url: "http://dockhand:3000", token: "dh_..." }
for c in dockhand.containers(d, "1")? { std.sys.Stdio.eprintln("${c.name}: ${c.status}") }
```

Calls need an `http.Client` that allows http and private addresses, and fail with `dockhand.Error`
(`describe()` gives a sentence to show).
