#![forbid(unsafe_code)]

pub mod engine;
pub mod model;
pub mod parser;

pub use engine::estimate;
pub use model::{BudgetResult, Row};
pub use parser::{parse_rows, parse_years};

pub fn estimate_json(raw: &[u8], years: u64) -> Result<BudgetResult, String> {
    let rows = parse_rows(raw)?;
    estimate(&rows, years)
}
