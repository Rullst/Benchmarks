use laravel::auth::{self, Auth};
use laravel::hash::Password;
use laravel::model::update;
use laravel::prelude::*;
use laravel::view::View;
use serde::{Deserialize, Serialize};

use crate::models::{User, World};

#[derive(Deserialize)]
struct WorldUpdate {
    #[serde(rename = "randomNumber")]
    random_number: i32,
}

#[laravel::input]
#[validate(anyone)]
pub struct FormInput {
    #[validate(required, min_length(1), max_length(64))]
    name: String,
    #[serde(rename = "randomNumber")]
    #[validate(required, min_value(1), max_value(10_000))]
    random_number: i32,
}

#[laravel::input]
#[validate(anyone)]
pub struct LoginInput {
    #[validate(required)]
    username: String,
    #[validate(required)]
    password: Password,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MeResponse {
    id: i32,
    username: String,
    display_name: String,
}

pub async fn show_world(Params(id): Params<i32>) -> laravel::Result<Json<World>> {
    let world = World::find_or_fail(id).await?;
    Ok(Json(world))
}

pub async fn list_worlds(request: Request) -> laravel::Result<Json<Vec<World>>> {
    let mut min = 1_i32;
    let mut max = 10_000_i32;
    let mut limit = 20_i32;
    let mut page = 1_i32;

    if let Some(query) = request.uri().query() {
        for pair in query.split('&').filter(|s| !s.is_empty()) {
            let (key, value) = pair.split_once('=').unwrap_or((pair, ""));
            if value.is_empty() {
                continue;
            }
            match key {
                "min" => min = value.parse::<i32>().map_err(|_| laravel::abort_with(400, "Invalid min."))?,
                "max" => max = value.parse::<i32>().map_err(|_| laravel::abort_with(400, "Invalid max."))?,
                "limit" => limit = value.parse::<i32>().map_err(|_| laravel::abort_with(400, "Invalid limit."))?,
                "page" => page = value.parse::<i32>().map_err(|_| laravel::abort_with(400, "Invalid page."))?,
                _ => {}
            }
        }
    }

    if !(1..=10_000).contains(&min)
        || !(1..=10_000).contains(&max)
        || min > max
        || !(1..=100).contains(&limit)
        || !(1..=1000).contains(&page)
    {
        return Err(laravel::abort_with(422, "Query parameter out of range."));
    }

    let offset = u64::try_from(i64::from(page - 1) * i64::from(limit)).unwrap_or(0);
    let rows = World::query()
        .filter(World::id.ge(min) & World::id.le(max))
        .order_by(World::id)
        .limit(u64::try_from(limit).unwrap_or(20))
        .offset(offset)
        .get()
        .await?;

    Ok(Json(rows))
}

pub async fn update_world(Params(id): Params<i32>, request: Request) -> laravel::Result<Json<World>> {
    let bytes = request
        .content()
        .ok_or_else(|| laravel::abort_with(400, "Missing request body."))?;
    let payload: WorldUpdate =
        serde_json::from_slice(bytes).map_err(|_| laravel::abort_with(422, "Invalid JSON payload."))?;
    if !(1..=10_000).contains(&payload.random_number) {
        return Err(laravel::abort_with(422, "randomNumber out of range."));
    }

    let mut world = World::find_or_fail(id).await?;
    update!(world {
        random_number: payload.random_number,
    })
    .await?;

    Ok(Json(world))
}

pub async fn show_form() -> View {
    view("form", ())
}

pub async fn submit_form(Valid(form): Valid<FormInput>) -> View {
    view(
        "form_result",
        data! {
            name => form.name,
            randomNumber => form.random_number,
        },
    )
}

#[auth::page(login)]
pub async fn show_login() -> View {
    view("login", ())
}

pub async fn login(auth: Auth<User>, Valid(form): Valid<LoginInput>) -> laravel::Result<Redirect> {
    auth.attempt(&form.username, &form.password).await?;
    Ok(Redirect::to("/me"))
}

pub async fn me(user: Authenticated<User>) -> Json<MeResponse> {
    Json(MeResponse {
        id: user.id,
        username: user.username.clone(),
        display_name: user.display_name.clone(),
    })
}
