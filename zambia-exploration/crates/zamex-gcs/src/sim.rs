//! A built-in simulated ArduCopter for testing zamex-gcs without hardware.
//!
//! KINEMATIC ONLY. It flies straight lines at a fixed speed, drains the
//! battery linearly and copies the main ArduPilot behaviours this tool relies
//! on (modes, arming rules, mission protocol, parameters, fence and battery
//! failsafes, RTL and landing). It has no aerodynamics, wind, GPS noise or
//! sensor failures. It is NOT a substitute for ArduPilot SITL or for test
//! flights with the real aircraft.

use std::io;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use mavlink::dialects::common::{
    GpsFixType, MavAutopilot, MavCmd, MavMessage, MavMissionResult, MavModeFlag, MavParamType, MavResult,
    MavSeverity, MavState, MavSysStatusSensor, MavType, COMMAND_ACK_DATA, GLOBAL_POSITION_INT_DATA,
    GPS_RAW_INT_DATA, HEARTBEAT_DATA, MISSION_ACK_DATA, MISSION_COUNT_DATA, MISSION_CURRENT_DATA,
    MISSION_ITEM_INT_DATA, MISSION_ITEM_REACHED_DATA, MISSION_REQUEST_INT_DATA, PARAM_VALUE_DATA,
    STATUSTEXT_DATA, SYS_STATUS_DATA,
};
use mavlink::{MavConnection, MavHeader};

use crate::geo::{from_e7, to_e7, LocalFrame};
use crate::telemetry::copter;

#[derive(Debug, Clone)]
pub struct SimConfig {
    /// Where the simulator listens, e.g. `udpin:127.0.0.1:14560`.
    pub address: String,
    pub home: (f64, f64),
    pub home_alt_msl: f64,
    pub speed_mps: f64,
    pub climb_mps: f64,
    /// 1.0 = real time; tests use 20–60 to fly whole missions in seconds.
    pub time_scale: f64,
    pub battery_pct: f64,
    /// Airborne seconds from 100 % to 0 %.
    pub endurance_s: f64,
    pub satellites: u8,
    pub params: Vec<(String, f32)>,
    /// Test fault: another component (e.g. 154, a gimbal) on the same system
    /// sends its own heartbeat, never armed.
    pub extra_component: Option<u8>,
    /// Test fault: refuse this many RTL requests (mode change or command).
    pub refuse_rtl: u32,
}

pub fn default_params() -> Vec<(String, f32)> {
    [
        ("FENCE_ENABLE", 1.0),
        ("FENCE_TYPE", 3.0), // altitude + circle; polygons are enforced by zamex-gcs
        ("FENCE_ACTION", 1.0),
        ("FENCE_ALT_MAX", 100.0),
        ("FENCE_RADIUS", 1500.0),
        ("BATT_FS_LOW_ACT", 2.0),
        ("BATT_LOW_PCT_SIM", 20.0),
        ("RTL_ALT", 1500.0),
    ]
    .iter()
    .map(|(k, v)| (k.to_string(), *v))
    .collect()
}

impl Default for SimConfig {
    fn default() -> Self {
        Self {
            address: "udpin:127.0.0.1:14560".into(),
            home: (-12.55, 27.85),
            home_alt_msl: 1300.0,
            speed_mps: 8.0,
            climb_mps: 3.0,
            time_scale: 1.0,
            battery_pct: 100.0,
            endurance_s: 1500.0,
            satellites: 14,
            params: default_params(),
            extra_component: None,
            refuse_rtl: 0,
        }
    }
}

/// What the simulated aircraft is doing; readable from tests.
#[derive(Debug, Clone, Default)]
pub struct SimState {
    pub armed: bool,
    pub mode: u32,
    pub lat: f64,
    pub lon: f64,
    pub alt: f64,
    pub battery_pct: f64,
    pub mission_len: usize,
    pub current: u16,
    pub reached: Vec<u16>,
    pub events: Vec<String>,
    pub sim_time_s: f64,
    pub max_range_m: f64,
    pub flights: u32,
}

pub struct SimHandle {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
    pub state: Arc<Mutex<SimState>>,
}

impl SimHandle {
    pub fn state(&self) -> SimState {
        self.state.lock().unwrap().clone()
    }

    pub fn stop(mut self) {
        self.shutdown();
    }

    fn shutdown(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
    }
}

impl Drop for SimHandle {
    fn drop(&mut self) {
        self.shutdown();
    }
}

