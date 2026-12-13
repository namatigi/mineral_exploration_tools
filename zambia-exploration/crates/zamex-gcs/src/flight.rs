//! Starting a mission and watching it until the aircraft has landed.

use std::io::Write;
use std::sync::mpsc::Receiver;
use std::thread;
use std::time::{Duration, Instant};

use crate::geo::haversine_m;
use crate::link::Link;
use crate::plan::Fence;
use crate::telemetry::copter;
use crate::vehicle;
use crate::{Error, Result};

/// Commands the operator can type while the aircraft flies.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OperatorCommand {
    Rtl,
    Land,
    Loiter,
    Status,
    /// Stop watching. The aircraft carries on under its own control.
    Quit,
}

impl OperatorCommand {
    pub fn parse(s: &str) -> Option<Self> {
        match s.trim().to_lowercase().as_str() {
            "rtl" | "home" => Some(Self::Rtl),
            "land" => Some(Self::Land),
            "loiter" | "hold" | "pause" => Some(Self::Loiter),
            "status" | "s" => Some(Self::Status),
            "quit" | "q" | "exit" => Some(Self::Quit),
            _ => None,
        }
    }
}

#[derive(Debug, Clone)]
pub struct SafetyConfig {
    /// This software orders RTL below this battery level (a layer above the autopilot's own failsafe).
    pub battery_rtl_pct: i8,
    /// Polygon geofence; leaving it orders RTL.
    pub fence: Option<Fence>,
    pub link_warning_s: f64,
    pub status_every: Duration,
    /// Give up watching after this long (the aircraft is unaffected).
    pub max_watch: Duration,
    /// How often a failed automatic RTL is retried while its cause persists.
    pub rtl_retry: Duration,
}

impl Default for SafetyConfig {
    fn default() -> Self {
        Self {
            battery_rtl_pct: 25,
            fence: None,
            link_warning_s: 5.0,
            status_every: Duration::from_secs(2),
            max_watch: Duration::from_secs(3600),
            rtl_retry: Duration::from_secs(3),
        }
    }
}

#[derive(Debug, Clone, Default)]
pub struct FlightOutcome {
    pub landed: bool,
    pub reached: Vec<u16>,
    /// Why this software ordered a return, if it did.
    pub auto_rtl: Option<String>,
    pub operator_actions: Vec<String>,
    pub max_alt_m: f64,
    pub max_range_m: f64,
    pub duration_s: f64,
    pub final_distance_to_home_m: Option<f64>,
}

/// GUIDED → arm → AUTO → MISSION_START. On failure, ask for a plain disarm,
/// which the autopilot only accepts on the ground. If it stays armed the
/// caller must keep monitoring: the aircraft may already be flying.
pub fn start(link: &Link) -> Result<()> {
    let attempt = (|| {
        vehicle::set_mode(link, copter::GUIDED)?;
        vehicle::arm(link)?;
        vehicle::set_mode(link, copter::AUTO)?;
        vehicle::start_mission(link)
    })();
    if attempt.is_err() && link.snapshot().armed {
        let _ = vehicle::disarm(link);
    }
    attempt
}


