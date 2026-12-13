//! The MAVLink link to one aircraft.
//!
//! A background thread receives every message: it updates the shared
//! [`Telemetry`], writes the flight log, and forwards messages to a bounded
//! queue that protocol exchanges (mission upload, commands) read from. A second
//! thread sends a GCS heartbeat once a second, which ArduPilot needs for its
//! GCS-loss failsafe.

use std::path::Path;
use std::io;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::{sync_channel, Receiver, RecvTimeoutError, SyncSender, TrySendError};
use std::sync::{Arc, Mutex, RwLock};
use std::thread;
use std::time::{Duration, Instant};

use mavlink::dialects::common::{
    MavAutopilot, MavMessage, MavModeFlag, MavState, MavType, HEARTBEAT_DATA,
};
use mavlink::error::MessageReadError;
use mavlink::{MavConnection, MavHeader};

use crate::telemetry::{FlightLog, Telemetry};
use crate::{Error, Result};

pub const GCS_SYSTEM_ID: u32 = 255;
pub const GCS_COMPONENT_ID: u8 = 190; // MAV_COMP_ID_MISSIONPLANNER

type Conn = mavlink::Connection<MavMessage>;
/// The current connection; replaced when a TCP or serial link is reopened.
type Shared = Arc<RwLock<Arc<Conn>>>;

fn open(address: &str) -> Result<Conn> {
    let mut conn =
        mavlink::connect::<MavMessage>(address).map_err(|e| Error::Link(format!("cannot open {address}: {e}")))?;
    // Accept MAVLink 1 and 2: radios and autopilots may start in either.
    conn.set_allow_recv_any_version(true);
    Ok(conn)
}

pub struct Link {
    address: String,
    conn: Shared,
    reconnects: Arc<AtomicU64>,
    rx: Mutex<Receiver<(MavHeader, MavMessage)>>,
    pub telemetry: Arc<Mutex<Telemetry>>,
    log: Arc<Mutex<Option<FlightLog>>>,
    target: Arc<Mutex<Option<(u8, u8)>>>,
    stop: Arc<AtomicBool>,
}

/// The stream is gone (peer closed, cable unplugged, connection reset): reopen it.
fn link_lost(e: &MessageReadError) -> bool {
    matches!(e, MessageReadError::Io(e) if matches!(
        e.kind(),
        io::ErrorKind::UnexpectedEof
            | io::ErrorKind::BrokenPipe
            | io::ErrorKind::NotConnected
            | io::ErrorKind::ConnectionReset
            | io::ErrorKind::ConnectionAborted
    ))
}

fn is_vehicle_heartbeat(h: &HEARTBEAT_DATA) -> bool {
    h.mavtype != MavType::MAV_TYPE_GCS && h.autopilot != MavAutopilot::MAV_AUTOPILOT_INVALID
}

impl Link {
    /// Open a link, e.g. `udpin:0.0.0.0:14550`, `tcpout:127.0.0.1:5760`,
    /// `serial:/dev/ttyUSB0:57600`.
    pub fn connect(address: &str) -> Result<Link> {
        let conn: Shared = Arc::new(RwLock::new(Arc::new(open(address)?)));
        let (tx, rx) = sync_channel::<(MavHeader, MavMessage)>(2048);
        let link = Link {
            address: address.to_string(),
            conn,
            reconnects: Arc::new(AtomicU64::new(0)),
            rx: Mutex::new(rx),
            telemetry: Arc::new(Mutex::new(Telemetry::default())),
            log: Arc::new(Mutex::new(None)),
            target: Arc::new(Mutex::new(None)),
            stop: Arc::new(AtomicBool::new(false)),
        };
        link.spawn_receiver(tx);
        link.spawn_heartbeat();
        Ok(link)
    }

    fn spawn_receiver(&self, tx: SyncSender<(MavHeader, MavMessage)>) {
        let (conn, tel, log, target, stop) =
            (self.conn.clone(), self.telemetry.clone(), self.log.clone(), self.target.clone(), self.stop.clone());
        let (address, reconnects) = (self.address.clone(), self.reconnects.clone());
        thread::spawn(move || {
            let mut eofs = 0u32;
            // Serial ports are polled: the library's blocking recv() retries a
            // broken serial port forever and would never report the error.
            let polled = address.starts_with("serial:");
            while !stop.load(Ordering::Relaxed) {
                let current = conn.read().unwrap().clone();
                let received = if polled { current.try_recv() } else { current.recv() };
                let (header, msg) = match received {
                    Ok(m) => {
                        eofs = 0;
                        m
                    }
                    // The other end closed the stream (autopilot reboot, TCP bridge
                    // drop-out, USB unplugged): reopen it, retrying every 0.5 s.
                    Err(e) if link_lost(&e) => {
                        eofs += 1;
                        if eofs >= 3 {
                            thread::sleep(Duration::from_millis(500));
                            if let Ok(fresh) = open(&address) {
                                *conn.write().unwrap() = Arc::new(fresh);
                                reconnects.fetch_add(1, Ordering::Relaxed);
                                eofs = 0;
                            }
                        } else {
                            thread::sleep(Duration::from_millis(5));
                        }
                        continue;
                    }
                    Err(_) => {
                        thread::sleep(Duration::from_millis(if polled { 2 } else { 5 }));
                        continue;
                    }
                };
                // Lock on to the first autopilot that sends a heartbeat; ignore other GCSs.
                let mut tgt = target.lock().unwrap();
                if tgt.is_none() {
                    if let MavMessage::HEARTBEAT(h) = &msg {
                        if is_vehicle_heartbeat(h) {
                            *tgt = Some((header.system_id as u8, header.component_id));
                        }
                    }
                }
                // System AND component must match: a gimbal, camera or Remote ID
                // module on the same aircraft sends its own (never armed) heartbeat.
                let from_target =
                    matches!(*tgt, Some((s, c)) if s as u32 == header.system_id && c == header.component_id);
                drop(tgt);
                if !from_target {
                    continue;
                }
                let position = tel.lock().unwrap().update(&msg);
                if position {
                    if let Some(l) = log.lock().unwrap().as_mut() {
                        let _ = l.write(&tel.lock().unwrap());
                    }
                }
                match tx.try_send((header, msg)) {
                    Ok(()) | Err(TrySendError::Full(_)) => {}
                    Err(TrySendError::Disconnected(_)) => break,
                }
            }
        });
    }