pub fn spawn(cfg: SimConfig) -> io::Result<SimHandle> {
    let mut conn = mavlink::connect::<MavMessage>(&cfg.address)?;
    conn.set_allow_recv_any_version(true);
    let stop = Arc::new(AtomicBool::new(false));
    let state = Arc::new(Mutex::new(SimState::default()));
    let (stop2, state2) = (stop.clone(), state.clone());
    let thread = thread::spawn(move || {
        let mut sim = Sim::new(cfg, conn);
        sim.run(&stop2, &state2);
    });
    Ok(SimHandle { stop, thread: Some(thread), state })
}

struct Sim {
    cfg: SimConfig,
    conn: mavlink::Connection<MavMessage>,
    frame: LocalFrame,
    e: f64,
    n: f64,
    alt: f64,
    vel: (f64, f64, f64),
    speed: f64,
    armed: bool,
    mode: u32,
    battery: f64,
    mission: Vec<MISSION_ITEM_INT_DATA>,
    current: u16,
    started: bool,
    reached: Vec<u16>,
    upload: Option<(u16, Vec<MISSION_ITEM_INT_DATA>)>,
    outbox: Vec<MavMessage>,
    events: Vec<String>,
    time_s: f64,
    max_range: f64,
    flights: u32,
    refuse_rtl_left: u32,
}

const KNOWN_MODES: [u32; 10] = [
    copter::STABILIZE, copter::ALT_HOLD, copter::AUTO, copter::GUIDED, copter::LOITER,
    copter::RTL, copter::LAND, copter::POSHOLD, copter::BRAKE, copter::SMART_RTL,
];

impl Sim {
    fn new(cfg: SimConfig, conn: mavlink::Connection<MavMessage>) -> Self {
        let frame = LocalFrame::new(cfg.home.0, cfg.home.1);
        Self {
            frame,
            e: 0.0,
            n: 0.0,
            alt: 0.0,
            vel: (0.0, 0.0, 0.0),
            speed: cfg.speed_mps,
            armed: false,
            mode: copter::LOITER,
            battery: cfg.battery_pct,
            mission: Vec::new(),
            current: 0,
            started: false,
            reached: Vec::new(),
            upload: None,
            outbox: Vec::new(),
            events: Vec::new(),
            time_s: 0.0,
            max_range: 0.0,
            flights: 0,
            refuse_rtl_left: cfg.refuse_rtl,
            conn,
            cfg,
        }
    }

    fn param(&self, name: &str) -> Option<f32> {
        self.cfg.params.iter().find(|(k, _)| k == name).map(|(_, v)| *v)
    }

    fn text(&mut self, severity: MavSeverity, text: &str) {
        self.events.push(text.to_string());
        self.outbox.push(MavMessage::STATUSTEXT(STATUSTEXT_DATA { severity, text: text.into() }));
    }

    fn set_mode(&mut self, mode: u32) {
        if self.mode != mode {
            self.mode = mode;
            let msg = format!("Mode {}", copter::name(mode));
            self.text(MavSeverity::MAV_SEVERITY_INFO, &msg);
        }
    }

    fn run(&mut self, stop: &AtomicBool, state: &Mutex<SimState>) {
        let tick = Duration::from_millis(10);
        let scale = self.cfg.time_scale.max(1e-3);
        let hb_every = Duration::from_secs_f64((1.0 / scale).max(0.05));
        let tel_every = Duration::from_secs_f64((0.1 / scale).max(0.02));
        let mut last_hb = Instant::now() - Duration::from_secs(2);
        let mut last_tel = Instant::now() - Duration::from_secs(1);
        while !stop.load(Ordering::Relaxed) {
            while let Ok((_, msg)) = self.conn.try_recv() {
                self.handle(msg);
            }
            let dt = tick.as_secs_f64() * self.cfg.time_scale;
            self.step(dt);
            // Rates follow simulated time (1 Hz heartbeat, 10 Hz telemetry, as on
            // ArduPilot), so accelerated runs still show every state change.
            let mut extra_hb = false;
            if last_hb.elapsed() >= hb_every {
                self.outbox.push(self.heartbeat());
                last_hb = Instant::now();
                extra_hb = self.cfg.extra_component.is_some();
            }
            if last_tel.elapsed() >= tel_every {
                self.telemetry();
                last_tel = Instant::now();
            }
            let header = MavHeader { system_id: 1, component_id: 1, sequence: 0 };
            for m in std::mem::take(&mut self.outbox) {
                let _ = self.conn.send(&header, &m);
            }
            if let (true, Some(comp)) = (extra_hb, self.cfg.extra_component) {
                let gimbal = MavMessage::HEARTBEAT(HEARTBEAT_DATA {
                    custom_mode: 0,
                    mavtype: MavType::MAV_TYPE_GIMBAL,
                    autopilot: MavAutopilot::MAV_AUTOPILOT_INVALID,
                    base_mode: MavModeFlag::empty(),
                    system_status: MavState::MAV_STATE_STANDBY,
                    mavlink_version: 3,
                });
                let _ = self.conn.send(&MavHeader { system_id: 1, component_id: comp, sequence: 0 }, &gimbal);
            }
            {
                let (lat, lon) = self.frame.to_global(self.e, self.n);
                let mut s = state.lock().unwrap();
                *s = SimState {
                    armed: self.armed,
                    mode: self.mode,
                    lat,
                    lon,
                    alt: self.alt,
                    battery_pct: self.battery,
                    mission_len: self.mission.len(),
                    current: self.current,
                    reached: self.reached.clone(),
                    events: self.events.clone(),
                    sim_time_s: self.time_s,
                    max_range_m: self.max_range,
                    flights: self.flights,
                };
            }
            thread::sleep(tick);
        }
    }

