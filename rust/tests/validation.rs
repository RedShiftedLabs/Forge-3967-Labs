use budget_lab::model::{Currency, MAX_BYTES, MAX_ROWS};
use budget_lab::{estimate_json, parse_rows};

#[test]
fn rejects_duplicate_keys() {
    let input = br#"[
        {
            "currency": "EUR",
            "kind": "monthly",
            "minor": 100,
            "minor": 200
        }
    ]"#;

    assert!(parse_rows(input).is_err());
}

#[test]
fn rejects_duplicate_escaped_keys() {
    let input = br#"[
        {
            "currency": "EUR",
            "kind": "monthly",
            "minor": 100,
            "\u006dinor": 200
        }
    ]"#;

    assert!(parse_rows(input).is_err());
}

#[test]
fn rejects_non_integer_tokens() {
    for token in [
        "1.0",
        "1e0",
        "1E0",
        "0.0",
        "true",
        "false",
        "-1",
        "1000000001",
        "\"100\"",
        "1e100",
        "NaN",
        "Infinity",
        "01",
    ] {
        let input = format!(r#"[{{"currency":"EUR","kind":"monthly","minor":{token}}}]"#);

        assert!(
            parse_rows(input.as_bytes()).is_err(),
            "unexpected acceptance: {token}"
        );
    }
}

#[test]
fn accepts_negative_zero_integer() {
    let input = br#"[{"currency":"EUR","kind":"monthly","minor":-0}]"#;

    let rows = parse_rows(input).unwrap();

    assert_eq!(rows[0].minor, Some(0));
}

#[test]
fn rejects_invalid_utf8() {
    assert!(parse_rows(&[0xff, 0xfe]).is_err());
}

#[test]
fn rejects_trailing_json() {
    assert!(parse_rows(b"[] []").is_err());
}

#[test]
fn rejects_array_shaped_rows() {
    let input = br#"[["EUR", "monthly", 100]]"#;

    assert!(parse_rows(input).is_err());
}

#[test]
fn exact_byte_limit() {
    let mut input = b"[]".to_vec();

    input.resize(MAX_BYTES, b' ');

    assert!(parse_rows(&input).is_ok());

    input.push(b' ');

    assert!(parse_rows(&input).is_err());
}

#[test]
fn exact_row_limit() {
    let row = r#"{"currency":"EUR","kind":"monthly","minor":1}"#;

    let valid = format!("[{}]", vec![row; MAX_ROWS].join(","));

    let invalid = format!("[{}]", vec![row; MAX_ROWS + 1].join(","));

    assert!(parse_rows(valid.as_bytes()).is_ok());
    assert!(parse_rows(invalid.as_bytes()).is_err());
}

#[test]
fn maximum_known_totals() {
    for (currency, label) in [(Currency::Chf, "CHF"), (Currency::Eur, "EUR")] {
        let row = format!(r#"{{"currency":"{label}","kind":"monthly","minor":1000000000}}"#);

        let input = format!("[{}]", vec![row; MAX_ROWS].join(","));

        for years in [1, 3] {
            let result = estimate_json(input.as_bytes(), years).unwrap();

            let bucket = &result.currencies[&currency];

            assert_eq!(bucket.known_monthly_minor, 1_000_000_000_000);

            assert_eq!(bucket.known_total_minor, years * 12_000_000_000_000);

            assert!(bucket.complete);
        }
    }
}

#[test]
fn deterministic_currency_order() {
    let input = br#"[
        {"currency":"EUR","kind":"monthly","minor":100},
        {"currency":"CHF","kind":"monthly","minor":200}
    ]"#;

    let result = estimate_json(input, 1).unwrap();
    let output = serde_json::to_string(&result).unwrap();

    assert!(output.find("\"CHF\"").unwrap() < output.find("\"EUR\"").unwrap());
}

#[test]
fn rejects_non_string_currency_and_kind() {
    for input in [
        r#"[{"currency":{"EUR":null},"kind":"monthly","minor":1}]"#,
        r#"[{"currency":"EUR","kind":{"monthly":null},"minor":1}]"#,
        r#"[{"currency":true,"kind":"monthly","minor":1}]"#,
        r#"[{"currency":"EUR","kind":null,"minor":1}]"#,
        r#"[{"currency":["EUR"],"kind":"monthly","minor":1}]"#,
    ] {
        assert!(
            parse_rows(input.as_bytes()).is_err(),
            "unexpected acceptance: {input}"
        );
    }
}
