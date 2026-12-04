use std::any::Any;
use std::borrow::Cow;
use std::collections::HashMap;
use std::sync::Arc;

use askama::Template;
use async_trait::async_trait;
use cot::auth::{Auth, AuthBackend, AuthError, User, UserId};
use cot::config::{
    DatabaseConfig, MiddlewareConfig, ProjectConfig, SameSite, SecretKey, SessionMiddlewareConfig,
    SessionStoreConfig, SessionStoreTypeConfig,
};
use cot::db::query::{Expr, ExprOrd, ExprSort, Query};
use cot::db::{Database, Model, model};
use cot::html::Html;
use cot::json::Json;
use cot::middleware::{AuthMiddleware, SessionMiddleware};
use cot::project::{
    AppBuilder, AuthBackendContext, Bootstrapper, MiddlewareContext, RegisterAppsContext,
    RootHandler, RootHandlerBuilder,
};
use cot::request::extractors::Path;
use cot::request::Request;
use cot::response::{IntoResponse, Response, ResponseExt};
use cot::router::method::get;
use cot::router::{Route, Router};
use cot::session::Session;
use cot::{App, Body, Project, StatusCode};
use rand::{Rng, RngExt};
use serde::Serialize;
use subtle::ConstantTimeEq;

const WORLD_COUNT: i32 = 10_000;
const EXTRA_FORTUNE: &str = "Additional fortune added at request time.";
const CSRF_SESSION_KEY: &str = "csrf_token";
const DEFAULT_SECRET_KEY: &str = "cot-bench-secret-key-0123456789abcdef0123456789abcdef";

#[derive(Debug, Clone)]
#[model(model_type = "internal", table_name = "world")]
struct World {
    #[model(primary_key)]
    id: i32,
    #[model(field_name = "randomnumber")]
    random_number: i32,
}

#[derive(Debug, Clone)]
#[model(model_type = "internal", table_name = "fortune")]
struct Fortune {
    #[model(primary_key)]
    id: i32,
    message: String,
}

#[derive(Debug, Clone)]
#[model(model_type = "internal", table_name = "users")]
struct BenchUser {
    #[model(primary_key)]
    id: i32,
    username: String,
    display_name: String,
    password_argon2id: String,
}

#[derive(Serialize)]
struct MessageJson {
    message: &'static str,
}

#[derive(Serialize)]
struct WorldJson {
    id: i32,
    #[serde(rename = "randomNumber")]
    random_number: i32,
}

impl From<&World> for WorldJson {
    fn from(world: &World) -> Self {
        Self {
            id: world.id,
            random_number: world.random_number,
        }
    }
}

#[derive(Serialize)]
struct MeJson {
    id: i64,
    username: String,
    #[serde(rename = "displayName")]
    display_name: String,
}

#[derive(Template)]
#[template(path = "hello.html")]
struct HelloTemplate<'a> {
    name: &'a str,
}

#[derive(Template)]
#[template(path = "fortunes.html")]
struct FortunesTemplate<'a> {
    fortunes: &'a [Fortune],
}

#[derive(Template)]
#[template(path = "form.html")]
struct FormTemplate<'a> {
    csrf_token: &'a str,
}

#[derive(Template)]
#[template(path = "form_result.html")]
struct FormResultTemplate<'a> {
    name: &'a str,
    random_number: i32,
}

#[derive(Template)]
#[template(path = "login.html")]
struct LoginTemplate<'a> {
    csrf_token: &'a str,
}

struct Credentials {
    username: String,
    password: String,
}

#[derive(Debug, Clone)]
struct AuthUserRecord {
    id: i32,
    username: String,
}

impl User for AuthUserRecord {
    fn id(&self) -> Option<UserId> {
        Some(UserId::Int(i64::from(self.id)))
    }

    fn username(&self) -> Option<Cow<'_, str>> {
        Some(Cow::Borrowed(&self.username))
    }

    fn is_active(&self) -> bool {
        true
    }

    fn is_authenticated(&self) -> bool {
        true
    }
}

#[derive(Clone)]
struct BenchAuthBackend {
    db: Database,
}

