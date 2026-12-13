//! `zamex-gcs`: fly zamex survey plans with ArduPilot multirotors.

use std::io::{self, BufRead, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use clap::{Args, Parser, Subcommand};

use zamex_gcs::flight::{self, OperatorCommand, SafetyConfig};
use zamex_gcs::link::Link;
use zamex_gcs::plan::{check_plan, parse_fence_csv, parse_wpl, Fence, Limits, Plan, PlanReport, CMD_WAYPOINT};
use zamex_gcs::preflight::{all_passed, run_preflight, wait_booted, wait_ready, PreflightConfig};
use zamex_gcs::telemetry::copter;
use zamex_gcs::{sim, vehicle};

#[derive(Parser)]
#[command(name = "zamex-gcs", version, about = "Ground control for zamex drone surveys (ArduPilot, MAVLink)")]
struct Cli {
    #[command(subcommand)]
    cmd: Cmd,
}

#[derive(Subcommand)]
enum Cmd {
    /// Check a plan offline; no aircraft needed
    Check(CheckArgs),
    /// Upload a plan and read it back to verify it; does not arm
    Upload {
        /// MAVLink address, e.g. udpin:0.0.0.0:14550, tcpout:127.0.0.1:5760, serial:/dev/ttyUSB0:57600
        #[arg(long)]
        connect: String,
        #[command(flatten)]
        plan: PlanArgs,
    },
    /// Preflight, confirm, fly and monitor a plan
    Fly(FlyArgs),
    /// Order return-to-launch now
    Rtl {
        #[arg(long)]
        connect: String,
    },
    /// Show live telemetry (and optionally log it) without commanding anything
    Watch {
        #[arg(long)]
        connect: String,
        #[arg(long)]
        log: Option<PathBuf>,
    },
    /// Run the built-in simulated aircraft (kinematic only, for dry runs)
    Simulate(SimArgs),
}

#[derive(Args)]
struct PlanArgs {
    /// QGC WPL 110 mission file (from `zamex plan-missions`)
    #[arg(long)]
    plan: PathBuf,
    /// Geofence CSV with lon,lat columns
    #[arg(long)]
    fence: Option<PathBuf>,
    /// Altitude ceiling above launch, m
    #[arg(long, default_value_t = 120.0)]
    max_alt: f64,
    /// Furthest waypoint from launch, m (visual line of sight)
    #[arg(long, default_value_t = 1000.0)]
    max_range: f64,
    /// Longest flight per battery, m
    #[arg(long, default_value_t = 10_000.0)]
    max_flight: f64,
    /// Cruise speed for time estimates, m/s
    #[arg(long, default_value_t = 8.0)]
    speed: f64,
}

#[derive(Args)]
struct CheckArgs {
    #[command(flatten)]
    plan: PlanArgs,
    /// Print the result as one JSON object (what zamex Desktop reads) instead of the report
    #[arg(long)]
    json: bool,
}

#[derive(Args)]
struct FlyArgs {
    #[arg(long)]
    connect: String,
    #[command(flatten)]
    plan: PlanArgs,
    /// Flight log CSV (default: next to the plan, time-stamped)
    #[arg(long)]
    log: Option<PathBuf>,
    /// Order RTL below this battery %
    #[arg(long, default_value_t = 25)]
    battery_rtl: i8,
    /// Minimum battery % to take off
    #[arg(long, default_value_t = 80)]
    min_battery: i8,
    #[arg(long, default_value_t = 8)]
    min_sats: u8,
    /// Aircraft must be this close to the planned launch point, m
    #[arg(long, default_value_t = 30.0)]
    launch_tolerance: f64,
    /// Seconds to wait for GPS lock and the autopilot's own pre-arm checks
    #[arg(long, default_value_t = 120)]
    wait_ready: u64,
}

#[derive(Args)]
struct SimArgs {
    #[arg(long, default_value = "udpin:127.0.0.1:14560")]
    listen: String,
    /// Launch point as LON,LAT (or use --plan to take it from a plan)
    #[arg(long)]
    home: Option<String>,
    #[arg(long)]
    plan: Option<PathBuf>,
    /// 1 = real time
    #[arg(long, default_value_t = 1.0)]
    time_scale: f64,
    #[arg(long, default_value_t = 100.0)]
    battery: f64,
    #[arg(long, default_value_t = 8.0)]
    speed: f64,
}

type AnyResult<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn read(path: &Path) -> AnyResult<String> {
    std::fs::read_to_string(path).map_err(|e| format!("cannot read {}: {e}", path.display()).into())
}

fn load(args: &PlanArgs) -> AnyResult<(Plan, Option<Fence>, PlanReport)> {
    let plan = parse_wpl(&read(&args.plan)?)?;
    let fence = match &args.fence {
        Some(p) => Some(parse_fence_csv(&read(p)?)?),
        None => None,
    };
    let limits = Limits {
        max_alt_m: args.max_alt,
        max_range_m: args.max_range,
        max_flight_m: args.max_flight,
        speed_mps: args.speed,
        ..Limits::default()
    };
    let report = check_plan(&plan, fence.as_ref(), &limits);
    Ok((plan, fence, report))
}

/// A JSON string literal (the crate has no JSON library; plan paths and problem texts are the only strings).
fn json_str(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn json_num(x: f64) -> String {
    if x.is_finite() { format!("{x:.2}") } else { "null".into() }
}

/// The check result as one JSON object: the same facts and problems as `print_report`.
fn report_json(path: &Path, r: &PlanReport, fenced: bool) -> String {
    let problems: Vec<String> = r.problems.iter().map(|p| json_str(p)).collect();
    format!(
        "{{\"plan\":{},\"ok\":{},\"problems\":[{}],\"items\":{},\"positional\":{},\"max_alt_m\":{},\
         \"max_range_m\":{},\"flight_m\":{},\"est_minutes\":{},\"fenced\":{}}}",
        json_str(&path.display().to_string()), r.ok(), problems.join(","), r.n_items, r.n_nav,
        json_num(r.max_alt_m), json_num(r.max_range_m), json_num(r.flight_m), json_num(r.est_minutes), fenced
    )
}

fn print_report(path: &Path, r: &PlanReport, fenced: bool) {
    println!("Plan {}", path.display());
    println!(
        "  {} items, {} positional | max altitude {:.0} m | furthest {:.0} m from launch | {:.2} km ≈ {:.1} min",
        r.n_items, r.n_nav, r.max_alt_m, r.max_range_m, r.flight_m / 1000.0, r.est_minutes
    );
    if !fenced {
        println!("  note: no --fence given; the polygon geofence check was skipped");
    }
    if r.ok() {
        println!("  PLAN OK");
    } else {
        for p in &r.problems {
            println!("  PROBLEM: {p}");
        }
    }
}

fn connect(address: &str) -> AnyResult<Link> {
    println!("Connecting to {address} ...");
    // Retry for a while: a TCP bridge or a just-started SITL may not be listening yet.
    let start = Instant::now();
    let link = loop {
        match Link::connect(address) {
            Ok(l) => break l,
            Err(_) if start.elapsed() < Duration::from_secs(15) => thread::sleep(Duration::from_millis(250)),
            Err(e) => return Err(e.into()),
        }
    };
    let (sys, comp) = link.wait_heartbeat(Duration::from_secs(15))?;
    vehicle::request_streams(&link)?;
    if !wait_booted(&link, Duration::from_secs(60)) {
        return Err("autopilot did not finish booting within 60 s".into());
    }
    // Give position, battery and GPS reports a moment to arrive.
    let start = Instant::now();
    while start.elapsed() < Duration::from_secs(5) {
        let t = link.snapshot();
        if t.lat.is_some() && t.battery_pct.is_some() && t.satellites > 0 {
            break;
        }
        thread::sleep(Duration::from_millis(100));
    }
    let t = link.snapshot();
    println!("  aircraft {sys}/{comp}: mode {}, {}", t.mode_name(), if t.armed { "ARMED" } else { "disarmed" });
    Ok(link)
}

fn upload_and_verify(link: &Link, plan: &Plan) -> AnyResult<()> {
    let items = vehicle::mission_items(plan, link.target()?)?;
    println!("Uploading {} mission items ...", items.len());
    vehicle::upload_mission(link, &items)?;
    let onboard = vehicle::download_mission(link)?;
    vehicle::verify_mission(&items, &onboard)?;
    println!("  uploaded and verified by read-back");
    Ok(())
}

fn default_log(plan: &Path) -> PathBuf {
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    let stem = plan.file_stem().and_then(|s| s.to_str()).unwrap_or("flight");
    plan.with_file_name(format!("{stem}.flight-{stamp}.csv"))
}

fn operator_input() -> mpsc::Receiver<OperatorCommand> {
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        for line in io::stdin().lock().lines().map_while(Result::ok) {
            match OperatorCommand::parse(&line) {
                Some(cmd) => {
                    if tx.send(cmd).is_err() {
                        break;
                    }
                }
                None => println!("  commands: rtl | land | loiter | status | quit"),
            }
        }
    });
    rx
}

