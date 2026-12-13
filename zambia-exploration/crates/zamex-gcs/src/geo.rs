//! Small geodesy helpers: a local east/north frame around the launch point.
//!
//! Survey sorties span at most a few kilometres, where an equirectangular
//! tangent plane is accurate to well under a metre, which is plenty for range,
//! geofence and battery checks.

pub const EARTH_RADIUS_M: f64 = 6_371_008.8;

/// East/north metres relative to an origin (lat0, lon0) in degrees.
#[derive(Debug, Clone, Copy)]
pub struct LocalFrame {
    lat0: f64,
    lon0: f64,
    cos_lat0: f64,
}

impl LocalFrame {
    pub fn new(lat0: f64, lon0: f64) -> Self {
        Self { lat0, lon0, cos_lat0: lat0.to_radians().cos() }
    }

    /// (east_m, north_m) of a point.
    pub fn to_local(&self, lat: f64, lon: f64) -> (f64, f64) {
        let east = (lon - self.lon0).to_radians() * EARTH_RADIUS_M * self.cos_lat0;
        let north = (lat - self.lat0).to_radians() * EARTH_RADIUS_M;
        (east, north)
    }

    /// (lat, lon) of a local offset.
    pub fn to_global(&self, east: f64, north: f64) -> (f64, f64) {
        let lat = self.lat0 + (north / EARTH_RADIUS_M).to_degrees();
        let lon = self.lon0 + (east / (EARTH_RADIUS_M * self.cos_lat0)).to_degrees();
        (lat, lon)
    }
}

/// Great-circle distance in metres.
pub fn haversine_m(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> f64 {
    let (p1, p2) = (lat1.to_radians(), lat2.to_radians());
    let dp = p2 - p1;
    let dl = (lon2 - lon1).to_radians();
    let a = (dp / 2.0).sin().powi(2) + p1.cos() * p2.cos() * (dl / 2.0).sin().powi(2);
    2.0 * EARTH_RADIUS_M * a.sqrt().asin()
}

/// Degrees → MAVLink integer degrees x 1e7.
pub fn to_e7(deg: f64) -> i32 {
    (deg * 1e7).round() as i32
}

pub fn from_e7(v: i32) -> f64 {
    v as f64 / 1e7
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn local_frame_round_trip_and_matches_haversine() {
        let f = LocalFrame::new(-12.55, 27.85);
        let (lat, lon) = f.to_global(800.0, -600.0);
        let (e, n) = f.to_local(lat, lon);
        assert!((e - 800.0).abs() < 1e-6 && (n + 600.0).abs() < 1e-6);
        let d = haversine_m(-12.55, 27.85, lat, lon);
        assert!((d - 1000.0).abs() < 0.5, "{d}");
    }

    #[test]
    fn e7_round_trip() {
        assert_eq!(to_e7(-12.5512345), -125_512_345);
        assert!((from_e7(to_e7(27.8512345)) - 27.8512345).abs() < 1e-9);
    }
}