#[async_trait]
impl AuthBackend for BenchAuthBackend {
    async fn authenticate(
        &self,
        credentials: &(dyn Any + Send + Sync),
    ) -> cot::auth::Result<Option<Box<dyn User + Send + Sync>>> {
        let Some(creds) = credentials.downcast_ref::<Credentials>() else {
            return Err(AuthError::CredentialsTypeNotSupported);
        };
        let row = Query::<BenchUser>::new()
            .filter(Expr::eq(
                Expr::field("username"),
                Expr::value(creds.username.clone()),
            ))
            .get(&self.db)
            .await
            .map_err(AuthError::backend_error)?;
        let Some(user) = row else {
            return Ok(None);
        };
        let password = creds.password.clone();
        let hash = user.password_argon2id.clone();
        let valid = tokio::task::spawn_blocking(move || {
            password_auth::verify_password(&password, &hash).is_ok()
        })
        .await
        .map_err(AuthError::backend_error)?;
        if !valid {
            return Ok(None);
        }
        Ok(Some(Box::new(AuthUserRecord {
            id: user.id,
            username: user.username,
        })))
    }

    async fn get_by_id(&self, id: UserId) -> cot::auth::Result<Option<Box<dyn User + Send + Sync>>> {
        let Some(id_i64) = id.as_int() else {
            return Err(AuthError::UserIdTypeNotSupported);
        };
        let Ok(id_i32) = i32::try_from(id_i64) else {
            return Ok(None);
        };
        let row = BenchUser::get_by_primary_key(&self.db, id_i32)
            .await
            .map_err(AuthError::backend_error)?;
        Ok(row.map(|user| {
            Box::new(AuthUserRecord {
                id: user.id,
                username: user.username,
            }) as Box<dyn User + Send + Sync>
        }))
    }
}

fn plain_text(status: StatusCode, body: impl Into<Body>) -> Response {
    Response::builder()
        .status(status)
        .header(cot::http::header::CONTENT_TYPE, "text/plain; charset=utf-8")
        .body(body.into())
        .expect("valid response")
}

fn render_html<T: Template>(status: StatusCode, tpl: &T) -> cot::Result<Response> {
    let rendered = tpl.render()?;
    Html::new(rendered).with_status(status).into_response()
}

fn parse_query_map(raw_query: Option<&str>) -> Vec<(String, String)> {
    match raw_query {
        Some(q) => form_urlencoded::parse(q.as_bytes())
            .map(|(k, v)| (k.into_owned(), v.into_owned()))
            .collect(),
        None => Vec::new(),
    }
}

fn clamp_queries(raw_query: Option<&str>) -> usize {
    for (k, v) in parse_query_map(raw_query) {
        if k == "queries" {
            return match v.parse::<i32>() {
                Ok(n) => n.clamp(1, 500) as usize,
                Err(_) => 1,
            };
        }
    }
    1
}

async fn read_body_bytes(request: Request) -> cot::Result<Vec<u8>> {
    let (_, body) = request.into_parts();
    let bytes = body
        .into_bytes()
        .await?;
    Ok(bytes.to_vec())
}

async fn get_or_create_csrf_token(session: &Session) -> cot::Result<String> {
    if let Ok(Some(existing)) = session.get::<String>(CSRF_SESSION_KEY).await
        && !existing.is_empty()
    {
        return Ok(existing);
    }
    let mut bytes = [0u8; 32];
    rand::rng().fill_bytes(&mut bytes);
    let token: String = bytes.iter().map(|b| format!("{b:02x}")).collect();
    session.insert(CSRF_SESSION_KEY, token.clone()).await?;
    Ok(token)
}

async fn verify_csrf_token(session: &Session, submitted: Option<&str>) -> bool {
    let Some(submitted) = submitted else {
        return false;
    };
    let Ok(Some(expected)) = session.get::<String>(CSRF_SESSION_KEY).await else {
        return false;
    };
    !expected.is_empty()
        && submitted.len() == expected.len()
        && submitted.as_bytes().ct_eq(expected.as_bytes()).into()
}

fn parse_form_fields(body: &[u8]) -> HashMap<String, String> {
    form_urlencoded::parse(body)
        .map(|(k, v)| (k.into_owned(), v.into_owned()))
        .collect()
}

