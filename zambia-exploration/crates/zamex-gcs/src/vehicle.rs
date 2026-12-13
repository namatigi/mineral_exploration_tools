//! MAVLink protocol exchanges with the autopilot: commands with acknowledgement
//! and retry, flight-mode changes, parameter reads, and the mission upload /
//! download protocol with read-back verification.

use std::thread;
use std::time::{Duration, Instant};

#[allow(deprecated)] // REQUEST_DATA_STREAM: legacy, still honoured by ArduPilot
use mavlink::dialects::common::{
    MavCmd, MavDataStream, MavFrame, MavMessage, MavMissionResult, MavResult, COMMAND_LONG_DATA,
    MISSION_ACK_DATA, MISSION_COUNT_DATA, MISSION_ITEM_INT_DATA, MISSION_REQUEST_INT_DATA,
    MISSION_REQUEST_LIST_DATA, PARAM_REQUEST_READ_DATA, REQUEST_DATA_STREAM_DATA,
};

use crate::geo::{from_e7, to_e7};
use crate::link::Link;
use crate::plan::{self, Plan};
use crate::telemetry::copter;
use crate::{Error, Result};

const ACK_TIMEOUT: Duration = Duration::from_millis(1500);
const RETRIES: u32 = 3;

/// Ask the autopilot to stream the telemetry this tool needs. ArduPilot sends
/// position, battery and GPS only when a ground station asks (or SRx_ params
/// are set). Both the modern and the legacy request are sent; answers are
/// not awaited.
#[allow(deprecated)]
pub fn request_streams(link: &Link) -> Result<()> {
    let (sys, comp) = link.target()?;
    // (message id, interval in microseconds)
    let wanted = [(33u32, 200_000.0f32), (1, 500_000.0), (24, 500_000.0), (42, 1_000_000.0)];
    for (id, us) in wanted {
        link.send(&MavMessage::COMMAND_LONG(COMMAND_LONG_DATA {
            param1: id as f32,
            param2: us,
            param3: 0.0,
            param4: 0.0,
            param5: 0.0,
            param6: 0.0,
            param7: 0.0,
            command: MavCmd::MAV_CMD_SET_MESSAGE_INTERVAL,
            target_system: sys,
            target_component: comp,
            confirmation: 0,
        }))?;
    }
    link.send(&MavMessage::REQUEST_DATA_STREAM(REQUEST_DATA_STREAM_DATA {
        req_message_rate: 4,
        target_system: sys,
        target_component: comp,
        req_stream_id: MavDataStream::MAV_DATA_STREAM_ALL,
        start_stop: 1,
    }))
}

pub fn command_long(link: &Link, command: MavCmd, params: [f32; 7]) -> Result<MavResult> {
    let (sys, comp) = link.target()?;
    for attempt in 0..RETRIES {
        link.drain();
        link.send(&MavMessage::COMMAND_LONG(COMMAND_LONG_DATA {
            param1: params[0],
            param2: params[1],
            param3: params[2],
            param4: params[3],
            param5: params[4],
            param6: params[5],
            param7: params[6],
            command,
            target_system: sys,
            target_component: comp,
            confirmation: attempt as u8,
        }))?;
        let ack = link.recv_match(ACK_TIMEOUT, |m| match m {
            MavMessage::COMMAND_ACK(a) if a.command == command && a.result != MavResult::MAV_RESULT_IN_PROGRESS => {
                Some(a.result)
            }
            _ => None,
        });
        match ack {
            Ok(r) => return Ok(r),
            Err(Error::Timeout(_)) => continue,
            Err(e) => return Err(e),
        }
    }
    Err(Error::Timeout(format!("no acknowledgement for {command:?} after {RETRIES} tries")))
}

fn require_accepted(what: &str, r: MavResult) -> Result<()> {
    if r == MavResult::MAV_RESULT_ACCEPTED {
        Ok(())
    } else {
        Err(Error::Rejected(format!("{what}: aircraft answered {r:?}")))
    }
}

