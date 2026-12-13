//! Flights against ArduPilot's own SITL simulator: the real ArduCopter flight
//! code, not the built-in kinematic simulator.
//!
//! Opt-in, because it needs ArduPilot built locally (README, "Testing against
//! ArduPilot SITL"):
//!
//!     cargo test -p zamex-gcs --test sitl -- --ignored --nocapture
//!
//! Set ZAMEX_SITL_BIN to use an arducopter binary elsewhere.

use std::fs;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

use zamex_gcs::flight::{self, SafetyConfig};
use zamex_gcs::geo::LocalFrame;
use zamex_gcs::link::Link;
use zamex_gcs::plan::{check_plan, parse_wpl, Fence, Limits, Plan};
use zamex_gcs::preflight::{all_passed, run_preflight, wait_booted, wait_ready, PreflightConfig};
use zamex_gcs::vehicle;

const HOME: (f64, f64) = (-12.55, 27.85);
const SPEEDUP: u32 = 10;

fn project_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn sitl_binary() -> PathBuf {
    let p = std::env::var("ZAMEX_SITL_BIN")
        .map(PathBuf::from)
        .unwrap_or_else(|_| project_root().join("third_party/ardupilot/build/sitl/bin/arducopter"));
    assert!(p.exists(), "ArduCopter SITL not found at {}; build it first (README)", p.display());
    p
}

/// A running SITL instance, killed when dropped.
struct Sitl {
    child: Child,
    port: u16,
}

