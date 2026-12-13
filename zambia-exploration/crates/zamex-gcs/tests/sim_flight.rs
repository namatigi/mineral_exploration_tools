//! End-to-end tests: the ground-control code talks real MAVLink over UDP to
//! the built-in simulated aircraft (time-accelerated).

use std::net::UdpSocket;
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant};

use zamex_gcs::flight::{self, OperatorCommand, SafetyConfig};
use zamex_gcs::geo::{haversine_m, LocalFrame};
use zamex_gcs::link::Link;
use zamex_gcs::plan::{check_plan, parse_wpl, Fence, Limits, Plan};
use zamex_gcs::preflight::{all_passed, run_preflight, PreflightConfig};
use zamex_gcs::sim::{self, SimConfig, SimHandle};
use zamex_gcs::vehicle;

const HOME: (f64, f64) = (-12.55, 27.85);

fn free_port() -> u16 {
    UdpSocket::bind("127.0.0.1:0").unwrap().local_addr().unwrap().port()
}

/// home, takeoff, lawnmower over a local box (east 50..150 m, north 0..`north` m), RTL.
fn plan(north: f64) -> Plan {
    let f = LocalFrame::new(HOME.0, HOME.1);
    let mut rows = vec![
        format!("0\t1\t0\t16\t0\t0\t0\t0\t{}\t{}\t0\t1", HOME.0, HOME.1),
        format!("1\t0\t3\t22\t0\t0\t0\t0\t{}\t{}\t30\t1", HOME.0, HOME.1),
    ];
    let pts = [(50.0, 20.0), (50.0, north), (100.0, north), (100.0, 20.0), (150.0, 20.0), (150.0, north)];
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

fn start_sim(cfg: SimConfig) -> (SimHandle, Link) {
    let port = free_port();
    let sim = sim::spawn(SimConfig { address: format!("udpin:127.0.0.1:{port}"), ..cfg }).unwrap();
    let link = Link::connect(&format!("udpout:127.0.0.1:{port}")).unwrap();
    link.wait_heartbeat(Duration::from_secs(5)).expect("heartbeat");
    let t0 = Instant::now();
    while t0.elapsed() < Duration::from_secs(3) {
        let t = link.snapshot();
        if t.lat.is_some() && t.battery_pct.is_some() {
            break;
        }
        thread::sleep(Duration::from_millis(50));
    }
    (sim, link)
}

fn fast() -> SimConfig {
    SimConfig { home: HOME, time_scale: 40.0, ..SimConfig::default() }
}

fn quiet_safety() -> SafetyConfig {
    SafetyConfig { status_every: Duration::from_secs(3600), max_watch: Duration::from_secs(60), ..SafetyConfig::default() }
}

fn upload(link: &Link, p: &Plan) {
    let items = vehicle::mission_items(p, link.target().unwrap()).unwrap();
    vehicle::upload_mission(link, &items).unwrap();
    let onboard = vehicle::download_mission(link).unwrap();
    vehicle::verify_mission(&items, &onboard).unwrap();
}

#[test]
fn full_mission_uploads_verifies_flies_and_lands() {
    let (sim, link) = start_sim(fast());
    let p = plan(250.0);
    let fence = square_fence(400.0);
    let report = check_plan(&p, Some(&fence), &Limits::default());
    assert!(report.ok(), "{:?}", report.problems);

    upload(&link, &p);
    let checks = run_preflight(&link, &p, &report, &PreflightConfig::default());
    assert!(all_passed(&checks), "{checks:#?}");

    let log = std::env::temp_dir().join(format!("zamex_gcs_test_{}.csv", free_port()));
    link.start_log(&log).unwrap();
    flight::start(&link).unwrap();
    let mut out = Vec::new();
    let safety = SafetyConfig { fence: Some(fence), ..quiet_safety() };
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut out).unwrap();
    let rows = link.stop_log();

    assert!(outcome.landed, "{}", String::from_utf8_lossy(&out));
    assert_eq!(outcome.reached, vec![1, 2, 3, 4, 5, 6, 7], "takeoff and every survey waypoint, in order");
    assert!(outcome.auto_rtl.is_none());
    assert!(outcome.final_distance_to_home_m.unwrap() < 2.0);
    assert!((outcome.max_alt_m - 30.0).abs() < 1.0);
    let s = sim.state();
    assert!(!s.armed && s.alt == 0.0);

    let text = std::fs::read_to_string(&log).unwrap();
    assert!(text.starts_with("utc_s,time_boot_ms,lat,lon,rel_alt_m"));
    assert!(rows > 20, "only {rows} log rows");
    let _ = std::fs::remove_file(log);
}