async fn text_handler() -> Response {
    plain_text(StatusCode::OK, "Hello World")
}

async fn json_handler() -> Json<MessageJson> {
    Json(MessageJson {
        message: "Hello World",
    })
}

async fn html_handler() -> cot::Result<Response> {
    render_html(StatusCode::OK, &HelloTemplate { name: "World" })
}

async fn db_single_handler(db: Database) -> cot::Result<Response> {
    let Some(world) = World::get_by_primary_key(&db, 1).await? else {
        return Ok(plain_text(StatusCode::NOT_FOUND, "Not found"));
    };
    Json(WorldJson::from(&world)).into_response()
}

async fn queries_handler(db: Database, request: Request) -> cot::Result<Json<Vec<WorldJson>>> {
    let count = clamp_queries(request.uri().query());
    let mut results = Vec::with_capacity(count);
    for _ in 0..count {
        let id = rand::rng().random_range(1..=WORLD_COUNT);
        let world = World::get_by_primary_key(&db, id)
            .await?
            .expect("world row 1..=10000 exists");
        results.push(WorldJson::from(&world));
    }
    Ok(Json(results))
}

async fn updates_handler(db: Database, request: Request) -> cot::Result<Json<Vec<WorldJson>>> {
    let count = clamp_queries(request.uri().query());
    let mut updates = Vec::with_capacity(count);
    for _ in 0..count {
        let id = rand::rng().random_range(1..=WORLD_COUNT);
        let mut world = World::get_by_primary_key(&db, id)
            .await?
            .expect("world row 1..=10000 exists");
        world.random_number = rand::rng().random_range(1..=WORLD_COUNT);
        updates.push(world);
    }

    // Update rows in deterministic primary-key order to prevent Postgres deadlocks.
    let mut order: Vec<usize> = (0..updates.len()).collect();
    order.sort_by_key(|&idx| updates[idx].id);

    let mut tx = db.begin().await?;
    for idx in order {
        updates[idx].update(&mut tx).await?;
    }
    tx.commit().await?;

    let payload = updates.iter().map(WorldJson::from).collect();
    Ok(Json(payload))
}

async fn fortunes_handler(db: Database) -> cot::Result<Response> {
    let mut fortunes = Query::<Fortune>::new().all(&db).await?;
    fortunes.push(Fortune {
        id: 0,
        message: EXTRA_FORTUNE.to_owned(),
    });
    fortunes.sort_by(|a, b| a.message.cmp(&b.message));
    render_html(
        StatusCode::OK,
        &FortunesTemplate {
            fortunes: &fortunes,
        },
    )
}

async fn get_world_handler(db: Database, Path(raw_id): Path<String>) -> cot::Result<Response> {
    let Ok(id) = raw_id.parse::<i32>() else {
        return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid id"));
    };
    if !(1..=WORLD_COUNT).contains(&id) {
        return Ok(plain_text(StatusCode::NOT_FOUND, "Not found"));
    }
    let Some(world) = World::get_by_primary_key(&db, id).await? else {
        return Ok(plain_text(StatusCode::NOT_FOUND, "Not found"));
    };
    Json(WorldJson::from(&world)).into_response()
}

async fn put_world_handler(
    db: Database,
    Path(raw_id): Path<String>,
    request: Request,
) -> cot::Result<Response> {
    let Ok(id) = raw_id.parse::<i32>() else {
        return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid id"));
    };
    let bytes = read_body_bytes(request).await?;
    let Ok(value) = serde_json::from_slice::<serde_json::Value>(&bytes) else {
        return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid JSON"));
    };
    let Some(obj) = value.as_object() else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Expected object"));
    };
    let Some(raw_num) = obj.get("randomNumber") else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Missing randomNumber"));
    };
    let Some(num_i64) = raw_num.as_i64() else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Invalid randomNumber"));
    };
    let Ok(new_number) = i32::try_from(num_i64) else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Out of range"));
    };
    if !(1..=WORLD_COUNT).contains(&new_number) {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Out of range"));
    }
    if !(1..=WORLD_COUNT).contains(&id) {
        return Ok(plain_text(StatusCode::NOT_FOUND, "Not found"));
    }
    let Some(mut world) = World::get_by_primary_key(&db, id).await? else {
        return Ok(plain_text(StatusCode::NOT_FOUND, "Not found"));
    };
    world.random_number = new_number;
    world.update(&db).await?;
    Json(WorldJson::from(&world)).into_response()
}

