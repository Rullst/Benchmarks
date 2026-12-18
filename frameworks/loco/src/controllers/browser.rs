//! Browser routes: `/form`, `/login` and `/me` (docs/v3-spec.md, sections 4-6).
//!
//! CSRF is Loco's own `forgery_protection` middleware, enabled in
//! `config/production.yaml` as `loco new` 1.4.0 generates it for a
//! server-rendered app (`enable: true`, the default `header` mode): it refuses
//! a cross-site `POST`/`PUT`/`PATCH`/`DELETE` by `Sec-Fetch-Site`, else
//! `Origin` against `Host`, with 403, before the handler runs. The forms carry
//! no token (README). The session is
//! Loco's `auth_session` feature with its default store, a signed cookie
//! (`auth.session` in `config/production.yaml`), and `CurrentUser` loads the
//! user's row on every request.

use loco_rs::{controller::extractor::validate::FormValidate, hash, prelude::*};
use serde::{Deserialize, Serialize};

use crate::models::_entities::users;

/// The posted form, validated by `FormValidate` (a non-integer
/// `randomNumber` is refused by the form parser, 422; a name outside 1..64
/// characters or a number outside 1..10000 by `validator`, 400).
#[derive(Deserialize, Validate)]
struct FormInput {
    #[validate(length(min = 1, max = 64))]
    name: String,
    #[serde(rename = "randomNumber")]
    #[validate(range(min = 1, max = 10_000))]
    random_number: i64,
}

#[derive(Deserialize)]
struct LoginInput {
    username: String,
    password: String,
}

#[derive(Serialize)]
struct Me {
    id: i32,
    username: String,
    #[serde(rename = "displayName")]
    display_name: String,
}

/// `GET /form`: the page (no CSRF field: the middleware checks headers).
#[debug_handler]
async fn show_form(ViewEngine(v): ViewEngine<TeraView>) -> Result<Response> {
    format::render().view(&v, "bench/form.html", data!({}))
}

/// `POST /form`: validation by `FormValidate`, then the page (Tera escapes
/// the name). `forgery_protection` has already refused a cross-site post.
#[debug_handler]
async fn submit_form(
    ViewEngine(v): ViewEngine<TeraView>,
    FormValidate(input): FormValidate<FormInput>,
) -> Result<Response> {
    format::render().view(
        &v,
        "bench/form_result.html",
        data!({ "name": input.name, "random_number": input.random_number }),
    )
}

#[debug_handler]
async fn show_login(ViewEngine(v): ViewEngine<TeraView>) -> Result<Response> {
    format::render().view(&v, "bench/login.html", data!({}))
}

/// `POST /login` (`forgery_protection` has refused a cross-site post):
/// `loco_rs::hash::verify_password` (Argon2id)
/// against `users.password_argon2id`; on success the session is renewed and
/// holds the user id (a signed cookie), then a redirect to `/me`.
#[debug_handler]
async fn login(
    State(ctx): State<AppContext>,
    session: Session,
    Form(input): Form<LoginInput>,
) -> Result<Response> {
    let Some(user) = users::Model::find_by_username(&ctx, &input.username).await? else {
        return unauthorized("invalid credentials");
    };
    let hash = user.password_argon2id.clone();
    let valid = tokio::task::spawn_blocking(move || hash::verify_password(&input.password, &hash))
        .await
        .map_err(|_| Error::InternalServerError)?;
    if !valid {
        return unauthorized("invalid credentials");
    }
    let session = session.renew().set_user_id(user.id.to_string());
    Ok((session, format::redirect("/me")?).into_response())
}

/// `GET /me`: `CurrentUser` verifies the signed cookie and loads the user's
/// row (401 without a session).
#[debug_handler(state = AppContext)]
async fn me(CurrentUser(user): CurrentUser<users::Model>) -> Result<Response> {
    format::json(Me {
        id: user.id,
        username: user.username,
        display_name: user.display_name,
    })
}

/// `/form`, `/login` and `/me`.
pub fn routes() -> Routes {
    Routes::new()
        .add("/form", get(show_form).post(submit_form))
        .add("/login", get(show_login).post(login))
        .add("/me", get(me))
}
