use budget_lab::{estimate_json, parse_years};
use serde::Deserialize;
use serde_json::{Value, value::RawValue};
use std::collections::HashSet;

#[derive(Deserialize)]
struct VectorInput {
    rows: Box<RawValue>,
    years: Box<RawValue>,
}

#[derive(Deserialize)]
struct TestVector {
    id: String,
    input: VectorInput,
    outcome: String,
    expected: Value,
}

#[test]
fn shared_budget_vectors() {
    let source = include_str!("../../tests/fixtures/budget_vectors.json");

    let cases: Vec<TestVector> = serde_json::from_str(source).expect("invalid shared test vectors");

    assert_eq!(cases.len(), 24);

    let mut seen = HashSet::new();

    for case in cases {
        assert!(!case.id.is_empty());
        assert!(seen.insert(case.id.clone()));

        let result = parse_years(case.input.years.get())
            .and_then(|years| estimate_json(case.input.rows.get().as_bytes(), years));

        match case.outcome.as_str() {
            "pass" => {
                let output = result.unwrap_or_else(|error| panic!("{}: {}", case.id, error));

                let actual = serde_json::to_value(output).unwrap();

                assert_eq!(actual, case.expected, "vector: {}", case.id);
            }

            "reject" => {
                assert!(case.expected.is_null());

                assert!(result.is_err(), "unexpected acceptance: {}", case.id);
            }

            other => {
                panic!("unknown outcome: {other}");
            }
        }

        println!("PASS: {}", case.id);
    }
}