fn wait_until(link: &Link, timeout: Duration, what: &str, cond: impl Fn(&crate::telemetry::Telemetry) -> bool) -> Result<()> {
    let start = Instant::now();
    while start.elapsed() < timeout {
        if cond(&link.snapshot()) {
            return Ok(());
        }
        thread::sleep(Duration::from_millis(50));
    }
    Err(Error::Timeout(format!("{what} not confirmed by heartbeat within {:.0} s", timeout.as_secs_f64())))
}

/// Change ArduCopter flight mode and wait until the heartbeat shows it.
pub fn set_mode(link: &Link, mode: u32) -> Result<()> {
    // param1 = MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, param2 = custom mode.
    let r = command_long(link, MavCmd::MAV_CMD_DO_SET_MODE, [1.0, mode as f32, 0.0, 0.0, 0.0, 0.0, 0.0])?;
    require_accepted(&format!("set mode {}", copter::name(mode)), r)?;
    wait_until(link, Duration::from_secs(5), &format!("mode {}", copter::name(mode)), |t| t.custom_mode == mode)
}

pub fn arm(link: &Link) -> Result<()> {
    let r = command_long(link, MavCmd::MAV_CMD_COMPONENT_ARM_DISARM, [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])?;
    require_accepted("arm", r)?;
    wait_until(link, Duration::from_secs(5), "arming", |t| t.armed)
}

/// Plain disarm. Never forced: the autopilot refuses it in the air, so this
/// can not stop the motors of a flying aircraft.
pub fn disarm(link: &Link) -> Result<()> {
    let r = command_long(link, MavCmd::MAV_CMD_COMPONENT_ARM_DISARM, [0.0; 7])?;
    require_accepted("disarm", r)?;
    wait_until(link, Duration::from_secs(5), "disarming", |t| !t.armed)
}

pub fn start_mission(link: &Link) -> Result<()> {
    let r = command_long(link, MavCmd::MAV_CMD_MISSION_START, [0.0; 7])?;
    require_accepted("start mission", r)
}

/// Return to launch: switch to RTL mode, falling back to the RTL command.
pub fn return_to_launch(link: &Link) -> Result<()> {
    match set_mode(link, copter::RTL) {
        Ok(()) => Ok(()),
        Err(first) => {
            let r = command_long(link, MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH, [0.0; 7])?;
            require_accepted("return to launch", r).map_err(|_| first)
        }
    }
}

pub fn read_param(link: &Link, name: &str) -> Result<f32> {
    let (sys, comp) = link.target()?;
    for _ in 0..RETRIES {
        link.drain();
        link.send(&MavMessage::PARAM_REQUEST_READ(PARAM_REQUEST_READ_DATA {
            param_index: -1,
            target_system: sys,
            target_component: comp,
            param_id: name.into(),
        }))?;
        let got = link.recv_match(ACK_TIMEOUT, |m| match m {
            MavMessage::PARAM_VALUE(p) => {
                let id = String::from_utf8_lossy(&p.param_id[..]).trim_end_matches('\0').to_string();
                (id == name).then_some(p.param_value)
            }
            _ => None,
        });
        if let Ok(v) = got {
            return Ok(v);
        }
    }
    Err(Error::Timeout(format!("parameter {name} not received (does this autopilot have it?)")))
}

fn to_cmd(c: u16) -> Result<MavCmd> {
    Ok(match c {
        plan::CMD_WAYPOINT => MavCmd::MAV_CMD_NAV_WAYPOINT,
        plan::CMD_RTL => MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH,
        plan::CMD_LAND => MavCmd::MAV_CMD_NAV_LAND,
        plan::CMD_TAKEOFF => MavCmd::MAV_CMD_NAV_TAKEOFF,
        plan::CMD_CHANGE_SPEED => MavCmd::MAV_CMD_DO_CHANGE_SPEED,
        plan::CMD_CAM_TRIGG_DIST => MavCmd::MAV_CMD_DO_SET_CAM_TRIGG_DIST,
        other => return Err(Error::Plan(format!("command {other} is not supported"))),
    })
}

