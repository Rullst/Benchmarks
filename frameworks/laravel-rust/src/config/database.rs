use laravel::config::database::Database;
use laravel::config::{self, Env};

#[config::section]
fn database(env: &Env) -> Database {
    let mut database = Database::from_env(env);
    if env.get::<u32>("DB_MAX_CONNECTIONS").is_none()
        && let Some(pool_size) = env.get::<u32>("DB_POOL_SIZE")
        && let Some(connection) = database.connections.get_mut(&database.default)
    {
        connection.max_connections = pool_size;
    }

    database
}
