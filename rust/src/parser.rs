use serde::Deserialize;
use serde_json::value::RawValue;

use crate::model::{CostKind, Currency, MAX_AMOUNT, MAX_BYTES, MAX_ROWS, Row};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawRow {
    currency: String,
    kind: String,
    minor: Box<RawValue>,
}

fn parse_minor(raw: &RawValue) -> Result<Option<u64>, String> {
    let token = raw.get();

    if token == "null" {
        return Ok(None);
    }

    let amount = token
        .parse::<i64>()
        .map_err(|_| "minor must be an integer or null".to_owned())?;

    let amount = u64::try_from(amount).map_err(|_| "minor cannot be negative".to_owned())?;

    if amount > MAX_AMOUNT {
        return Err("minor exceeds maximum amount".to_owned());
    }

    Ok(Some(amount))
}

pub fn parse_years(raw: &str) -> Result<u64, String> {
    match raw {
        "1" => Ok(1),
        "3" => Ok(3),
        _ => Err("years must be 1 or 3".to_owned()),
    }
}

pub fn parse_rows(raw: &[u8]) -> Result<Vec<Row>, String> {
    if raw.len() > MAX_BYTES {
        return Err("fixture too large".to_owned());
    }

    let input = std::str::from_utf8(raw).map_err(|_| "invalid UTF-8".to_owned())?;

    let raw_rows: Vec<Box<RawValue>> =
        serde_json::from_str(input).map_err(|error| error.to_string())?;

    if raw_rows.len() > MAX_ROWS {
        return Err("fixture exceeds row limit".to_owned());
    }

    raw_rows
        .iter()
        .map(|raw_row| {
            if !raw_row.get().starts_with('{') {
                return Err("row must be an object".to_owned());
            }

            let row: RawRow =
                serde_json::from_str(raw_row.get()).map_err(|error| error.to_string())?;

            let currency = match row.currency.as_str() {
                "EUR" => Currency::Eur,
                "CHF" => Currency::Chf,
                _ => return Err("unsupported currency".to_owned()),
            };

            let kind = match row.kind.as_str() {
                "one_time" => CostKind::OneTime,
                "monthly" => CostKind::Monthly,
                _ => return Err("unsupported cost kind".to_owned()),
            };

            Ok(Row {
                currency,
                kind,
                minor: parse_minor(&row.minor)?,
            })
        })
        .collect()
}
