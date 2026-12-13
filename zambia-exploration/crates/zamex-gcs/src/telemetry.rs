//! Live vehicle state, updated from every MAVLink message the autopilot sends,
//! and an optional CSV flight log (one row per position report).

use std::collections::VecDeque;
use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use mavlink::dialects::common::{MavMessage, MavModeFlag, MavSysStatusSensor};

use crate::geo::from_e7;

/// ArduCopter flight modes (HEARTBEAT custom_mode).
pub mod copter {
    pub const STABILIZE: u32 = 0;
    pub const ALT_HOLD: u32 = 2;
    pub const AUTO: u32 = 3;
    pub const GUIDED: u32 = 4;
    pub const LOITER: u32 = 5;
    pub const RTL: u32 = 6;
    pub const LAND: u32 = 9;
    pub const POSHOLD: u32 = 16;
    pub const BRAKE: u32 = 17;
    pub const SMART_RTL: u32 = 21;

    pub fn name(mode: u32) -> &'static str {
        match mode {
            STABILIZE => "STABILIZE",
            ALT_HOLD => "ALT_HOLD",
            AUTO => "AUTO",
            GUIDED => "GUIDED",
            LOITER => "LOITER",
            RTL => "RTL",
            LAND => "LAND",
            POSHOLD => "POSHOLD",
            BRAKE => "BRAKE",
            SMART_RTL => "SMART_RTL",
            _ => "OTHER",
        }
    }

    /// Modes in which the aircraft is already coming home or landing.
    pub fn is_returning(mode: u32) -> bool {
        matches!(mode, RTL | LAND | SMART_RTL)
    }
}

#[derive(Debug, Clone, Default)]
pub struct Telemetry {
    pub last_heartbeat: Option<Instant>,
    pub autopilot: u32,
    pub vehicle_type: u32,
    pub armed: bool,
    pub custom_mode: u32,
    /// MAV_STATE from the heartbeat (0 uninit, 1 boot, 2 calibrating, 3 standby, 4 active, ...).
    pub system_status: u32,
    pub lat: Option<f64>,
    pub lon: Option<f64>,
    pub rel_alt_m: f64,
    pub alt_msl_m: f64,
    pub ground_speed_mps: f64,
    pub heading_deg: f64,
    pub time_boot_ms: u32,
    pub battery_pct: Option<i8>,
    /// ArduPilot's own pre-arm verdict (SYS_STATUS health bit); None if not reported.
    pub prearm_ok: Option<bool>,
    pub voltage_v: f64,
    pub gps_fix: u32,
    pub satellites: u8,
    pub mission_seq: u16,
    pub reached: Vec<u16>,
    /// Recent STATUSTEXT messages with a running counter, so callers can print new ones.
    pub messages: VecDeque<(u64, String)>,
    pub message_count: u64,
}

impl Telemetry {
    pub fn heartbeat_age_s(&self) -> Option<f64> {
        self.last_heartbeat.map(|t| t.elapsed().as_secs_f64())
    }

    pub fn mode_name(&self) -> &'static str {
        copter::name(self.custom_mode)
    }

    /// Apply one message from the autopilot. Returns true for a position report.
    pub fn update(&mut self, msg: &MavMessage) -> bool {
        match msg {
            MavMessage::HEARTBEAT(h) => {
                self.last_heartbeat = Some(Instant::now());
                self.autopilot = h.autopilot as u32;
                self.vehicle_type = h.mavtype as u32;
                self.armed = h.base_mode.contains(MavModeFlag::MAV_MODE_FLAG_SAFETY_ARMED);
                self.custom_mode = h.custom_mode;
                self.system_status = h.system_status as u32;
            }
            MavMessage::GLOBAL_POSITION_INT(p) => {
                self.lat = Some(from_e7(p.lat));
                self.lon = Some(from_e7(p.lon));
                self.rel_alt_m = p.relative_alt as f64 / 1000.0;
                self.alt_msl_m = p.alt as f64 / 1000.0;
                self.ground_speed_mps = ((p.vx as f64).powi(2) + (p.vy as f64).powi(2)).sqrt() / 100.0;
                if p.hdg != u16::MAX {
                    self.heading_deg = p.hdg as f64 / 100.0;
                }
                self.time_boot_ms = p.time_boot_ms;
                return true;
            }
            MavMessage::SYS_STATUS(s) => {
                self.battery_pct = (s.battery_remaining >= 0).then_some(s.battery_remaining);
                self.voltage_v = s.voltage_battery as f64 / 1000.0;
                let bit = MavSysStatusSensor::MAV_SYS_STATUS_PREARM_CHECK;
                self.prearm_ok = s
                    .onboard_control_sensors_present
                    .contains(bit)
                    .then(|| s.onboard_control_sensors_health.contains(bit));
            }
            MavMessage::GPS_RAW_INT(g) => {
                self.gps_fix = g.fix_type as u32;
                self.satellites = g.satellites_visible;
            }
            MavMessage::MISSION_CURRENT(m) => self.mission_seq = m.seq,
            MavMessage::MISSION_ITEM_REACHED(r) => {
                if self.reached.last() != Some(&r.seq) {
                    self.reached.push(r.seq);
                }
            }
            MavMessage::STATUSTEXT(s) => {
                let text = String::from_utf8_lossy(&s.text[..]).trim_end_matches('\0').trim().to_string();
                self.message_count += 1;
                self.messages.push_back((self.message_count, text));
                while self.messages.len() > 50 {
                    self.messages.pop_front();
                }
            }
            _ => {}
        }
        false
    }
}

/// CSV flight log written as position reports arrive. Columns match what
/// `zamex ingest-flight` reads.
pub struct FlightLog {
    out: BufWriter<File>,
    rows: u64,
}

impl FlightLog {
    pub const HEADER: &'static str = "utc_s,time_boot_ms,lat,lon,rel_alt_m,alt_msl_m,ground_speed_mps,heading_deg,\
mode,armed,battery_pct,voltage_v,gps_fix,satellites,mission_seq";

    pub fn create(path: &Path) -> std::io::Result<Self> {
        let mut out = BufWriter::new(File::create(path)?);
        writeln!(out, "{}", Self::HEADER)?;
        Ok(Self { out, rows: 0 })
    }

    pub fn write(&mut self, t: &Telemetry) -> std::io::Result<()> {
        let (Some(lat), Some(lon)) = (t.lat, t.lon) else { return Ok(()) };
        let utc = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0);
        writeln!(
            self.out,
            "{utc:.3},{},{lat:.8},{lon:.8},{:.2},{:.2},{:.2},{:.1},{},{},{},{:.2},{},{},{}",
            t.time_boot_ms,
            t.rel_alt_m,
            t.alt_msl_m,
            t.ground_speed_mps,
            t.heading_deg,
            t.mode_name(),
            t.armed as u8,
            t.battery_pct.map(|b| b.to_string()).unwrap_or_default(),
            t.voltage_v,
            t.gps_fix,
            t.satellites,
            t.mission_seq,
        )?;
        self.rows += 1;
        if self.rows % 20 == 0 {
            self.out.flush()?;
        }
        Ok(())
    }

    pub fn rows(&self) -> u64 {
        self.rows
    }

    pub fn flush(&mut self) -> std::io::Result<()> {
        self.out.flush()
    }
}