    // ---- MAVLink in ----------------------------------------------------
    fn ack(&mut self, command: MavCmd, result: MavResult) {
        self.outbox.push(MavMessage::COMMAND_ACK(COMMAND_ACK_DATA { command, result }));
    }

    // Older autopilots and GCSs still use SET_MODE and MISSION_REQUEST.
    #[allow(deprecated)]
    fn handle(&mut self, msg: MavMessage) {
        match msg {
            MavMessage::COMMAND_LONG(c) => {
                let r = self.command(c.command, [c.param1, c.param2, c.param3, c.param4]);
                self.ack(c.command, r);
            }
            MavMessage::SET_MODE(m) => {
                if KNOWN_MODES.contains(&m.custom_mode) {
                    self.set_mode(m.custom_mode);
                }
            }
            MavMessage::PARAM_REQUEST_READ(p) => {
                let name = String::from_utf8_lossy(&p.param_id[..]).trim_end_matches('\0').to_string();
                let idx = if p.param_index >= 0 {
                    Some(p.param_index as usize)
                } else {
                    self.cfg.params.iter().position(|(k, _)| *k == name)
                };
                if let Some(i) = idx.filter(|i| *i < self.cfg.params.len()) {
                    let (k, v) = self.cfg.params[i].clone();
                    self.outbox.push(MavMessage::PARAM_VALUE(PARAM_VALUE_DATA {
                        param_value: v,
                        param_count: self.cfg.params.len() as u16,
                        param_index: i as u16,
                        param_id: k.as_str().into(),
                        param_type: MavParamType::MAV_PARAM_TYPE_REAL32,
                    }));
                }
            }
            MavMessage::MISSION_COUNT(c) => {
                if c.count == 0 {
                    self.mission.clear();
                    self.mission_ack(MavMissionResult::MAV_MISSION_ACCEPTED);
                } else {
                    self.upload = Some((c.count, Vec::new()));
                    self.request(0);
                }
            }
            MavMessage::MISSION_ITEM_INT(mut item) => {
                let Some((count, mut items)) = self.upload.take() else { return };
                if item.seq as usize != items.len() {
                    let next = items.len() as u16;
                    self.upload = Some((count, items));
                    self.request(next);
                    return;
                }
                if item.seq == 0 {
                    // Like ArduPilot: item 0 becomes the aircraft's own home.
                    let (lat, lon) = self.cfg.home;
                    item.x = to_e7(lat);
                    item.y = to_e7(lon);
                }
                items.push(item);
                if items.len() == count as usize {
                    self.mission = items;
                    self.current = 0;
                    self.started = false;
                    self.reached.clear();
                    self.mission_ack(MavMissionResult::MAV_MISSION_ACCEPTED);
                    self.text(MavSeverity::MAV_SEVERITY_INFO, &format!("Mission received: {count} items"));
                } else {
                    let next = items.len() as u16;
                    self.upload = Some((count, items));
                    self.request(next);
                }
            }
            MavMessage::MISSION_REQUEST_LIST(_) => {
                self.outbox.push(MavMessage::MISSION_COUNT(MISSION_COUNT_DATA {
                    count: self.mission.len() as u16,
                    target_system: 255,
                    target_component: 190,
                }));
            }
            MavMessage::MISSION_REQUEST_INT(MISSION_REQUEST_INT_DATA { seq, .. }) => self.send_item(seq),
            MavMessage::MISSION_REQUEST(r) => self.send_item(r.seq),
            MavMessage::MISSION_CLEAR_ALL(_) => {
                self.mission.clear();
                self.mission_ack(MavMissionResult::MAV_MISSION_ACCEPTED);
            }
            _ => {}
        }
    }

