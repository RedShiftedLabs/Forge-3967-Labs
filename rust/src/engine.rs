use std::collections::BTreeMap;

use crate::model::{Bucket, BudgetResult, CostKind, Currency, MAX_AMOUNT, MAX_ROWS, Row};

fn checked_add(target: &mut u64, value: u64) -> Result<(), String> {
    *target = target
        .checked_add(value)
        .ok_or_else(|| "integer overflow".to_owned())?;

    Ok(())
}

pub fn estimate(rows: &[Row], years: u64) -> Result<BudgetResult, String> {
    if !matches!(years, 1 | 3) {
        return Err("years must be 1 or 3".to_owned());
    }

    if rows.len() > MAX_ROWS {
        return Err("fixture exceeds row limit".to_owned());
    }

    let mut currencies: BTreeMap<Currency, Bucket> = BTreeMap::new();

    for row in rows {
        if row.minor.is_some_and(|value| value > MAX_AMOUNT) {
            return Err("minor exceeds maximum amount".to_owned());
        }

        let bucket = currencies.entry(row.currency).or_default();

        match (row.kind, row.minor) {
            (CostKind::OneTime, Some(amount)) => {
                checked_add(&mut bucket.known_one_time_minor, amount)?;
            }

            (CostKind::Monthly, Some(amount)) => {
                checked_add(&mut bucket.known_monthly_minor, amount)?;
            }

            (CostKind::OneTime, None) => {
                checked_add(&mut bucket.unknown_one_time, 1)?;
            }

            (CostKind::Monthly, None) => {
                checked_add(&mut bucket.unknown_monthly, 1)?;
            }
        }
    }

    for bucket in currencies.values_mut() {
        let monthly_total = bucket
            .known_monthly_minor
            .checked_mul(12)
            .and_then(|value| value.checked_mul(years))
            .ok_or_else(|| "integer overflow".to_owned())?;

        bucket.known_total_minor = bucket
            .known_one_time_minor
            .checked_add(monthly_total)
            .ok_or_else(|| "integer overflow".to_owned())?;

        bucket.complete = bucket.unknown_one_time == 0 && bucket.unknown_monthly == 0;
    }

    Ok(BudgetResult { years, currencies })
}
