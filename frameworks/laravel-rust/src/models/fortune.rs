use laravel::model::model;

#[model(table = "fortune")]
pub struct Fortune {
    pub id: i32,
    pub message: String,
}