async fn worlds_handler(db: Database, request: Request) -> cot::Result<Response> {
    let mut min = 1_i32;
    let mut max = WORLD_COUNT;
    let mut limit = 20_i64;
    let mut page = 1_i64;

    for (k, v) in parse_query_map(request.uri().query()) {
        match k.as_str() {
            "min" => {
                let Ok(val) = v.parse::<i32>() else {
                    return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid min"));
                };
                min = val;
            }
            "max" => {
                let Ok(val) = v.parse::<i32>() else {
                    return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid max"));
                };
                max = val;
            }
            "limit" => {
                let Ok(val) = v.parse::<i64>() else {
                    return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid limit"));
                };
                limit = val;
            }
            "page" => {
                let Ok(val) = v.parse::<i64>() else {
                    return Ok(plain_text(StatusCode::BAD_REQUEST, "Invalid page"));
                };
                page = val;
            }
            _ => {}
        }
    }

    if !(1..=WORLD_COUNT).contains(&min)
        || !(1..=WORLD_COUNT).contains(&max)
        || min > max
        || !(1..=100).contains(&limit)
        || !(1..=1000).contains(&page)
    {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Invalid query range"));
    }

    let filter = Expr::and(
        <World as Model>::Fields::id.gte(min),
        <World as Model>::Fields::id.lte(max),
    );
    let offset = ((page - 1) * limit) as u64;
    let worlds = Query::<World>::new()
        .filter(filter)
        .order_by([<World as Model>::Fields::id.asc()])
        .limit(limit as u64)
        .offset(offset)
        .all(&db)
        .await?;
    let payload: Vec<WorldJson> = worlds.iter().map(WorldJson::from).collect();
    Json(payload).into_response()
}

async fn get_form_handler(session: Session) -> cot::Result<Response> {
    let csrf_token = get_or_create_csrf_token(&session).await?;
    render_html(
        StatusCode::OK,
        &FormTemplate {
            csrf_token: &csrf_token,
        },
    )
}

async fn post_form_handler(session: Session, request: Request) -> cot::Result<Response> {
    let body = read_body_bytes(request).await?;
    let fields = parse_form_fields(&body);
    if !verify_csrf_token(&session, fields.get("csrf_token").map(String::as_str)).await {
        return Ok(plain_text(StatusCode::FORBIDDEN, "Invalid CSRF token"));
    }
    let Some(name) = fields.get("name") else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Missing name"));
    };
    if name.trim().is_empty() || name.chars().count() > 64 {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Invalid name"));
    }
    let Some(raw_num) = fields.get("randomNumber") else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Missing randomNumber"));
    };
    let Ok(random_number) = raw_num.parse::<i32>() else {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Invalid randomNumber"));
    };
    if !(1..=WORLD_COUNT).contains(&random_number) {
        return Ok(plain_text(StatusCode::UNPROCESSABLE_ENTITY, "Out of range"));
    }
    render_html(
        StatusCode::OK,
        &FormResultTemplate {
            name,
            random_number,
        },
    )
}

async fn get_login_handler(session: Session) -> cot::Result<Response> {
    let csrf_token = get_or_create_csrf_token(&session).await?;
    render_html(
        StatusCode::OK,
        &LoginTemplate {
            csrf_token: &csrf_token,
        },
    )
}

async fn post_login_handler(
    session: Session,
    auth: Auth,
    request: Request,
) -> cot::Result<Response> {
    let body = read_body_bytes(request).await?;
    let fields = parse_form_fields(&body);
    if !verify_csrf_token(&session, fields.get("csrf_token").map(String::as_str)).await {
        return Ok(plain_text(StatusCode::FORBIDDEN, "Invalid CSRF token"));
    }
    let username = fields.get("username").map(String::as_str).unwrap_or("").trim();
    let password = fields.get("password").map(String::as_str).unwrap_or("");
    if username.is_empty() || password.is_empty() {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Invalid credentials"));
    }
    let creds = Credentials {
        username: username.to_owned(),
        password: password.to_owned(),
    };
    let Some(user) = auth.authenticate(&creds).await? else {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Invalid credentials"));
    };
    auth.login(user).await?;
    Ok(Response::builder()
        .status(StatusCode::SEE_OTHER)
        .header(cot::http::header::LOCATION, "/me")
        .body(Body::empty())
        .expect("valid redirect response"))
}

