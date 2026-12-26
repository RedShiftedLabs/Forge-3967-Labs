use std::path::Path;
use std::process::{Command, Output};

fn run(args: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_budget-lab"))
        .args(args)
        .output()
        .expect("failed to execute budget-lab")
}

fn fixture() -> &'static str {
    concat!(env!("CARGO_MANIFEST_DIR"), "/../examples/synthetic.json")
}

fn assert_rejected(output: Output) {
    assert_eq!(output.status.code(), Some(2));
    assert!(output.stdout.is_empty());
    assert!(!output.stderr.is_empty());
}

#[test]
fn default_year_is_one() {
    let output = run(&[fixture()]);

    assert!(output.status.success());
    assert!(output.stderr.is_empty());

    let result: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();

    assert_eq!(result["years"], 1);

    assert_eq!(result["currencies"]["EUR"]["known_total_minor"], 18_000);
}

#[test]
fn explicit_three_years() {
    let output = run(&[fixture(), "--years", "3"]);

    assert!(output.status.success());

    let result: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();

    assert_eq!(result["years"], 3);

    assert_eq!(result["currencies"]["EUR"]["known_total_minor"], 30_000);
}

#[test]
fn rejects_invalid_years() {
    for years in ["0", "2", "4", "true", "1.0"] {
        assert_rejected(run(&[fixture(), "--years", years]));
    }
}

#[test]
fn rejects_missing_fixture_argument() {
    assert_rejected(run(&[]));
}

#[test]
fn rejects_missing_year_value() {
    assert_rejected(run(&[fixture(), "--years"]));
}

#[test]
fn rejects_nonexistent_file() {
    let missing = Path::new(env!("CARGO_MANIFEST_DIR")).join("nonexistent-fixture.json");

    assert!(!missing.exists());

    assert_rejected(run(&[missing.to_str().unwrap()]));
}

#[test]
fn rejects_unknown_option() {
    assert_rejected(run(&[fixture(), "--unknown"]));
}

#[test]
fn help_succeeds() {
    let output = run(&["--help"]);

    assert!(output.status.success());
    assert!(!output.stdout.is_empty());
}

#[test]
fn rejects_repeated_years_prefix() {
    assert_rejected(run(&[fixture(), "--years=--years=3"]));
}

#[test]
fn accepts_years_equals_syntax() {
    let output = run(&[fixture(), "--years=3"]);

    assert!(output.status.success());

    let result: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();

    assert_eq!(result["years"], 3);
}