impl Drop for Sitl {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn launch(instance: u16) -> Sitl {
    let bin = sitl_binary().canonicalize().unwrap();
    // .../ardupilot/build/sitl/bin/arducopter → .../ardupilot
    let ardupilot = bin.ancestors().nth(4).unwrap().to_path_buf();
    let run_dir = std::env::temp_dir().join(format!("zamex_sitl_{instance}_{}", std::process::id()));
    fs::create_dir_all(&run_dir).unwrap();
    let log = fs::File::create(run_dir.join("sitl.log")).unwrap();
    println!("SITL instance {instance}: output in {}", run_dir.join("sitl.log").display());
    let defaults = format!(
        "{},{}",
        ardupilot.join("Tools/autotest/default_params/copter.parm").display(),
        project_root().join("config/sitl/zamex-copter.parm").display()
    );
    let child = Command::new(&bin)
        .current_dir(&run_dir)
        .args(["--model", "quad", "--speedup", &SPEEDUP.to_string(), "-w", "-I", &instance.to_string()])
        .args(["--home", &format!("{},{},1300,0", HOME.0, HOME.1), "--defaults", &defaults])
        .stdout(Stdio::from(log.try_clone().unwrap()))
        .stderr(Stdio::from(log))
        .spawn()
        .expect("start arducopter");
    Sitl { child, port: 5760 + 10 * instance }
}

fn connect(sitl: &Sitl) -> Link {
    let start = Instant::now();
    loop {
        match Link::connect(&format!("tcpout:127.0.0.1:{}", sitl.port)) {
            Ok(link) => {
                link.wait_heartbeat(Duration::from_secs(30)).expect("SITL heartbeat");
                vehicle::request_streams(&link).unwrap();
                assert!(wait_booted(&link, Duration::from_secs(60)), "SITL did not finish booting");
                return link;
            }
            Err(_) if start.elapsed() < Duration::from_secs(30) => thread::sleep(Duration::from_millis(250)),
            Err(e) => panic!("cannot connect to SITL: {e}"),
        }
    }
}

/// home, takeoff 30 m, a 3-line survey east of home, RTL.
fn plan() -> Plan {
    let f = LocalFrame::new(HOME.0, HOME.1);
    let mut rows = vec![
        format!("0\t1\t0\t16\t0\t0\t0\t0\t{}\t{}\t0\t1", HOME.0, HOME.1),
        format!("1\t0\t3\t22\t0\t0\t0\t0\t{}\t{}\t30\t1", HOME.0, HOME.1),
    ];
    let pts = [(50.0, 20.0), (50.0, 200.0), (100.0, 200.0), (100.0, 20.0), (150.0, 20.0), (150.0, 200.0)];
    for (i, (e, n)) in pts.iter().enumerate() {
        let (lat, lon) = f.to_global(*e, *n);
        rows.push(format!("{}\t0\t3\t16\t0\t0\t0\t0\t{lat:.8}\t{lon:.8}\t30\t1", i + 2));
    }
    rows.push(format!("{}\t0\t3\t20\t0\t0\t0\t0\t0\t0\t0\t1", pts.len() + 2));
    parse_wpl(&format!("QGC WPL 110\n{}\n", rows.join("\n"))).unwrap()
}

fn square_fence(half: f64) -> Fence {
    let f = LocalFrame::new(HOME.0, HOME.1);
    Fence {
        vertices: [(-half, -half), (half, -half), (half, half), (-half, half)]
            .iter()
            .map(|&(e, n)| f.to_global(e, n))
            .collect(),
    }
}

/// Connect, upload + verify, wait for GPS/EKF, run preflight, start.
fn prepare_and_start(sitl: &Sitl, p: &Plan) -> Link {
    let link = connect(sitl);
    let items = vehicle::mission_items(p, link.target().unwrap()).unwrap();
    vehicle::upload_mission(&link, &items).unwrap();
    let onboard = vehicle::download_mission(&link).unwrap();
    vehicle::verify_mission(&items, &onboard).expect("read-back must match");

    assert!(wait_ready(&link, 8, Duration::from_secs(120)), "SITL never became ready: {:?}", link.snapshot().messages);
    let report = check_plan(p, Some(&square_fence(400.0)), &Limits::default());
    let checks = run_preflight(&link, p, &report, &PreflightConfig::default());
    assert!(all_passed(&checks), "{checks:#?}");
    flight::start(&link).expect("arm + AUTO + mission start");
    link
}

#[test]
#[ignore = "needs ArduPilot SITL built locally"]
fn sitl_flies_survey_and_lands_home() {
    let sitl = launch(3);
    let p = plan();
    let link = prepare_and_start(&sitl, &p);
    let safety = SafetyConfig { fence: Some(square_fence(400.0)), max_watch: Duration::from_secs(600), ..SafetyConfig::default() };
    let mut out = Vec::new();
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut out).unwrap();
    println!("{}", String::from_utf8_lossy(&out));
    println!("{outcome:?}");

    assert!(outcome.landed);
    assert!(outcome.auto_rtl.is_none());
    for seq in 2..=7 {
        assert!(outcome.reached.contains(&seq), "waypoint {seq} not reached: {:?}", outcome.reached);
    }
    assert!((outcome.max_alt_m - 30.0).abs() < 3.0, "max altitude {}", outcome.max_alt_m);
    assert!(outcome.final_distance_to_home_m.unwrap() < 5.0, "landed {:?} m from home", outcome.final_distance_to_home_m);
}

#[test]
#[ignore = "needs ArduPilot SITL built locally"]
fn sitl_accepts_auto_rtl_on_geofence_breach() {
    let sitl = launch(4);
    let p = plan();
    let link = prepare_and_start(&sitl, &p);
    let safety = SafetyConfig { fence: Some(square_fence(120.0)), max_watch: Duration::from_secs(600), ..SafetyConfig::default() };
    let mut out = Vec::new();
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut out).unwrap();
    println!("{}", String::from_utf8_lossy(&out));

    assert_eq!(outcome.auto_rtl.as_deref(), Some("aircraft left the geofence"));
    assert!(outcome.landed);
    assert!(outcome.max_range_m < 200.0, "max range {:.0} m", outcome.max_range_m);
    assert!(outcome.final_distance_to_home_m.unwrap() < 5.0);
}
