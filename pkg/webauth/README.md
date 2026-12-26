# webauth

Login with one password for small self-hosted apps. No database: the key that signs session cookies is
derived from the password (Argon2id), so a new password ends every session.

- `Auth.new(app, password, secure)`, `password_ok`, `login_cookie`, `logged_in`, `logout_cookie`
- `Throttle`: ten guesses per ten minutes, for all callers together
- `cross_site_write` and `host_allowed`: check these on every request