fn fly(a: FlyArgs) -> AnyResult<ExitCode> {
    let (plan, fence, report) = load(&a.plan)?;
    print_report(&a.plan.plan, &report, fence.is_some());
    if !report.ok() {
        return Ok(ExitCode::from(2));
    }
    let link = connect(&a.connect)?;
    upload_and_verify(&link, &plan)?;

    let pre = PreflightConfig {
        min_battery_pct: a.min_battery,
        min_satellites: a.min_sats,
        launch_tolerance_m: a.launch_tolerance,
        max_fence_alt_m: a.plan.max_alt,
    };
    println!("Waiting for GPS lock and autopilot pre-arm checks (up to {} s) ...", a.wait_ready);
    if wait_ready(&link, a.min_sats, Duration::from_secs(a.wait_ready)) {
        println!("  aircraft ready");
    } else {
        println!("  not ready yet; the checks below show why");
    }
    println!("Preflight checks:");
    let checks = run_preflight(&link, &plan, &report, &pre);
    for c in &checks {
        println!("  [{}] {:<16} {}", if c.ok { " OK " } else { "FAIL" }, c.name, c.detail);
    }
    if !all_passed(&checks) {
        let prearm: Vec<String> = link.snapshot().messages.iter().map(|(_, m)| m.clone()).filter(|m| m.contains("PreArm")).collect();
        for m in prearm.iter().rev().take(5) {
            println!("  [aircraft] {m}");
        }
        println!("Preflight FAILED. Nothing was armed. Fix the items above and try again.");
        return Ok(ExitCode::from(3));
    }

    println!();
    println!("Ready: {:.2} km, about {:.1} min, max {:.0} m above launch.", report.flight_m / 1000.0, report.est_minutes, report.max_alt_m);
    println!("Pilot: RC transmitter on, in hand, and in LOITER-ready position. Area clear of people.");
    print!("Type FLY and press Enter to arm and start (anything else cancels): ");
    io::stdout().flush()?;
    let mut answer = String::new();
    io::stdin().read_line(&mut answer)?;
    if answer.trim() != "FLY" {
        println!("Cancelled. The mission stays uploaded; nothing was armed.");
        return Ok(ExitCode::SUCCESS);
    }

    let log_path = a.log.clone().unwrap_or_else(|| default_log(&a.plan.plan));
    link.start_log(&log_path)?;
    let commands = operator_input();
    println!("Flying. Type rtl, land, loiter, status or quit (+ Enter). The RC transmitter always overrides.");
    if let Err(e) = flight::start(&link) {
        if !link.snapshot().armed {
            println!("Start FAILED: {e}. The aircraft is disarmed.");
            return Ok(ExitCode::from(4));
        }
        // Armed despite the error (e.g. lost acknowledgements): it may be flying, so keep watching.
        println!("Start reported an error ({e}) but the aircraft is ARMED. Monitoring continues; be ready on the RC transmitter.");
    }
    let safety = SafetyConfig { battery_rtl_pct: a.battery_rtl, fence, ..SafetyConfig::default() };
    let outcome = flight::monitor(&link, plan.home(), plan.items.len(), &safety, Some(&commands), &mut io::stdout())?;
    let rows = link.stop_log();

    println!();
    println!("Flight summary");
    println!("  landed: {} | {:.0} s | max altitude {:.0} m | max range {:.0} m", outcome.landed, outcome.duration_s, outcome.max_alt_m, outcome.max_range_m);
    // Item 0 is the home row (also a WAYPOINT command) and is never flown to.
    let survey: Vec<u16> = plan.items[1..].iter().filter(|i| i.command == CMD_WAYPOINT).map(|i| i.seq).collect();
    let done = survey.iter().filter(|s| outcome.reached.contains(s)).count();
    println!("  survey waypoints reached: {done} of {}", survey.len());
    if let Some(r) = &outcome.auto_rtl {
        println!("  automatic RTL: {r}");
    }
    if !outcome.operator_actions.is_empty() {
        println!("  operator actions: {}", outcome.operator_actions.join(", "));
    }
    println!("  flight log: {} ({rows} rows); load it with `zamex ingest-flight --log <file>`", log_path.display());
    Ok(ExitCode::SUCCESS)
}