#[test]
fn gcs_orders_rtl_on_low_battery() {
    // 32 % and ~0.11 %/s: the GCS limit (26 %) is crossed mid-survey, well before
    // the aircraft's own failsafe (20 %).
    let (sim, link) = start_sim(SimConfig { battery_pct: 32.0, endurance_s: 900.0, ..fast() });
    let p = plan(600.0);
    upload(&link, &p);
    // Preflight would refuse a 29 % battery, which is the point; skip it to test the in-flight layer.
    flight::start(&link).unwrap();
    let safety = SafetyConfig { battery_rtl_pct: 26, ..quiet_safety() };
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut Vec::new()).unwrap();

    assert!(outcome.auto_rtl.as_deref().unwrap_or("").contains("battery"), "{outcome:?}");
    assert!(outcome.landed);
    assert!(outcome.reached.len() < 7, "should have turned back early: {:?}", outcome.reached);
    assert!(outcome.final_distance_to_home_m.unwrap() < 2.0);
    assert!(!sim.state().events.iter().any(|e| e == "Battery failsafe"), "GCS layer should act before the aircraft's own failsafe");
}

#[test]
fn gcs_orders_rtl_when_leaving_polygon_fence() {
    let (_sim, link) = start_sim(fast());
    let p = plan(250.0);
    upload(&link, &p);
    flight::start(&link).unwrap();
    // Fence tighter than the plan, as if the aircraft drifted out (wind, bad plan).
    let safety = SafetyConfig { fence: Some(square_fence(120.0)), ..quiet_safety() };
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut Vec::new()).unwrap();
    assert_eq!(outcome.auto_rtl.as_deref(), Some("aircraft left the geofence"));
    assert!(outcome.landed);
    assert!(outcome.max_range_m < 200.0, "turned back soon after the breach: {:.0} m", outcome.max_range_m);
    assert!(outcome.final_distance_to_home_m.unwrap() < 2.0);
}

#[test]
fn operator_can_order_rtl() {
    let (_sim, link) = start_sim(fast());
    let p = plan(600.0);
    upload(&link, &p);
    flight::start(&link).unwrap();
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        thread::sleep(Duration::from_millis(800));
        tx.send(OperatorCommand::Rtl).unwrap();
    });
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &quiet_safety(), Some(&rx), &mut Vec::new()).unwrap();
    assert_eq!(outcome.operator_actions, vec!["RTL".to_string()]);
    assert!(outcome.landed && outcome.final_distance_to_home_m.unwrap() < 2.0);
}

#[test]
fn preflight_blocks_unsafe_setups() {
    // Aircraft fence disabled, and the aircraft sits 200 m from the planned launch point.
    let f = LocalFrame::new(HOME.0, HOME.1);
    let mut params = sim::default_params();
    params.retain(|(k, _)| k != "FENCE_ENABLE");
    params.push(("FENCE_ENABLE".into(), 0.0));
    let (_sim, link) = start_sim(SimConfig { home: f.to_global(0.0, -200.0), params, ..fast() });
    let p = plan(250.0);
    let report = check_plan(&p, None, &Limits::default());
    let checks = run_preflight(&link, &p, &report, &PreflightConfig::default());
    let failed: Vec<&str> = checks.iter().filter(|c| !c.ok).map(|c| c.name).collect();
    assert_eq!(failed, vec!["launch point", "fence enabled"], "{checks:#?}");
}