fn to_frame(f: u8) -> Result<MavFrame> {
    Ok(match f {
        plan::FRAME_GLOBAL => MavFrame::MAV_FRAME_GLOBAL,
        plan::FRAME_RELATIVE_ALT => MavFrame::MAV_FRAME_GLOBAL_RELATIVE_ALT,
        plan::FRAME_TERRAIN_ALT => MavFrame::MAV_FRAME_GLOBAL_TERRAIN_ALT,
        other => return Err(Error::Plan(format!("frame {other} is not supported"))),
    })
}

/// Convert a checked plan into MISSION_ITEM_INT messages.
pub fn mission_items(plan: &Plan, target: (u8, u8)) -> Result<Vec<MISSION_ITEM_INT_DATA>> {
    plan.items
        .iter()
        .map(|it| {
            Ok(MISSION_ITEM_INT_DATA {
                param1: it.params[0],
                param2: it.params[1],
                param3: it.params[2],
                param4: it.params[3],
                x: to_e7(it.lat),
                y: to_e7(it.lon),
                z: it.alt,
                seq: it.seq,
                command: to_cmd(it.command)?,
                target_system: target.0,
                target_component: target.1,
                frame: to_frame(it.frame)?,
                current: u8::from(it.seq == 0),
                autocontinue: u8::from(it.autocontinue),
            })
        })
        .collect()
}

/// Upload a mission (MISSION_COUNT, answer each request, wait for the final ACK).
// Older autopilots answer with MISSION_REQUEST instead of MISSION_REQUEST_INT.
#[allow(deprecated)]
pub fn upload_mission(link: &Link, items: &[MISSION_ITEM_INT_DATA]) -> Result<()> {
    let (sys, comp) = link.target()?;
    // ArduPilot accepts a new mission in flight and would divert to it.
    let t = link.snapshot();
    if !matches!(t.heartbeat_age_s(), Some(a) if a < 3.0) {
        return Err(Error::Rejected("no fresh heartbeat from the aircraft; refusing to upload".into()));
    }
    if t.armed {
        return Err(Error::Rejected("aircraft is armed; refusing to change its mission (land and disarm first)".into()));
    }
    let count = u16::try_from(items.len()).map_err(|_| Error::Plan("too many items".into()))?;
    link.drain();
    let send_count = || {
        link.send(&MavMessage::MISSION_COUNT(MISSION_COUNT_DATA { count, target_system: sys, target_component: comp }))
    };
    send_count()?;
    let mut last_progress = Instant::now();
    let mut resends = 0;
    loop {
        let event = link.recv_match(Duration::from_millis(1500), |m| match m {
            MavMessage::MISSION_REQUEST_INT(r) => Some(Ok(r.seq)),
            MavMessage::MISSION_REQUEST(r) => Some(Ok(r.seq)),
            MavMessage::MISSION_ACK(a) => Some(Err(a.mavtype)),
            _ => None,
        });
        match event {
            Ok(Ok(seq)) => {
                let item = items
                    .get(seq as usize)
                    .ok_or_else(|| Error::Rejected(format!("aircraft asked for item {seq} of {count}")))?;
                link.send(&MavMessage::MISSION_ITEM_INT(item.clone()))?;
                last_progress = Instant::now();
            }
            Ok(Err(MavMissionResult::MAV_MISSION_ACCEPTED)) => return Ok(()),
            Ok(Err(r)) => return Err(Error::Rejected(format!("mission upload rejected: {r:?}"))),
            Err(Error::Timeout(_)) => {
                if last_progress.elapsed() > Duration::from_secs(10) || resends >= 5 {
                    return Err(Error::Timeout("mission upload stalled".into()));
                }
                resends += 1;
                send_count()?;
            }
            Err(e) => return Err(e),
        }
    }
}

