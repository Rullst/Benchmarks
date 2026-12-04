use laravel::config::server::Server;
use laravel::config::{self, Env};

#[config::section]
fn server(env: &Env) -> Server {
    let mut server = Server::from_env(env);
    if env.get::<u16>("SERVER_PORT").is_none()
        && let Some(port) = env.get::<u16>("PORT")
    {
        server.port = port;
    }

    server
}