#[test]
fn aircraft_refuses_auto_without_mission_and_start_reports_it() {
    let (sim, link) = start_sim(fast());
    let err = flight::start(&link).unwrap_err();
    assert!(err.to_string().contains("AUTO"), "{err}");
    thread::sleep(Duration::from_millis(300));
    assert!(!sim.state().armed, "start failure must leave the aircraft disarmed");
}

#[test]
fn verification_catches_a_changed_item() {
    let p = plan(250.0);
    let sent = vehicle::mission_items(&p, (1, 1)).unwrap();
    let mut onboard = sent.clone();
    onboard[3].z += 5.0;
    let err = vehicle::verify_mission(&sent, &onboard).unwrap_err();
    assert!(err.to_string().contains("item 3"));

    // Equivalent encodings an autopilot may return must still verify:
    // _INT frame variants, and a TAKEOFF stored without coordinates.
    #[allow(deprecated)]
    let rel_int = mavlink::dialects::common::MavFrame::MAV_FRAME_GLOBAL_RELATIVE_ALT_INT;
    let mut onboard = sent.clone();
    for it in onboard.iter_mut().skip(1) {
        it.frame = rel_int;
    }
    onboard[1].x = 0;
    onboard[1].y = 0;
    vehicle::verify_mission(&sent, &onboard).expect("equivalent encodings verify");
    assert!(haversine_m(HOME.0, HOME.1, HOME.0, HOME.1) == 0.0);
}

#[test]
fn another_component_heartbeat_does_not_end_supervision() {
    // A gimbal (component 154) on the same aircraft sends "disarmed" heartbeats.
    let (_sim, link) = start_sim(SimConfig { extra_component: Some(154), ..fast() });
    let p = plan(250.0);
    upload(&link, &p);
    flight::start(&link).unwrap();
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &quiet_safety(), None, &mut Vec::new()).unwrap();
    assert!(outcome.landed);
    assert_eq!(outcome.reached, vec![1, 2, 3, 4, 5, 6, 7], "supervision must last the whole mission");
    assert!(outcome.final_distance_to_home_m.unwrap() < 2.0);
}

#[test]
fn failed_auto_rtl_is_retried() {
    // The aircraft refuses the first RTL attempt (mode change and RTL command).
    let (_sim, link) = start_sim(SimConfig { battery_pct: 32.0, endurance_s: 900.0, refuse_rtl: 2, ..fast() });
    let p = plan(600.0);
    upload(&link, &p);
    flight::start(&link).unwrap();
    let mut out = Vec::new();
    // Retry quickly: at 40x time a 3 s gap is two simulated minutes.
    let safety = SafetyConfig { battery_rtl_pct: 26, rtl_retry: Duration::from_millis(300), ..quiet_safety() };
    let outcome = flight::monitor(&link, p.home(), p.items.len(), &safety, None, &mut out).unwrap();
    let text = String::from_utf8_lossy(&out);
    assert!(text.contains("retrying"), "{text}");
    assert!(outcome.auto_rtl.as_deref().unwrap_or("").contains("battery"), "{outcome:?}");
    assert!(outcome.landed && outcome.final_distance_to_home_m.unwrap() < 2.0);
}

#[test]
fn upload_is_refused_while_armed() {
    let (sim, link) = start_sim(fast());
    let p = plan(600.0);
    upload(&link, &p);
    flight::start(&link).unwrap();
    let items = vehicle::mission_items(&p, link.target().unwrap()).unwrap();
    let err = vehicle::upload_mission(&link, &items).unwrap_err();
    assert!(err.to_string().contains("armed"), "{err}");
    vehicle::return_to_launch(&link).unwrap();
    // Still at the launch point, so it lands almost at once; wait on the simulator.
    let t0 = Instant::now();
    while sim.state().armed && t0.elapsed() < Duration::from_secs(30) {
        thread::sleep(Duration::from_millis(50));
    }
    assert!(!sim.state().armed, "should have landed and disarmed");
}
