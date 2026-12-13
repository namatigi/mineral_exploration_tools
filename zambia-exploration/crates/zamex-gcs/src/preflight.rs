//! Preflight checks. Every check must pass before `fly` will even ask the
//! operator for confirmation.

use mavlink::dialects::common::{GpsFixType, MavAutopilot, MavType};

use crate::geo::haversine_m;
use crate::link::Link;
use crate::plan::{Plan, PlanReport};
use crate::vehicle::read_param;

#[derive(Debug, Clone)]
pub struct PreflightConfig {
    /// Minimum battery to start a mission.
    pub min_battery_pct: i8,
    pub min_satellites: u8,
    /// The aircraft must sit this close to the plan's launch point.
    pub launch_tolerance_m: f64,
    /// The autopilot's altitude fence must be at or below this.
    pub max_fence_alt_m: f64,
}

impl Default for PreflightConfig {
    fn default() -> Self {
        Self { min_battery_pct: 80, min_satellites: 8, launch_tolerance_m: 30.0, max_fence_alt_m: 120.0 }
    }
}

#[derive(Debug, Clone)]
pub struct Check {
    pub name: &'static str,
    pub ok: bool,
    pub detail: String,
}

fn check(name: &'static str, ok: bool, detail: impl Into<String>) -> Check {
    Check { name, ok, detail: detail.into() }
}

fn is_multirotor(t: u32) -> bool {
    [
        MavType::MAV_TYPE_QUADROTOR,
        MavType::MAV_TYPE_HEXAROTOR,
        MavType::MAV_TYPE_OCTOROTOR,
        MavType::MAV_TYPE_TRICOPTER,
        MavType::MAV_TYPE_COAXIAL,
        MavType::MAV_TYPE_HELICOPTER,
        MavType::MAV_TYPE_DODECAROTOR,
    ]
    .iter()
    .any(|m| *m as u32 == t)
}