async fn me_handler(db: Database, auth: Auth) -> cot::Result<Response> {
    let user = auth.user();
    if !user.is_authenticated() {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Unauthorized"));
    }
    let Some(id) = user.id().and_then(|uid| uid.as_int()) else {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Unauthorized"));
    };
    let Ok(id_i32) = i32::try_from(id) else {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Unauthorized"));
    };
    let Some(record) = BenchUser::get_by_primary_key(&db, id_i32).await? else {
        return Ok(plain_text(StatusCode::UNAUTHORIZED, "Unauthorized"));
    };
    Json(MeJson {
        id: i64::from(record.id),
        username: record.username,
        display_name: record.display_name,
    })
    .into_response()
}

struct BenchApp;

impl App for BenchApp {
    fn name(&self) -> &'static str {
        "cot_bench"
    }

    fn router(&self) -> Router {
        Router::with_urls([
            Route::with_handler("/text", text_handler),
            Route::with_handler("/json", json_handler),
            Route::with_handler("/html", html_handler),
            Route::with_handler("/db-single", db_single_handler),
            Route::with_handler("/queries", queries_handler),
            Route::with_handler("/updates", updates_handler),
            Route::with_handler("/fortunes", fortunes_handler),
            Route::with_handler("/world/{id}", get(get_world_handler).put(put_world_handler)),
            Route::with_handler("/worlds", worlds_handler),
            Route::with_handler("/form", get(get_form_handler).post(post_form_handler)),
            Route::with_handler("/login", get(get_login_handler).post(post_login_handler)),
            Route::with_handler("/me", me_handler),
        ])
    }
}

struct CotProject;

impl Project for CotProject {
    fn register_apps(&self, apps: &mut AppBuilder, _context: &RegisterAppsContext) {
        apps.register_with_views(BenchApp, "");
    }

    fn auth_backend(&self, context: &AuthBackendContext) -> Arc<dyn AuthBackend> {
        Arc::new(BenchAuthBackend {
            db: context.database().clone(),
        })
    }

    fn middlewares(
        &self,
        handler: RootHandlerBuilder,
        context: &MiddlewareContext,
    ) -> RootHandler {
        handler
            .middleware(AuthMiddleware::new())
            .middleware(SessionMiddleware::from_context(context))
            .build()
    }
}

#[tokio::main]
async fn main() -> cot::Result<()> {
    let port = std::env::var("PORT").unwrap_or_else(|_| "8080".to_owned());
    let raw_db_url =
        std::env::var("DATABASE_URL").expect("DATABASE_URL environment variable must be set");
    let database_url = match raw_db_url.strip_prefix("postgres://") {
        Some(rest) => format!("postgresql://{rest}"),
        None => raw_db_url,
    };
    let secret_key = std::env::var("SECRET_KEY").unwrap_or_else(|_| DEFAULT_SECRET_KEY.to_owned());

    let mut config_builder = ProjectConfig::builder();
    config_builder
        .debug(false)
        .register_panic_hook(false)
        .secret_key(SecretKey::from(secret_key))
        .database(DatabaseConfig::builder().url(database_url).build())
        .middlewares(
            MiddlewareConfig::builder()
                .session(
                    SessionMiddlewareConfig::builder()
                        .secure(false)
                        .http_only(true)
                        .same_site(SameSite::Lax)
                        .store(
                            SessionStoreConfig::builder()
                                .store_type(SessionStoreTypeConfig::Database)
                                .build(),
                        )
                        .build(),
                )
                .build(),
        );

    let bootstrapper = Bootstrapper::new(CotProject)
        .with_config(config_builder.build())
        .boot()
        .await?;

    cot::project::run(bootstrapper, &format!("0.0.0.0:{port}")).await
}
