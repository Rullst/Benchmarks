# Cot (Rust)

Django-inspired batteries-included Rust web framework (`cot` 0.8.0).

## Configuration

- **Server / Runtime**: Cot `0.8.0` on Tokio multi-threaded runtime with `debug = false` and `register_panic_hook = false`.
- **Database**: Cot ORM (`#[model(model_type = "internal")]`, `get_by_primary_key`, `Query`, `update`, and transactions via `db.begin()` / `tx.commit()`). Note that `cot::config::DatabaseConfig` in `0.8.0` only exposes `url`, so SQLx uses its default pool limit (`10`) rather than `DB_POOL_SIZE` (`16`).
- **Templates**: Compiled Askama (`0.16`) HTML templates matching Cot's default template stack.
- **Sessions & Auth**: Cot's built-in `SessionMiddleware` backed by PostgreSQL (`cot__session` table created in `db.sql`), `AuthMiddleware`, and a custom `AuthBackend` verifying `users.password_argon2id` via `password-auth` (`argon2`) on Tokio's blocking pool (`spawn_blocking`).
- **CSRF**: Cot `0.8.0` does not ship built-in CSRF middleware, so `/form` and `/login` store a 32-byte random token in `cot::session::Session` and compare the submitted `csrf_token` field with `subtle::ConstantTimeEq`.

## Endpoints

Implements all 12 benchmark endpoints (`/text`, `/json`, `/html`, `/db-single`, `/queries`, `/updates`, `/fortunes`, `/world/{id}`, `/worlds`, `PUT /world/{id}`, `/form`, `/login`, `/me`).
