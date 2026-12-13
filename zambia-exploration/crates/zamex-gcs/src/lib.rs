//! zamex-gcs: a small, safety-first ground-control station for zamex drone
//! surveys over MAVLink (ArduPilot Copter).
//!
//! Workflow: `check` a plan offline → `upload` it and read it back → `fly`:
//! preflight checks, typed confirmation, arm, AUTO, live monitoring with
//! automatic return-to-launch on low battery or geofence breach, and a CSV
//! flight log for the data hub.
//!
//! Safety layers, from the aircraft outwards:
//! 1. The autopilot's own failsafes and fence (circle + altitude), which
//!    preflight requires to be enabled and to cover the plan.
//! 2. Plan checks before upload: allowed commands, altitude ceiling, range
//!    from launch, battery distance, polygon geofence.
//! 3. Read-back verification of the uploaded mission.
//! 4. Live monitoring here: battery and polygon-fence RTL, operator commands
//!    (`rtl`, `land`, `loiter`) at any time.
//! 5. The pilot's RC transmitter, which always overrides this software.

pub mod flight;
pub mod geo;
pub mod link;
pub mod plan;
pub mod preflight;
pub mod sim;
pub mod telemetry;
pub mod vehicle;

use std::fmt;

#[derive(Debug)]
pub enum Error {
    Link(String),
    Timeout(String),
    Rejected(String),
    Verify(String),
    Plan(String),
    Io(String),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Link(m) => write!(f, "link: {m}"),
            Error::Timeout(m) => write!(f, "timeout: {m}"),
            Error::Rejected(m) => write!(f, "rejected: {m}"),
            Error::Verify(m) => write!(f, "verification failed: {m}"),
            Error::Plan(m) => write!(f, "plan: {m}"),
            Error::Io(m) => write!(f, "file: {m}"),
        }
    }
}

impl std::error::Error for Error {}

impl From<plan::PlanError> for Error {
    fn from(e: plan::PlanError) -> Self {
        Error::Plan(e.0)
    }
}

pub type Result<T> = std::result::Result<T, Error>;