    fn spawn_heartbeat(&self) {
        let (conn, stop) = (self.conn.clone(), self.stop.clone());
        thread::spawn(move || {
            let hb = MavMessage::HEARTBEAT(HEARTBEAT_DATA {
                custom_mode: 0,
                mavtype: MavType::MAV_TYPE_GCS,
                autopilot: MavAutopilot::MAV_AUTOPILOT_INVALID,
                base_mode: MavModeFlag::empty(),
                system_status: MavState::MAV_STATE_ACTIVE,
                mavlink_version: 3,
            });
            while !stop.load(Ordering::Relaxed) {
                let current = conn.read().unwrap().clone();
                let _ = current.send(&gcs_header(), &hb);
                thread::sleep(Duration::from_millis(1000));
            }
        });
    }

    pub fn send(&self, msg: &MavMessage) -> Result<()> {
        let current = self.conn.read().unwrap().clone();
        current.send(&gcs_header(), msg).map(|_| ()).map_err(|e| Error::Link(format!("send failed: {e}")))
    }

    /// How many times the link has been reopened after the other end closed it.
    pub fn reconnects(&self) -> u64 {
        self.reconnects.load(Ordering::Relaxed)
    }

    /// Wait for the autopilot's heartbeat; returns its (system, component) ids.
    pub fn wait_heartbeat(&self, timeout: Duration) -> Result<(u8, u8)> {
        let start = Instant::now();
        while start.elapsed() < timeout {
            if let Some(t) = *self.target.lock().unwrap() {
                return Ok(t);
            }
            thread::sleep(Duration::from_millis(20));
        }
        Err(Error::Timeout(format!("no autopilot heartbeat within {:.0} s", timeout.as_secs_f64())))
    }

    pub fn target(&self) -> Result<(u8, u8)> {
        self.target.lock().unwrap().ok_or_else(|| Error::Link("no autopilot connected yet".into()))
    }

    pub fn snapshot(&self) -> Telemetry {
        self.telemetry.lock().unwrap().clone()
    }

    /// Throw away queued messages before starting a new exchange.
    pub fn drain(&self) {
        let rx = self.rx.lock().unwrap();
        while rx.try_recv().is_ok() {}
    }

    /// Wait until `pick` returns Some for an incoming message.
    pub fn recv_match<T>(&self, timeout: Duration, mut pick: impl FnMut(&MavMessage) -> Option<T>) -> Result<T> {
        let deadline = Instant::now() + timeout;
        let rx = self.rx.lock().unwrap();
        loop {
            let left = deadline.saturating_duration_since(Instant::now());
            if left.is_zero() {
                return Err(Error::Timeout("no reply from the aircraft".into()));
            }
            match rx.recv_timeout(left) {
                Ok((_, msg)) => {
                    if let Some(v) = pick(&msg) {
                        return Ok(v);
                    }
                }
                Err(RecvTimeoutError::Timeout) => return Err(Error::Timeout("no reply from the aircraft".into())),
                Err(RecvTimeoutError::Disconnected) => return Err(Error::Link("link closed".into())),
            }
        }
    }

    /// Start writing a CSV row for every position report.
    pub fn start_log(&self, path: &Path) -> Result<()> {
        let log = FlightLog::create(path).map_err(|e| Error::Io(format!("cannot create {}: {e}", path.display())))?;
        *self.log.lock().unwrap() = Some(log);
        Ok(())
    }

    /// Stop logging; returns the number of rows written.
    pub fn stop_log(&self) -> u64 {
        match self.log.lock().unwrap().take() {
            Some(mut l) => {
                let _ = l.flush();
                l.rows()
            }
            None => 0,
        }
    }
}

impl Drop for Link {
    fn drop(&mut self) {
        self.stop_log();
        self.stop.store(true, Ordering::Relaxed);
    }
}

fn gcs_header() -> MavHeader {
    MavHeader { system_id: GCS_SYSTEM_ID, component_id: GCS_COMPONENT_ID, sequence: 0 }
}
