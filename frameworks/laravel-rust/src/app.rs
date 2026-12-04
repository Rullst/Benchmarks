use laravel::Application;
use laravel::foundation::ApplicationBuilder;

use crate::models::Users;
use crate::routes;

pub fn configure() -> ApplicationBuilder {
    Application::configure()
        .with_auth(|auth, _| {
            auth.session::<Users>();
        })
        .with_routing(|routing, _| {
            routing
                .routes(routes::web::stateless_routes)
                .api(routes::api::routes)
                .api_prefix("")
                .web(routes::web::routes);
        })
}

pub fn create() -> Application {
    configure().create()
}