/// Read the mission back from the aircraft.
pub fn download_mission(link: &Link) -> Result<Vec<MISSION_ITEM_INT_DATA>> {
    let (sys, comp) = link.target()?;
    let mut count = None;
    for _ in 0..RETRIES {
        link.drain();
        link.send(&MavMessage::MISSION_REQUEST_LIST(MISSION_REQUEST_LIST_DATA { target_system: sys, target_component: comp }))?;
        if let Ok(c) = link.recv_match(ACK_TIMEOUT, |m| match m {
            MavMessage::MISSION_COUNT(c) => Some(c.count),
            _ => None,
        }) {
            count = Some(c);
            break;
        }
    }
    let count = count.ok_or_else(|| Error::Timeout("aircraft did not report its mission".into()))?;
    let mut items = Vec::with_capacity(count as usize);
    for seq in 0..count {
        let mut got = None;
        for _ in 0..RETRIES {
            link.send(&MavMessage::MISSION_REQUEST_INT(MISSION_REQUEST_INT_DATA { seq, target_system: sys, target_component: comp }))?;
            if let Ok(item) = link.recv_match(ACK_TIMEOUT, |m| match m {
                MavMessage::MISSION_ITEM_INT(i) if i.seq == seq => Some(i.clone()),
                _ => None,
            }) {
                got = Some(item);
                break;
            }
        }
        items.push(got.ok_or_else(|| Error::Timeout(format!("mission item {seq} not received")))?);
    }
    link.send(&MavMessage::MISSION_ACK(MISSION_ACK_DATA {
        target_system: sys,
        target_component: comp,
        mavtype: MavMissionResult::MAV_MISSION_ACCEPTED,
    }))?;
    Ok(items)
}

/// Altitude reference of a frame; the `_INT` variants mean the same thing.
#[allow(deprecated)]
fn altitude_reference(f: MavFrame) -> u32 {
    match f {
        MavFrame::MAV_FRAME_GLOBAL | MavFrame::MAV_FRAME_GLOBAL_INT => 0,
        MavFrame::MAV_FRAME_GLOBAL_RELATIVE_ALT | MavFrame::MAV_FRAME_GLOBAL_RELATIVE_ALT_INT => 3,
        MavFrame::MAV_FRAME_GLOBAL_TERRAIN_ALT | MavFrame::MAV_FRAME_GLOBAL_TERRAIN_ALT_INT => 10,
        other => 1000 + other as u32,
    }
}

/// Does the aircraft's copy of an item mean the same as what we sent?
fn same_item(a: &MISSION_ITEM_INT_DATA, b: &MISSION_ITEM_INT_DATA) -> bool {
    if a.command != b.command {
        return false;
    }
    let alt = (a.z - b.z).abs() < 0.05 && altitude_reference(a.frame) == altitude_reference(b.frame);
    let pos = (a.x - b.x).abs() <= 1 && (a.y - b.y).abs() <= 1;
    match a.command {
        MavCmd::MAV_CMD_NAV_WAYPOINT => pos && alt && (a.param1 - b.param1).abs() < 0.01,
        MavCmd::MAV_CMD_NAV_LAND => a.x == 0 && a.y == 0 || pos,
        // Copter takes off where it is; only the target altitude matters.
        MavCmd::MAV_CMD_NAV_TAKEOFF => alt,
        MavCmd::MAV_CMD_NAV_RETURN_TO_LAUNCH => true,
        _ => (a.param1 - b.param1).abs() < 0.01 && (a.param2 - b.param2).abs() < 0.01,
    }
}

/// Compare what we sent with what the aircraft holds. Item 0 (home) is
/// skipped because ArduPilot replaces it with its own home position.
pub fn verify_mission(sent: &[MISSION_ITEM_INT_DATA], onboard: &[MISSION_ITEM_INT_DATA]) -> Result<()> {
    if sent.len() != onboard.len() {
        return Err(Error::Verify(format!("aircraft holds {} items, {} were sent", onboard.len(), sent.len())));
    }
    for (a, b) in sent.iter().zip(onboard).skip(1) {
        if !same_item(a, b) {
            return Err(Error::Verify(format!(
                "item {} differs on the aircraft: sent {:?} at ({:.7}, {:.7}, {} m), read back {:?} at ({:.7}, {:.7}, {} m)",
                a.seq, a.command, from_e7(a.x), from_e7(a.y), a.z, b.command, from_e7(b.x), from_e7(b.y), b.z
            )));
        }
    }
    Ok(())
}
