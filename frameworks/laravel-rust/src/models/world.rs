use laravel::model::model;

#[model(table = "world")]
pub struct World {
    pub id: i32,
    #[column("randomnumber")]
    #[serde(rename = "randomNumber")]
    pub random_number: i32,
}
