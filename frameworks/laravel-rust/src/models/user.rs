use laravel::auth::{Authenticatable, UserProvider};
use laravel::container::singleton;
use laravel::hash::PasswordHash;
use laravel::model::model;

#[model(table = "users")]
pub struct User {
    pub id: i32,
    pub username: String,
    pub display_name: String,
    #[serde(skip)]
    pub password_bcrypt: PasswordHash,
}

impl Authenticatable for User {
    type Id = i32;

    const LOGIN_FIELD: &'static str = "username";

    fn auth_id(&self) -> Self::Id {
        self.id
    }

    fn auth_password(&self) -> Option<&PasswordHash> {
        Some(&self.password_bcrypt)
    }

    fn remember_token(&self) -> Option<&str> {
        None
    }
}

#[singleton]
pub struct Users;

impl UserProvider for Users {
    type User = User;

    async fn find(&self, id: &i32) -> laravel::Result<Option<User>> {
        User::find(*id).await
    }

    async fn find_for_login(&self, login: &str) -> laravel::Result<Option<User>> {
        User::query().filter(User::username.eq(login)).first().await
    }

    async fn update_password(&self, _user: &User, _password: &PasswordHash) -> laravel::Result<()> {
        Ok(())
    }

    async fn update_remember_token(&self, _user: &User, _token: &str) -> laravel::Result<()> {
        Ok(())
    }
}
