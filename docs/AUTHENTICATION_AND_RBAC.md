# Authentication, SQL user storage, and RBAC

SentinelGraph uses database-backed user identities and short-lived JWT access tokens for API authorization.

## Security defaults

- Passwords are hashed with Argon2id through `pwdlib`; plaintext passwords are never stored or returned.
- Access tokens are signed with HS256 and expire after 30 minutes by default.
- The signing key is supplied through `SENTINELGRAPH_JWT_SECRET_KEY`; there is no insecure built-in production key.
- The API loads the user and current role from SQL for every protected request. Role changes and account deactivation therefore take effect immediately, even for an already-issued token.
- New public registrations are always assigned the `viewer` role. The public registration request does not accept a role.
- The first administrator is created through an interactive CLI command, not through public registration.
- Disabled accounts cannot use existing tokens.

## Roles and permissions

| Role | Read model status | Score transactions | List/manage users |
|---|---:|---:|---:|
| `viewer` | Yes | No | No |
| `analyst` | Yes | Yes | No |
| `admin` | Yes | Yes | Yes |

The API enforces permissions server-side. Hiding dashboard controls is only a usability feature and is not an authorization boundary.

Administrators can promote viewers to analysts or administrators, demote accounts, and deactivate/reactivate users. The API prevents demoting or deactivating the last active administrator and prevents administrators from deactivating their own account.

## User database

SQLAlchemy stores users in the `users` table:

- `id`: primary key
- `email`: unique, normalized email address
- `full_name`: display name
- `password_hash`: Argon2 password hash
- `role`: `viewer`, `analyst`, or `admin`
- `is_active`: account status
- `created_at`, `updated_at`, `last_login_at`: timestamps

The default local database is `sqlite:///./data/sentinelgraph.db`. The file is excluded from Git and its mode is restricted to owner read/write where the platform supports POSIX permissions. Set `SENTINELGRAPH_DATABASE_URL` to a managed SQL database URL for a multi-instance deployment, for example `postgresql+psycopg://user:password@db-host:5432/sentinelgraph`. The PostgreSQL Psycopg driver is included. SQLite is intended for local/single-instance use.

The initial implementation creates the schema on startup. Before applying future schema changes to a production database, introduce and run versioned migrations (for example, Alembic); do not rely on `create_all` as a migration system.

## Local setup

1. Generate a unique signing secret and put it in the root `.env` file:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Set the output as `SENTINELGRAPH_JWT_SECRET_KEY`. Use a different secret in every environment. Do not commit `.env`.

2. Install dependencies, apply versioned schema migrations, and start the API:

   ```powershell
   python -m pip install -e ".[dev]"
   uvicorn sentinelgraph.api.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. In another terminal, create the first administrator. The password is entered interactively and is not included in shell history:

   ```powershell
   sentinelgraph create-admin --email admin@example.com --name "SentinelGraph Admin"
   ```

4. Sign in through the dashboard or API. Registering through the public endpoint creates a viewer account; an administrator must promote it to analyst if transaction scoring is required. For the Docker Compose setup, bootstrap the administrator against the persisted database with `docker compose run --rm api sentinelgraph create-admin --email admin@example.com --name "SentinelGraph Admin"`.

## Authentication API

- `POST /api/v1/auth/register`: JSON registration; always creates a viewer; password must be at least 12 characters.
- `POST /api/v1/auth/login`: OAuth2 password form fields `username` (email) and `password`; returns `access_token`, `token_type`, `expires_in`, and public user data.
- `GET /api/v1/auth/me`: current authenticated user's public profile.
- `GET /api/v1/auth/users`: admin only.
- `PATCH /api/v1/auth/users/{user_id}/role`: admin only; body `{"role":"analyst"}`.
- `PATCH /api/v1/auth/users/{user_id}/active`: admin only; body `{"is_active":false}`.

Protected endpoints use the standard header:

```http
Authorization: Bearer <access_token>
```

The scoring endpoints require analyst or admin. Model metadata requires any authenticated role.

## Token lifecycle and deployment notes

- Access-token lifetime is configured with `SENTINELGRAPH_JWT_ACCESS_TOKEN_MINUTES` (5–1440 minutes; default 30).
- This release intentionally has no refresh-token or server-side token-revocation store. Signing out clears the browser's in-memory token; the token remains usable until expiry unless its user is disabled. Keep access tokens short-lived.
- The dashboard holds the JWT in React memory only, not localStorage. Reloading the page requires signing in again.
- Require HTTPS outside localhost. Do not expose the JWT signing secret or database file publicly.
- Public registration should be protected by rate limiting, abuse controls, and email-verification policy before exposing it to the internet.
- For production, use a managed SQL database, connection pooling, automated backups, migrations, centralized secret management, TLS, audit logging, and a dedicated identity provider if required by the deployment.