fn parse_lonlat(s: &str) -> AnyResult<(f64, f64)> {
    let parts: Vec<f64> = s.split(',').map(|p| p.trim().parse::<f64>()).collect::<Result<_, _>>()?;
    match parts.as_slice() {
        [lon, lat] => Ok((*lat, *lon)),
        _ => Err("expected LON,LAT".into()),
    }
}

fn simulate(a: SimArgs) -> AnyResult<ExitCode> {
    let home = match (&a.home, &a.plan) {
        (Some(h), _) => parse_lonlat(h)?,
        (None, Some(p)) => parse_wpl(&read(p)?)?.home(),
        (None, None) => return Err("give --home LON,LAT or --plan FILE".into()),
    };
    let cfg = sim::SimConfig {
        address: a.listen.clone(),
        home,
        time_scale: a.time_scale,
        battery_pct: a.battery,
        speed_mps: a.speed,
        ..sim::SimConfig::default()
    };
    let handle = sim::spawn(cfg)?;
    println!("SIMULATED aircraft (kinematic only, not a flight simulator) at lat {:.6}, lon {:.6}", home.0, home.1);
    println!("Listening on {}. Connect with e.g. --connect udpout:{}", a.listen, a.listen.trim_start_matches("udpin:"));
    println!("Ctrl-C to stop.");
    let mut last = String::new();
    loop {
        thread::sleep(Duration::from_secs(2));
        let s = handle.state();
        let line = format!(
            "  sim: {} {} alt {:.1} m battery {:.0}% item {}/{}",
            copter::name(s.mode),
            if s.armed { "ARMED" } else { "disarmed" },
            s.alt,
            s.battery_pct,
            s.current,
            s.mission_len.saturating_sub(1)
        );
        if line != last {
            println!("{line}");
            last = line;
        }
    }
}