pub fn run_preflight(link: &Link, plan: &Plan, report: &PlanReport, cfg: &PreflightConfig) -> Vec<Check> {
    let t = link.snapshot();
    let mut out = Vec::new();

    out.push(check(
        "altitude reference",
        !report.uses_terrain_frame,
        if report.uses_terrain_frame {
            "plan uses terrain-relative altitudes; height above launch, and so the fence check, is unknown"
        } else {
            "altitudes relative to launch"
        },
    ));
    out.push(check("plan", report.ok(), if report.ok() { "passed all plan checks".to_string() } else { report.problems.join("; ") }));
    let age = t.heartbeat_age_s();
    out.push(check("link", matches!(age, Some(a) if a < 3.0), format!("last heartbeat {:.1} s ago", age.unwrap_or(f64::INFINITY))));
    out.push(check(
        "autopilot",
        t.autopilot == MavAutopilot::MAV_AUTOPILOT_ARDUPILOTMEGA as u32,
        "this version supports ArduPilot only (PX4 flight modes differ)",
    ));
    out.push(check("vehicle type", is_multirotor(t.vehicle_type), "multirotor required (fixed-wing survey not supported yet)"));
    out.push(match t.prearm_ok {
        Some(true) => check("autopilot pre-arm", true, "autopilot reports its own pre-arm checks passing"),
        Some(false) => check("autopilot pre-arm", false, "autopilot pre-arm checks failing; see the PreArm messages"),
        None => check("autopilot pre-arm", true, "not reported by this autopilot"),
    });
    out.push(check("disarmed", !t.armed, if t.armed { "aircraft is already armed" } else { "on the ground, disarmed" }));
    out.push(check(
        "GPS",
        t.gps_fix >= GpsFixType::GPS_FIX_TYPE_3D_FIX as u32 && t.satellites >= cfg.min_satellites,
        format!("fix type {}, {} satellites (need 3D fix and {})", t.gps_fix, t.satellites, cfg.min_satellites),
    ));
    out.push(match t.battery_pct {
        Some(b) => check("battery", b >= cfg.min_battery_pct, format!("{b}% (need {}%)", cfg.min_battery_pct)),
        None => check("battery", false, "aircraft does not report battery level"),
    });
    let (hlat, hlon) = plan.home();
    out.push(match (t.lat, t.lon) {
        (Some(la), Some(lo)) => {
            let d = haversine_m(la, lo, hlat, hlon);
            check("launch point", d <= cfg.launch_tolerance_m, format!("aircraft is {d:.0} m from the planned launch point (limit {:.0} m)", cfg.launch_tolerance_m))
        }
        _ => check("launch point", false, "no position from the aircraft"),
    });

    // The aircraft's own fence is the safety net if this software or the link fails.
    let p = |n: &str| read_param(link, n).ok();
    let (enable, ftype, action, alt_max, radius) =
        (p("FENCE_ENABLE"), p("FENCE_TYPE"), p("FENCE_ACTION"), p("FENCE_ALT_MAX"), p("FENCE_RADIUS"));
    out.push(check("fence enabled", enable == Some(1.0), format!("FENCE_ENABLE = {}", fmt_opt(enable))));
    let bits = ftype.map(|v| v as u32).unwrap_or(0);
    out.push(check(
        "fence type",
        bits & 0b11 == 0b11,
        format!("FENCE_TYPE = {} (needs altitude bit 1 and circle bit 2)", fmt_opt(ftype)),
    ));
    out.push(check("fence action", matches!(action, Some(a) if a > 0.0), format!("FENCE_ACTION = {} (0 = report only)", fmt_opt(action))));
    out.push(check(
        "fence altitude",
        matches!(alt_max, Some(a) if (a as f64) <= cfg.max_fence_alt_m && (a as f64) >= report.max_alt_m + FENCE_ALT_MARGIN_M),
        format!(
            "FENCE_ALT_MAX = {} m; must be at least {FENCE_ALT_MARGIN_M:.0} m above the plan ({:.0} m) and at most {:.0} m",
            fmt_opt(alt_max), report.max_alt_m, cfg.max_fence_alt_m
        ),
    ));
    out.push(check(
        "fence radius",
        // The aircraft may sit up to launch_tolerance_m from the planned launch point.
        matches!(radius, Some(r) if (r as f64) >= report.max_range_m + cfg.launch_tolerance_m + FENCE_RADIUS_MARGIN_M),
        format!(
            "FENCE_RADIUS = {} m; plan reaches {:.0} m from launch, so it needs at least {:.0} m",
            fmt_opt(radius), report.max_range_m, report.max_range_m + cfg.launch_tolerance_m + FENCE_RADIUS_MARGIN_M
        ),
    ));
    let batt_fs = p("BATT_FS_LOW_ACT");
    out.push(check("battery failsafe", matches!(batt_fs, Some(a) if a > 0.0), format!("BATT_FS_LOW_ACT = {} (0 = none)", fmt_opt(batt_fs))));
    out
}

/// Margins between the plan and the aircraft's own fence.
pub const FENCE_ALT_MARGIN_M: f64 = 10.0;
pub const FENCE_RADIUS_MARGIN_M: f64 = 50.0;

fn fmt_opt(v: Option<f32>) -> String {
    v.map(|x| format!("{x}")).unwrap_or_else(|| "not received".into())
}

/// Wait until the autopilot has finished booting (heartbeat state past
/// UNINIT/BOOT/CALIBRATING). Mission storage is not ready before that.
pub fn wait_booted(link: &Link, timeout: std::time::Duration) -> bool {
    let start = std::time::Instant::now();
    loop {
        let t = link.snapshot();
        if t.last_heartbeat.is_some() && t.system_status >= 3 {
            return true;
        }
        if start.elapsed() >= timeout {
            return false;
        }
        std::thread::sleep(std::time::Duration::from_millis(100));
    }
}

/// Wait until the aircraft has a 3D GPS fix with enough satellites and is not
/// reporting failing pre-arm checks (GPS warm-up, EKF settling). Returns
/// whether it became ready before the timeout.
pub fn wait_ready(link: &Link, min_satellites: u8, timeout: std::time::Duration) -> bool {
    let start = std::time::Instant::now();
    loop {
        let t = link.snapshot();
        let gps = t.gps_fix >= GpsFixType::GPS_FIX_TYPE_3D_FIX as u32 && t.satellites >= min_satellites;
        if gps && t.prearm_ok != Some(false) && t.lat.is_some() {
            return true;
        }
        if start.elapsed() >= timeout {
            return false;
        }
        std::thread::sleep(std::time::Duration::from_millis(250));
    }
}

pub fn all_passed(checks: &[Check]) -> bool {
    checks.iter().all(|c| c.ok)
}