    fn request(&mut self, seq: u16) {
        self.outbox.push(MavMessage::MISSION_REQUEST_INT(MISSION_REQUEST_INT_DATA {
            seq,
            target_system: 255,
            target_component: 190,
        }));
    }

    fn mission_ack(&mut self, result: MavMissionResult) {
        self.outbox.push(MavMessage::MISSION_ACK(MISSION_ACK_DATA {
            target_system: 255,
            target_component: 190,
            mavtype: result,
        }));
    }

    fn send_item(&mut self, seq: u16) {
        if let Some(item) = self.mission.get(seq as usize) {
            let mut item = item.clone();
            item.target_system = 255;
            item.target_component = 190;
            self.outbox.push(MavMessage::MISSION_ITEM_INT(item));
        }
    }

    fn on_ground(&self) -> bool {
        self.alt < 0.3
    }

    fn command(&mut self, cmd: MavCmd, p: [f32; 4]) -> MavResult {
        match cmd {
            MavCmd::MAV_CMD_COMPONENT_ARM_DISARM => {
                if p[0] == 1.0 {
                    if self.armed {
                        return MavResult::MAV_RESULT_ACCEPTED;
                    }
                    let mode_ok = [copter::GUIDED, copter::LOITER, copter::STABILIZE, copter::ALT_HOLD, copter::POSHOLD]
                        .contains(&self.mode);
                    if !mode_ok {
                        self.text(MavSeverity::MAV_SEVERITY_CRITICAL, "Arm: Mode not armable");
                        return MavResult::MAV_RESULT_FAILED;
                    }
                    if self.cfg.satellites < 6 || self.battery < 10.0 {
                        self.text(MavSeverity::MAV_SEVERITY_CRITICAL, "PreArm: GPS or battery");
                        return MavResult::MAV_RESULT_FAILED;
                    }
                    self.armed = true;
                    self.flights += 1;
                    self.text(MavSeverity::MAV_SEVERITY_INFO, "Arming motors");
                    MavResult::MAV_RESULT_ACCEPTED
                } else {
                    if !self.on_ground() && p[1] != 21196.0 {
                        self.text(MavSeverity::MAV_SEVERITY_CRITICAL, "Disarm: not landed");
                        return MavResult::MAV_RESULT_FAILED;
                    }
                    self.disarm("Disarming motors");
                    MavResult::MAV_RESULT_ACCEPTED
                }
            }
            MavCmd::MAV_CMD_DO_SET_MODE | MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH
                if self.refuse_rtl_left > 0 && (cmd == MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH || p[1] as u32 == copter::RTL) =>
            {
                self.refuse_rtl_left -= 1;
                MavResult::MAV_RESULT_TEMPORARILY_REJECTED
            }
            MavCmd::MAV_CMD_DO_SET_MODE => {
                let mode = p[1] as u32;
                if !KNOWN_MODES.contains(&mode) {
                    return MavResult::MAV_RESULT_UNSUPPORTED;
                }
                if mode == copter::AUTO && self.mission.len() < 2 {
                    self.text(MavSeverity::MAV_SEVERITY_WARNING, "Mode change failed: no mission");
                    return MavResult::MAV_RESULT_FAILED;
                }
                self.set_mode(mode);
                MavResult::MAV_RESULT_ACCEPTED
            }
            MavCmd::MAV_CMD_MISSION_START => {
                if self.armed && self.mode == copter::AUTO && self.mission.len() > 1 {
                    self.started = true;
                    if self.current == 0 {
                        self.current = 1;
                    }
                    MavResult::MAV_RESULT_ACCEPTED
                } else {
                    MavResult::MAV_RESULT_FAILED
                }
            }
            MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH => {
                self.set_mode(copter::RTL);
                MavResult::MAV_RESULT_ACCEPTED
            }
            _ => MavResult::MAV_RESULT_UNSUPPORTED,
        }
    }