fn run() -> AnyResult<ExitCode> {
    match Cli::parse().cmd {
        Cmd::Check(c) => {
            let (_, fence, report) = load(&c.plan)?;
            if c.json {
                println!("{}", report_json(&c.plan.plan, &report, fence.is_some()));
            } else {
                print_report(&c.plan.plan, &report, fence.is_some());
            }
            Ok(if report.ok() { ExitCode::SUCCESS } else { ExitCode::from(2) })
        }
        Cmd::Upload { connect: addr, plan: a } => {
            let (plan, fence, report) = load(&a)?;
            print_report(&a.plan, &report, fence.is_some());
            if !report.ok() {
                return Ok(ExitCode::from(2));
            }
            let link = connect(&addr)?;
            upload_and_verify(&link, &plan)?;
            Ok(ExitCode::SUCCESS)
        }
        Cmd::Fly(a) => fly(a),
        Cmd::Rtl { connect: addr } => {
            let link = connect(&addr)?;
            vehicle::return_to_launch(&link)?;
            println!("RTL accepted.");
            Ok(ExitCode::SUCCESS)
        }
        Cmd::Watch { connect: addr, log } => {
            let link = connect(&addr)?;
            if let Some(p) = &log {
                link.start_log(p)?;
            }
            let commands = operator_input();
            println!("Watching only (no automatic actions). Type quit to stop; rtl/land/loiter are still available.");
            let home = link.snapshot();
            let home = (home.lat.unwrap_or(0.0), home.lon.unwrap_or(0.0));
            let safety = SafetyConfig { battery_rtl_pct: i8::MIN, fence: None, ..SafetyConfig::default() };
            flight::monitor(&link, home, 0, &safety, Some(&commands), &mut io::stdout())?;
            Ok(ExitCode::SUCCESS)
        }
        Cmd::Simulate(a) => simulate(a),
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(code) => code,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::from(1)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn json_strings_are_escaped() {
        assert_eq!(json_str(r#"a "b" \ c"#), r#""a \"b\" \\ c""#);
        assert_eq!(json_str("line\nbreak\u{1}"), "\"line\\nbreak\\u0001\"");
    }

    #[test]
    fn report_json_has_the_facts_and_problems() {
        let r = PlanReport {
            n_items: 12, n_nav: 9, max_alt_m: 40.0, max_range_m: 1620.4, flight_m: 8800.0, est_minutes: 18.3,
            uses_terrain_frame: false, problems: vec!["furthest waypoint 1620 m from launch, limit 1500 m".into()],
        };
        let j = report_json(Path::new("T004_sortie04.waypoints"), &r, true);
        assert!(j.starts_with(r#"{"plan":"T004_sortie04.waypoints","ok":false,"problems":["furthest"#), "{j}");
        assert!(j.contains(r#""max_range_m":1620.40"#) && j.ends_with(r#""fenced":true}"#), "{j}");
        assert!(report_json(Path::new("p"), &PlanReport { problems: vec![], max_alt_m: f64::NAN, ..r }, false)
            .contains(r#""ok":true,"problems":[],"items":12,"positional":9,"max_alt_m":null"#));
    }
}
