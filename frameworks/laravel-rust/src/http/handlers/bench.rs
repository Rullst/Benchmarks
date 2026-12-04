use laravel::db;
use laravel::model::update;
use laravel::prelude::*;
use laravel::view::View;
use serde::Serialize;

use crate::models::{Fortune, World};

#[derive(Serialize)]
pub struct JsonMessage {
    message: &'static str,
}

#[derive(Serialize)]
struct FortuneRow {
    id: i32,
    message: String,
}

fn clamp_queries(request: &Request) -> usize {
    let raw = request
        .uri()
        .query()
        .and_then(|q| {
            q.split('&')
                .filter_map(|pair| pair.split_once('='))
                .rfind(|(key, _)| *key == "queries")
                .map(|(_, value)| value)
        })
        .and_then(|value| value.parse::<i32>().ok())
        .unwrap_or(1);

    usize::try_from(raw.clamp(1, 500)).unwrap_or(1)
}

pub async fn text() -> &'static str {
    "Hello World"
}

pub async fn json() -> Json<JsonMessage> {
    Json(JsonMessage {
        message: "Hello World",
    })
}

pub async fn html() -> View {
    view("hello", data! { name => "World" })
}

pub async fn db_single() -> laravel::Result<Json<World>> {
    let world = World::find_or_fail(1).await?;
    Ok(Json(world))
}

pub async fn queries(request: Request) -> laravel::Result<Json<Vec<World>>> {
    let count = clamp_queries(&request);
    let mut rows = Vec::with_capacity(count);
    for _ in 0..count {
        let id = rand::random_range(1..=10_000);
        rows.push(World::find_or_fail(id).await?);
    }
    Ok(Json(rows))
}

pub async fn updates(request: Request) -> laravel::Result<Json<Vec<World>>> {
    let count = clamp_queries(&request);
    let mut rows = Vec::with_capacity(count);
    let mut next_values = Vec::with_capacity(count);

    for _ in 0..count {
        let id = rand::random_range(1..=10_000);
        let world = World::find_or_fail(id).await?;
        let mut next = rand::random_range(1..=10_000);
        while next == world.random_number {
            next = rand::random_range(1..=10_000);
        }
        rows.push(world);
        next_values.push(next);
    }

    let mut order: Vec<usize> = (0..rows.len()).collect();
    order.sort_by_key(|&index| (rows[index].id, index));

    db::transaction(async |_| {
        for &index in &order {
            let next = next_values[index];
            let world = &mut rows[index];
            update!(world { random_number: next }).await?;
        }
        Ok(())
    })
    .await?;

    Ok(Json(rows))
}

pub async fn fortunes() -> laravel::Result<View> {
    let mut fortunes: Vec<FortuneRow> = Fortune::all()
        .await?
        .into_iter()
        .map(|row| FortuneRow {
            id: row.id,
            message: row.message,
        })
        .collect();
    fortunes.push(FortuneRow {
        id: 0,
        message: "Additional fortune added at request time.".to_owned(),
    });
    fortunes.sort_by(|a, b| a.message.cmp(&b.message));

    Ok(view("fortunes", data! { fortunes }))
}
