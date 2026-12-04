use laravel::prelude::*;

use crate::http::handlers::{bench, phase2};

pub fn stateless_routes(route: &mut Router) {
    route.get("/html", bench::html);
    route.get("/fortunes", bench::fortunes);
}

pub fn routes(route: &mut Router) {
    route.get("/form", phase2::show_form);
    route.post("/form", phase2::submit_form);
    route.get("/login", phase2::show_login);
    route.post("/login", phase2::login);
    route.get("/me", phase2::me);
}
