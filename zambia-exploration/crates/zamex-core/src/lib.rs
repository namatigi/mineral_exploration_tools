//! zamex-core: the performance- and safety-critical parts of the Zambia
//! mineral exploration toolkit.
//!
//! Why these parts are in Rust:
//! * Raster kernels (distance transforms, gradients, band ratios, connected
//!   components) loop over millions of cells. NumPy needs many temporary arrays
//!   for these or cannot vectorise them at all; Rust runs them in one parallel
//!   pass (rayon) without temporaries.
//! * Drone survey planning is geometry that ends up as flight commands. It must
//!   be correct and well tested, and the same code will run on the field laptop
//!   and in the stage-3 ground-control binary, with no Python runtime.
//!
//! Everything here is plain Rust with no Python dependency (`cargo test` covers
//! it). Rasters are passed as row-major slices plus `(height, width)`, so the
//! crate does not depend on any particular array library version.

pub mod edt;
pub mod gridding;
pub mod labels;
pub mod raster;
pub mod sampling;
pub mod survey;

use std::fmt;

/// Errors returned by zamex-core functions.
#[derive(Debug, Clone, PartialEq)]
pub enum Error {
    /// Input lengths do not match the stated raster shape.
    Shape(String),
    /// Input values are outside what the function can work with.
    Invalid(String),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Shape(m) => write!(f, "shape error: {m}"),
            Error::Invalid(m) => write!(f, "invalid input: {m}"),
        }
    }
}

impl std::error::Error for Error {}

pub(crate) fn check_len(len: usize, h: usize, w: usize) -> Result<(), Error> {
    if len != h * w {
        return Err(Error::Shape(format!(
            "buffer has {len} cells but shape is {h} x {w} = {}",
            h * w
        )));
    }
    Ok(())
}

pub(crate) fn check_cell_size(cell_size: f64) -> Result<(), Error> {
    if !(cell_size.is_finite() && cell_size > 0.0) {
        return Err(Error::Invalid(format!(
            "cell size must be a positive number, got {cell_size}"
        )));
    }
    Ok(())
}