    fn disarm(&mut self, why: &str) {
        self.armed = false;
        self.started = false;
        self.vel = (0.0, 0.0, 0.0);
        self.text(MavSeverity::MAV_SEVERITY_INFO, why);
    }

    // ---- motion ----------------------------------------------------------
    /// Move toward (e, n, alt); returns true when there.
    fn fly_to(&mut self, te: f64, tn: f64, talt: f64, dt: f64) -> bool {
        let (de, dn) = (te - self.e, tn - self.n);
        let d = (de * de + dn * dn).sqrt();
        let step = self.speed * dt;
        let (ve, vn) = if d <= step || d < 1e-9 {
            self.e = te;
            self.n = tn;
            (0.0, 0.0)
        } else {
            self.e += de / d * step;
            self.n += dn / d * step;
            (de / d * self.speed, dn / d * self.speed)
        };
        let dz = talt - self.alt;
        let zstep = self.cfg.climb_mps * dt;
        let vz = if dz.abs() <= zstep {
            self.alt = talt;
            0.0
        } else {
            self.alt += dz.signum() * zstep;
            dz.signum() * self.cfg.climb_mps
        };
        self.vel = (vn, ve, vz);
        d <= step && dz.abs() <= zstep
    }

    fn descend(&mut self, dt: f64, rate: f64) {
        self.alt = (self.alt - rate * dt).max(0.0);
        self.vel = (0.0, 0.0, -rate);
        if self.alt <= 0.0 {
            self.disarm("Landed, disarming");
        }
    }

    fn item_reached(&mut self, seq: u16) {
        self.reached.push(seq);
        self.outbox.push(MavMessage::MISSION_ITEM_REACHED(MISSION_ITEM_REACHED_DATA { seq }));
        self.current = seq + 1;
    }

    fn rtl(&mut self, dt: f64) {
        let rtl_alt = self.param("RTL_ALT").unwrap_or(1500.0) as f64 / 100.0;
        let dist = (self.e * self.e + self.n * self.n).sqrt();
        if dist > 0.5 {
            if self.alt < rtl_alt - 0.2 {
                let (e, n) = (self.e, self.n);
                self.fly_to(e, n, rtl_alt, dt);
            } else {
                let alt = self.alt;
                self.fly_to(0.0, 0.0, alt, dt);
            }
        } else {
            self.descend(dt, 1.5);
        }
    }

    fn step(&mut self, dt: f64) {
        self.time_s += dt;
        if !self.armed {
            self.vel = (0.0, 0.0, 0.0);
            return;
        }
        self.battery = (self.battery - dt / self.cfg.endurance_s * 100.0).max(0.0);

        // Aircraft-side failsafes, as ArduPilot would apply them.
        if !copter::is_returning(self.mode) {
            let low = self.param("BATT_LOW_PCT_SIM").unwrap_or(20.0) as f64;
            if self.battery < low && self.param("BATT_FS_LOW_ACT").unwrap_or(0.0) > 0.0 {
                self.text(MavSeverity::MAV_SEVERITY_CRITICAL, "Battery failsafe");
                self.set_mode(copter::RTL);
            } else if self.param("FENCE_ENABLE") == Some(1.0) {
                let range = (self.e * self.e + self.n * self.n).sqrt();
                let radius = self.param("FENCE_RADIUS").unwrap_or(f32::MAX) as f64;
                let ceiling = self.param("FENCE_ALT_MAX").unwrap_or(f32::MAX) as f64;
                if range > radius || self.alt > ceiling {
                    self.text(MavSeverity::MAV_SEVERITY_CRITICAL, "Fence breach");
                    self.set_mode(copter::RTL);
                }
            }
        }

        match self.mode {
            copter::RTL | copter::SMART_RTL => self.rtl(dt),
            copter::LAND => self.descend(dt, 1.0),
            copter::AUTO if self.started || !self.on_ground() => self.auto(dt),
            _ => self.vel = (0.0, 0.0, 0.0), // GUIDED / LOITER / BRAKE: hold position
        }
        self.max_range = self.max_range.max((self.e * self.e + self.n * self.n).sqrt());
    }

