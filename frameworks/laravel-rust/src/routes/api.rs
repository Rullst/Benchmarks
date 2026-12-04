use laravel::prelude::*;

use crate::http::handlers::{bench, phase2};

pub fn routes(route: &mut Router) {
    route.get("/text", bench::text);
    route.get("/json", bench::json);
    route.get("/db-single", bench::db_single);
    route.get("/queries", bench::queries);
    route.get("/updates", bench::updates);

    route.get("/world/{id}", phase2::show_world);
    route.get("/worlds", phase2::list_worlds);
    route.put("/world/{id}", phase2::update_world);
}
