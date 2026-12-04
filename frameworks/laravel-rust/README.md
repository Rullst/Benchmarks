# Laravel for Rust

Laravel for Rust (`laravel-rust` 0.2.0) is an early `0.x` full-stack Rust web
framework built on Tokio, Axum, SQLx, and MiniJinja. This implementation follows
the official [Laravel for Rust](https://github.com/laravel/rust) starter skeleton
and [framework documentation](https://github.com/laravel/rust-framework/tree/0.x/docs).

| | |
| --- | --- |
| Version | `laravel-rust` 0.2.0 (exact pin and `Cargo.lock`) |
| Build | `cargo build --release --locked` with Rust 1.100.0 and the release profile every Rust implementation uses (`lto = "thin"`, `codegen-units = 1`, `strip = "symbols"`) |
| Features | `default-features = false`, `features = ["minijinja", "database-postgres"]` (`inertia` is left out because the suite renders HTML server-side with MiniJinja) |
| Server | `app::configure().run()`, binding `SERVER_HOST=0.0.0.0` and `PORT` (mapped to `server.port` in `src/config/server.rs`); Tokio starts one worker per available CPU (2) |
| Routing | `/text`, `/json`, `/db-single`, `/queries`, `/updates`, `/fortunes`, `/world/{id}`, `/worlds`, and `PUT /world/{id}` are stateless (`api` with `api_prefix("")`, and `/html`, `/fortunes` on `routing.routes`); `/form`, `/login`, and `/me` are in the `web` group (`EncryptCookies`, `StartSession`, `PreventRequestForgery`) |
| Database | Laravel ORM (`#[model]` on `World`, `Fortune`, and `User`), SQLx 0.9 PostgreSQL pool; `max_connections` mapped from `DB_POOL_SIZE` (16) in `src/config/database.rs` |
| Templates | MiniJinja 2 (`resources/views/*.html`) |
| Database endpoints | `/db-single`: `World::find_or_fail(1)`. `/queries`: `World::find_or_fail(id)` per row. `/updates`: `World::find_or_fail(id)` per row, a new random `randomNumber` (`!= current`), then `update!` per row sorted by `(id, index)` inside `db::transaction`. `/fortunes`: `Fortune::all()` (no `ORDER BY`), sorted in Rust, rendered with MiniJinja (`{{ ... }}` auto-escapes) |
| Request input (phase 2) | `GET /world/{id}` and `PUT /world/{id}`: `Params<i32>` (non-integer is 404); `World::find_or_fail(id)` (404 without a row). `GET /worlds`: explicit integer and range parsing from `request.uri().query()` (400/422 on non-integer or out-of-range, unknown keys ignored; `#[laravel::query]` is lenient for optional/default fields, so it is not used here), then one `World::query().filter(...).order_by(World::id).limit(...).offset(...).get()` query. `PUT /world/{id}`: strict `serde_json::from_slice` over `request.content()` so JSON string `"5"` is rejected (422) before any DB access (built-in `#[laravel::input]` / `Valid<T>` coerces numeric strings), range check `1..=10000`, then `World::find_or_fail(id)` and `update!` |
| CSRF | `PreventRequestForgery` in the `web` middleware group: accepts `Sec-Fetch-Site: same-origin` or the session token (`_token` field from `{{ csrf_field() }}` or `X-CSRF-TOKEN` / encrypted `XSRF-TOKEN` cookie), returning `419` on mismatch. Stateless routes (`api` / `routes`) are outside `web` so `PUT /world/{id}` requires no CSRF cookie |
| Sessions | Built-in `database` session driver (`sessions` table in `db.sql`, matching `laravel::session::table!()`) + `EncryptCookies` + `Auth<User>` session guard. `User` implements `Authenticatable` and `Users` implements `UserProvider` directly against the shared `users` table (`password_bcrypt`, no `remember_token` column). `POST /login` validates `LoginInput`, calls `auth.attempt`, and redirects to `/me`; `GET /me` extracts `Authenticated<User>` (reads `users` by primary key on every request via `Users::find`; returns 401 without a session) |
| Logging | none (`LOG_LEVEL=off`) |
| Image | `gcr.io/distroless/cc-debian12:nonroot` |

## Production settings

| Setting | Value | Source |
| --- | --- | --- |
| Allocator | `mimalloc::MiMalloc` global allocator (part of the official `laravel/rust` starter `src/main.rs`) | [laravel/rust `src/main.rs`](https://github.com/laravel/rust/blob/main/src/main.rs) |
| Environment | `APP_ENV=production`, `APP_DEBUG=false`, `APP_URL=http://127.0.0.1:8080` | [Deployment](https://github.com/laravel/rust-framework/blob/0.x/docs/deployment.md#environment-configuration) |
| Server | `SERVER_HOST=0.0.0.0`, `PORT` mapped to `server.port` in `src/config/server.rs`, Tokio defaults | [Deployment](https://github.com/laravel/rust-framework/blob/0.x/docs/deployment.md#running-the-server) |
| Database pool | `DB_POOL_SIZE` (16) mapped to `max_connections` in `src/config/database.rs`; SQLx defaults unchanged | [Database: Configuration](https://github.com/laravel/rust-framework/blob/0.x/docs/database.md#configuration) |
| Middleware | Default global middleware kept (`SecurityHeaders`, `TrustHosts` against `APP_URL`, `HandleCors`, `SpoofMethods`, `TrimStrings`, `ConvertEmptyStringsToNull`); `web` middleware (`EncryptCookies`, `StartSession`, `PreventRequestForgery`) scoped to `/form`, `/login`, and `/me` | [Middleware](https://github.com/laravel/rust-framework/blob/0.x/docs/middleware.md#laravels-default-middleware), [Routing](https://github.com/laravel/rust-framework/blob/0.x/docs/routing.md#the-default-route-files) |
| Sessions | `SESSION_DRIVER=database` (starter `.env.example` default); `sessions` schema from `laravel::session::table!()` | [Session](https://github.com/laravel/rust-framework/blob/0.x/docs/session.md#the-database-session-table) |
| Hashing | `BCRYPT_ROUNDS=10` (matches `bench/db/phase2.sql` hashes; `laravel::hash::check` verifies `$2b$` natively) | [Hashing](https://github.com/laravel/rust-framework/blob/0.x/docs/hashing.md#configuration) |
| Logging | `LOG_LEVEL=off` | [Logging](https://github.com/laravel/rust-framework/blob/0.x/docs/logging.md#log-levels) |
