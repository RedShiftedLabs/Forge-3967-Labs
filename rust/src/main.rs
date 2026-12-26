#![forbid(unsafe_code)]

use std::env;
use std::fs::File;
use std::io::Read;
use std::path::PathBuf;
use std::process::ExitCode;

use budget_lab::model::MAX_BYTES;
use budget_lab::{estimate_json, parse_years};

fn run() -> Result<(), String> {
    let mut args = env::args_os().skip(1);
    let mut fixture = None;
    let mut years = 1;

    while let Some(arg) = args.next() {
        match arg.to_str() {
            Some("-h" | "--help") => {
                println!("Usage: budget-lab <fixture> [--years 1|3]");
                return Ok(());
            }

            Some("--years") => {
                let value = args.next().ok_or("--years requires a value")?;

                years = parse_years(value.to_str().ok_or("invalid years")?)?;
            }

            Some(value) if value.starts_with("--years=") => {
                years = parse_years(
                    value
                        .strip_prefix("--years=")
                        .ok_or("invalid years option")?,
                )?;
            }

            Some(value) if value.starts_with('-') => {
                return Err(format!("unknown option: {value}"));
            }

            _ => {
                if fixture.is_some() {
                    return Err("only one fixture is allowed".to_owned());
                }

                fixture = Some(PathBuf::from(arg));
            }
        }
    }

    let path = fixture.ok_or("missing fixture path")?;

    let file = File::open(path).map_err(|error| error.to_string())?;

    let mut raw = Vec::new();

    file.take((MAX_BYTES + 1) as u64)
        .read_to_end(&mut raw)
        .map_err(|error| error.to_string())?;

    let result = estimate_json(&raw, years)?;

    let output = serde_json::to_string_pretty(&result).map_err(|error| error.to_string())?;

    println!("{output}");

    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,

        Err(error) => {
            eprintln!("Invalid fixture: {error}");
            ExitCode::from(2)
        }
    }
}
