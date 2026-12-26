use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

use budget_lab::model::MAX_BYTES;

fn write_temp_fixture(name: &str, bytes: &[u8]) -> PathBuf {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock before epoch")
        .as_nanos();
    let path = std::env::temp_dir().join(format!(
        "forge-budget-lab-{name}-{}-{nanos}.json",
        std::process::id()
    ));
    fs::write(&path, bytes).expect("failed to write temp fixture");
    path
}

fn with_temp_fixture<F: FnOnce(&Path)>(name: &str, bytes: &[u8], f: F) {
    let path = write_temp_fixture(name, bytes);
    f(&path);
    let _ = fs::remove_file(&path);
}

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

#[test]
fn cli_exact_byte_limit() {
    let mut bytes = b"[]".to_vec();
    bytes.resize(MAX_BYTES, b' ');
    with_temp_fixture("max-bytes", &bytes, |path| {
        let output = run(&[path.to_str().unwrap()]);
        assert!(output.status.success());
        assert!(output.stderr.is_empty());
    });

    bytes.push(b' ');
    with_temp_fixture("over-max-bytes", &bytes, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });
}

#[test]
fn cli_rejects_duplicate_and_escaped_keys() {
    let dup = br#"[{"currency":"EUR","kind":"monthly","minor":100,"minor":200}]"#;
    with_temp_fixture("dup-key", dup, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });

    let escaped = br#"[{"currency":"EUR","kind":"monthly","minor":100,"\u006dinor":200}]"#;
    with_temp_fixture("escaped-dup-key", escaped, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });
}

#[test]
fn cli_rejects_float_and_exponent_tokens() {
    let float_tok = br#"[{"currency":"EUR","kind":"monthly","minor":1.0}]"#;
    with_temp_fixture("float-tok", float_tok, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });

    let exp_tok = br#"[{"currency":"EUR","kind":"monthly","minor":1e0}]"#;
    with_temp_fixture("exp-tok", exp_tok, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });
}

#[test]
fn cli_rejects_invalid_utf8_and_bom() {
    with_temp_fixture("invalid-utf8", &[0xff, 0xfe], |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });

    let mut bom = vec![0xef, 0xbb, 0xbf];
    bom.extend_from_slice(b"[]");
    with_temp_fixture("utf8-bom", &bom, |path| {
        assert_rejected(run(&[path.to_str().unwrap()]));
    });
}

#[test]
fn cli_mixed_currency_output() {
    let input = br#"[
        {"currency":"EUR","kind":"one_time","minor":8500},
        {"currency":"CHF","kind":"monthly","minor":null},
        {"currency":"EUR","kind":"monthly","minor":450},
        {"currency":"CHF","kind":"one_time","minor":21000},
        {"currency":"CHF","kind":"monthly","minor":350}
    ]"#;
    with_temp_fixture("mixed-currencies", input, |path| {
        let output = run(&[path.to_str().unwrap(), "--years", "3"]);
        assert!(output.status.success());
        assert!(output.stderr.is_empty());

        let text = String::from_utf8(output.stdout).expect("stdout must be UTF-8");
        assert!(text.find("\"CHF\"").unwrap() < text.find("\"EUR\"").unwrap());

        let result: serde_json::Value = serde_json::from_str(&text).unwrap();
        assert_eq!(result["years"], 3);
        assert_eq!(result["currencies"]["CHF"]["known_total_minor"], 33_600);
        assert_eq!(result["currencies"]["CHF"]["complete"], false);
        assert_eq!(result["currencies"]["EUR"]["known_total_minor"], 24_700);
        assert_eq!(result["currencies"]["EUR"]["complete"], true);
    });
}
