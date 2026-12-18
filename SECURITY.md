# Security

## Report a problem

Use **Report a vulnerability** on the Security tab of this repository if it is available. Otherwise open an issue that asks for a private contact, without details.

## Protections

| Risk | Protection |
|---|---|
| Stolen passwords | Argon2id hashes, 12 characters or more, limits per address and per account, the same answer for unknown accounts |
| Stolen sessions | Random tokens stored as hashes, `HttpOnly`, `Secure` and `SameSite=Strict` cookies, real sign-out on the server |
| Cross-site requests | CSRF token on every change, no cross-origin access by default |
| Access to other people's data | Every task, file and report checks its owner, and answers 404 to everyone else |
| Missing permissions | Roles: administrator, member and viewer (read only) |
| SQL injection | SQLAlchemy with bound parameters only |
| Script injection | React escapes text, and a content security policy allows only the scripts of the build |
| Dangerous uploads | Allowed file types only, checks of size and content, downloads never open as a page, nothing is executed |
| Requests to internal systems through URL evidence | https on port 443 only, public addresses only, the checked address is the one used, no redirects |
| Large or frequent requests | Limits on body size, changes per minute, tasks and evidence |
| Leaked secrets | Values that look like credentials are hidden in reports, logs and AI prompts |
| Missing traces | Audit log of sign-ins and changes |

## Agent content and AI

Agent answers and evidence are untrusted data. The rules only read them. Text that tries to instruct the verifier raises the risk level and prevents an automatic "completed".

With an AI provider, submitted text is marked as data between random markers, and the answer must match a fixed structure. Even a fully manipulated answer cannot improve a result.

If you set up an AI provider, task text and parts of the evidence are sent to it. Hiding credentials works by pattern and can miss some, so do not submit secrets.

## Known gaps

- There is no email verification, password reset by email or second factor. An administrator can disable accounts. Set `ALLOW_REGISTRATION=false` for a private server.
- Rate limits are per server process and reset on restart.