/// Watch the flight until landed and disarmed, enforcing the safety config.
pub fn monitor(
    link: &Link,
    home: (f64, f64),
    n_items: usize,
    safety: &SafetyConfig,
    commands: Option<&Receiver<OperatorCommand>>,
    out: &mut dyn Write,
) -> Result<FlightOutcome> {
    let start = Instant::now();
    let mut outcome = FlightOutcome::default();
    let mut last_status = Instant::now() - safety.status_every;
    let mut seen_msg = link.snapshot().message_count;
    let mut was_armed = false;
    let mut link_warned = false;
    let mut last_rtl_try: Option<Instant> = None;

    loop {
        thread::sleep(Duration::from_millis(100));
        let t = link.snapshot();

        for (n, text) in t.messages.iter() {
            if *n > seen_msg {
                let _ = writeln!(out, "  [aircraft] {text}");
                seen_msg = *n;
            }
        }
        was_armed |= t.armed;
        outcome.max_alt_m = outcome.max_alt_m.max(t.rel_alt_m);
        let dist_home = match (t.lat, t.lon) {
            (Some(la), Some(lo)) => Some(haversine_m(la, lo, home.0, home.1)),
            _ => None,
        };
        if let Some(d) = dist_home {
            outcome.max_range_m = outcome.max_range_m.max(d);
        }

        let print_status = |out: &mut dyn Write| {
            let _ = writeln!(
                out,
                "  {:>9} | {} | alt {:5.1} m | {:4.1} m/s | home {:5.0} m | item {}/{} | battery {} | GPS {} sats",
                t.mode_name(),
                if t.armed { "ARMED   " } else { "disarmed" },
                t.rel_alt_m,
                t.ground_speed_mps,
                dist_home.unwrap_or(f64::NAN),
                t.mission_seq,
                n_items.saturating_sub(1),
                t.battery_pct.map(|b| format!("{b}%")).unwrap_or_else(|| "?".into()),
                t.satellites
            );
        };
        if last_status.elapsed() >= safety.status_every {
            print_status(out);
            last_status = Instant::now();
        }

        // Link health: the aircraft's own GCS failsafe acts on a lost link; we just say so.
        match t.heartbeat_age_s() {
            Some(a) if a > safety.link_warning_s && !link_warned => {
                let _ = writeln!(out, "  WARNING: no heartbeat for {a:.0} s; the aircraft's failsafe will act. Use the RC transmitter.");
                link_warned = true;
            }
            Some(a) if a <= safety.link_warning_s && link_warned => {
                let _ = writeln!(out, "  link restored");
                link_warned = false;
            }
            _ => {}
        }

        // Automatic return: low battery or outside the polygon fence.
        if t.armed && outcome.auto_rtl.is_none() && !copter::is_returning(t.custom_mode) {
            let reason = match (t.battery_pct, &safety.fence, t.lat, t.lon) {
                (Some(b), _, _, _) if b < safety.battery_rtl_pct => {
                    Some(format!("battery {b}% below {}%", safety.battery_rtl_pct))
                }
                (_, Some(f), Some(la), Some(lo)) if !f.contains(la, lo) => Some("aircraft left the geofence".to_string()),
                _ => None,
            };
            // Retried every rtl_retry until the aircraft accepts it (e.g. after a link gap).
            if let Some(reason) = reason.filter(|_| last_rtl_try.is_none_or(|at| at.elapsed() >= safety.rtl_retry)) {
                last_rtl_try = Some(Instant::now());
                let _ = writeln!(out, "  AUTO-RTL: {reason}. Returning to launch.");
                match vehicle::return_to_launch(link) {
                    Ok(()) => outcome.auto_rtl = Some(reason),
                    Err(e) => {
                        let _ = writeln!(
                            out,
                            "  RTL command failed ({e}); retrying in {:.0} s. TAKE CONTROL WITH THE RC TRANSMITTER.",
                            safety.rtl_retry.as_secs_f64()
                        );
                    }
                }
            }
        }

        if let Some(rx) = commands {
            while let Ok(cmd) = rx.try_recv() {
                let result = match cmd {
                    OperatorCommand::Rtl => vehicle::return_to_launch(link).map(|_| "RTL"),
                    OperatorCommand::Land => vehicle::set_mode(link, copter::LAND).map(|_| "LAND"),
                    OperatorCommand::Loiter => vehicle::set_mode(link, copter::LOITER).map(|_| "LOITER"),
                    OperatorCommand::Status => {
                        print_status(out);
                        continue;
                    }
                    OperatorCommand::Quit => {
                        let _ = writeln!(out, "  stopped watching; the aircraft continues under its own control");
                        return Ok(finish(outcome, &t, dist_home, start));
                    }
                };
                match result {
                    Ok(mode) => {
                        let _ = writeln!(out, "  operator: {mode} accepted");
                        outcome.operator_actions.push(mode.to_string());
                    }
                    Err(e) => {
                        let _ = writeln!(out, "  operator command failed: {e}");
                    }
                }
            }
        }

        if was_armed && !t.armed {
            outcome.landed = true;
            let _ = writeln!(out, "  landed and disarmed");
            return Ok(finish(outcome, &t, dist_home, start));
        }
        if start.elapsed() > safety.max_watch {
            return Err(Error::Timeout("stopped watching after the maximum watch time".into()));
        }
    }
}

fn finish(mut o: FlightOutcome, t: &crate::telemetry::Telemetry, dist_home: Option<f64>, start: Instant) -> FlightOutcome {
    o.reached = t.reached.clone();
    o.duration_s = start.elapsed().as_secs_f64();
    o.final_distance_to_home_m = dist_home;
    o
}
