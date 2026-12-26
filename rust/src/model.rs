use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const MAX_AMOUNT: u64 = 1_000_000_000;
pub const MAX_ROWS: usize = 1_000;
pub const MAX_BYTES: usize = 256 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Deserialize, Serialize)]
pub enum Currency {
    #[serde(rename = "CHF")]
    Chf,

    #[serde(rename = "EUR")]
    Eur,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CostKind {
    OneTime,
    Monthly,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Row {
    pub currency: Currency,
    pub kind: CostKind,
    pub minor: Option<u64>,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
pub struct Bucket {
    pub known_one_time_minor: u64,
    pub known_monthly_minor: u64,
    pub unknown_one_time: u64,
    pub unknown_monthly: u64,
    pub known_total_minor: u64,
    pub complete: bool,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct BudgetResult {
    pub years: u64,
    pub currencies: BTreeMap<Currency, Bucket>,
}