    fn auto(&mut self, dt: f64) {
        let Some(item) = self.mission.get(self.current as usize).cloned() else {
            self.vel = (0.0, 0.0, 0.0); // mission finished without RTL/LAND: hover
            return;
        };
        let seq = item.seq;
        match item.command {
            MavCmd::MAV_CMD_NAV_TAKEOFF => {
                let (e, n) = (self.e, self.n);
                if self.fly_to(e, n, item.z as f64, dt) {
                    self.item_reached(seq);
                }
            }
            MavCmd::MAV_CMD_NAV_WAYPOINT => {
                let (te, tn) = self.frame.to_local(from_e7(item.x), from_e7(item.y));
                if self.fly_to(te, tn, item.z as f64, dt) {
                    self.item_reached(seq);
                }
            }
            MavCmd::MAV_CMD_DO_CHANGE_SPEED => {
                if item.param2 > 0.0 {
                    self.speed = item.param2 as f64;
                }
                self.current += 1;
            }
            MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH => self.rtl(dt), // stays in AUTO, like ArduCopter
            MavCmd::MAV_CMD_NAV_LAND => self.descend(dt, 1.0),
            _ => self.current += 1,
        }
    }

    // ---- MAVLink out -----------------------------------------------------
    fn heartbeat(&self) -> MavMessage {
        let mut base = MavModeFlag::MAV_MODE_FLAG_CUSTOM_MODE_ENABLED;
        if self.armed {
            base |= MavModeFlag::MAV_MODE_FLAG_SAFETY_ARMED;
        }
        MavMessage::HEARTBEAT(HEARTBEAT_DATA {
            custom_mode: self.mode,
            mavtype: MavType::MAV_TYPE_QUADROTOR,
            autopilot: MavAutopilot::MAV_AUTOPILOT_ARDUPILOTMEGA,
            base_mode: base,
            system_status: if self.armed { MavState::MAV_STATE_ACTIVE } else { MavState::MAV_STATE_STANDBY },
            mavlink_version: 3,
        })
    }

    fn telemetry(&mut self) {
        let (lat, lon) = self.frame.to_global(self.e, self.n);
        let (vn, ve, vz) = self.vel;
        let hdg = if vn.abs() + ve.abs() > 0.01 { (ve.atan2(vn).to_degrees() + 360.0) % 360.0 } else { 0.0 };
        let time_ms = (self.time_s * 1000.0) as u32;
        self.outbox.push(MavMessage::GLOBAL_POSITION_INT(GLOBAL_POSITION_INT_DATA {
            time_boot_ms: time_ms,
            lat: to_e7(lat),
            lon: to_e7(lon),
            alt: ((self.cfg.home_alt_msl + self.alt) * 1000.0) as i32,
            relative_alt: (self.alt * 1000.0) as i32,
            vx: (vn * 100.0) as i16,
            vy: (ve * 100.0) as i16,
            vz: (-vz * 100.0) as i16,
            hdg: (hdg * 100.0) as u16,
        }));
        self.outbox.push(MavMessage::SYS_STATUS(SYS_STATUS_DATA {
            onboard_control_sensors_present: MavSysStatusSensor::MAV_SYS_STATUS_PREARM_CHECK,
            onboard_control_sensors_enabled: MavSysStatusSensor::MAV_SYS_STATUS_PREARM_CHECK,
            onboard_control_sensors_health: if self.cfg.satellites >= 6 && self.battery >= 10.0 {
                MavSysStatusSensor::MAV_SYS_STATUS_PREARM_CHECK
            } else {
                MavSysStatusSensor::empty()
            },
            load: 0,
            voltage_battery: (13_200.0 + 3_600.0 * self.battery / 100.0) as u16,
            current_battery: -1,
            drop_rate_comm: 0,
            errors_comm: 0,
            errors_count1: 0,
            errors_count2: 0,
            errors_count3: 0,
            errors_count4: 0,
            battery_remaining: self.battery.round() as i8,
        }));
        self.outbox.push(MavMessage::GPS_RAW_INT(GPS_RAW_INT_DATA {
            time_usec: (self.time_s * 1e6) as u64,
            lat: to_e7(lat),
            lon: to_e7(lon),
            alt: ((self.cfg.home_alt_msl + self.alt) * 1000.0) as i32,
            eph: 80,
            epv: 120,
            vel: ((vn * vn + ve * ve).sqrt() * 100.0) as u16,
            cog: (hdg * 100.0) as u16,
            fix_type: GpsFixType::GPS_FIX_TYPE_3D_FIX,
            satellites_visible: self.cfg.satellites,
        }));
        self.outbox.push(MavMessage::MISSION_CURRENT(MISSION_CURRENT_DATA { seq: self.current }));
    }
}
