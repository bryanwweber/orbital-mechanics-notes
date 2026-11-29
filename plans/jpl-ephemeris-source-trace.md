# How SatKit and Skyfield compute JPL ephemerides

This traces the geometric state and osculating-element paths used in PR 65 at
SatKit 0.24.3 (981dac5), Skyfield 1.55 (8e8eb20), and jplephem 2.24
(3deb9c9). The same paths apply to DE440 and DE442. The planetary rows use
NAIF IDs 1–9 relative to the Sun (10), including the Earth–Moon barycenter
for the Earth row. The lunar row uses the Moon (301) relative to Earth (399).

## Direct DE440 and DE442 state comparison

For the bitwise-identical coefficient study, SatKit reads the native DE
binary and Skyfield reads a type-2 SPK reconstructed from those exact
coefficient doubles. The algorithms below apply unchanged. The
coefficient layout changes from planetary blocks within a single
native record to separate SPK segments. The lunar SPK segment copies
the Earth-relative series directly, so Skyfield can evaluate that
segment without the published SPK's EMB chain. Both paths stop at
ICRF position and velocity. [Direct state comparison](ephemeris-comparison/README.md)

## Independent DE440 element rerun

The revised comparison uses each package's reader, time constructors,
and element solver end to end, with native ICRF axes. The calendar pass
constructs epochs separately. The prescribed-TDB pass derives the
same half-integer JD directly from the date labels. SatKit sends its own
SI states to `kepler.from_pv`. Skyfield sends its own `.at()` result
to `osculating_elements_of` with its default ICRF frame. The
package-specific routines below remain the basis for the two paths.
References to a shared TDB exported by SatKit or a shared Skyfield
ecliptic rotation describe PR 65's original workflow.
[Independent numerical report](de440-de442-comparison.md)

## SatKit

1. **Python entry and time.** The Python methods are PyO3 bindings.
   `from_datetime` converts a Python datetime to a Rust `Instant`. The PR
   constructs its pre-1972 epochs as TT midnight plus 42.184 seconds and
   uses UTC midnight thereafter. It exports those epochs as scalar TDB
   Julian dates and then calls `time.from_jd(jd, TDB)`. That binding passes
   the double to Rust, which subtracts 2400000.5, rounds the resulting
   modified Julian date to integer microseconds, and subtracts TT−TAI and
   the rounded TDB−TT correction. SatKit stores TAI microseconds. For
   interpolation it reconstructs the TT day and fraction separately and
   adds the unrounded TDB−TT correction to the fraction. The correction is
   0.001657 s × sin(628.3076 T + 6.2401), where T is Julian centuries
   since J2000. The scalar JD spacing is about 40.2 µs over this grid.
   The independent rounding on the return trip can shift the effective
   interpolation epoch by roughly a microsecond relative to Skyfield.
   [Python time binding](https://github.com/ssmichael1/satkit/blob/v0.24.3/python/src/pyinstant.rs#L498)
   · [Rust time conversion](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/time/instant.rs#L559)
   · [Split TDB](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/time/instant.rs#L744)
2. **File and dispatch.** The first `consts` or state call loads the
   singleton. An explicit `SATKIT_JPLEPHEM_FILE` selects the JPL
   little-endian native binary. The parser validates the title, reads the
   epoch bounds, step, Earth/Moon mass ratio and coefficient pointers,
   derives record size, reads the constants, and copies the coefficient
   records into a column-major matrix with one column per record. The
   Python state binding maps the body enum to Rust and iterates through
   the times with the GIL released, returning two N×3 NumPy arrays.
   Each state is evaluated in Rust using binary64 arithmetic.
   [Python state binding](https://github.com/ssmichael1/satkit/blob/v0.24.3/python/src/pyjplephem.rs)
   · [Array binding](https://github.com/ssmichael1/satkit/blob/v0.24.3/python/src/pyutils.rs#L379)
   · [File resolution and parser](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/jplephem.rs#L215)
3. **Interpolation.** Rust finds the enclosing 32-day record, computes
   days into that record from the split TDB, finds the body's subinterval,
   and maps it to `s ∈ [−1, 1]`. It clamps the file endpoint to the last
   record and subinterval. For each degree it constructs the Chebyshev
   basis using `T₀ = 1`, `T₁ = s`, and
   `Tⱼ = 2s Tⱼ₋₁ − Tⱼ₋₂`; it differentiates the recurrence with
   `T′₀ = 0`, `T′₁ = 1` and
   `T′ⱼ = 2 Tⱼ₋₁ + 2s T′ⱼ₋₁ − T′ⱼ₋₂`.
   The recurrences use explicit fused multiply-add. For each axis it
   sums position and derivative terms in ascending coefficient order.
   Multiplying position by 1000 and the derivative by
   `2000 × nsub / (record_days × 86400)` yields meters and meters per
   second. The position-only API uses the same position recurrence.
   [Record selection](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/jplephem.rs#L364)
   · [State recurrence](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/jplephem.rs#L738)
4. **Origins.** The PR subtracts the Sun's barycentric state from the
   planetary barycenters in meters and meters per second before converting
   to kilometers and kilometers per second. `geocentric_state(Moon)`
   returns the native Earth-relative lunar series directly. The general
   geocentric branch subtracts EMB and adds the native lunar state divided
   by `1 + EMRAT`.
   [Origin handling](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/jplephem.rs#L774)
5. **Elements.** The PR rotates both input vectors with Skyfield's common
   matrix and passes SI values and the shared PCK GM sum to the binding.
   Rust computes angular momentum `h = r × v`, the eccentricity vector
   `[(v² − μ/|r|)r − (r·v)v]/μ`, and specific energy
   `ξ = v²/2 − μ/|r|`. It derives `a = −μ/(2ξ)` and
   `i = atan2(|ẑ × h|, h_z)`; periapsis and apoapsis are `a(1 ∓ e)`.
   The period is `2π/n` with `n = √(μ/a³)`. The solver checks for
   nonfinite or degenerate inputs and handles circular and equatorial
   cases when computing the remaining angles. The PR converts outputs to
   km, days and degrees before aggregation.
   [Python element binding](https://github.com/ssmichael1/satkit/blob/v0.24.3/python/src/pykepler.rs#L258)
   · [Rust solver](https://github.com/ssmichael1/satkit/blob/v0.24.3/src/kepler.rs#L474)

## Skyfield

1. **File and dispatch.** `load_file()` recognizes the BSP suffix and
   constructs `SpiceKernel`, which opens the DAF through jplephem.
   jplephem parses the binary header with Python `struct`, uses the
   declared byte order, follows the linked summary records, and maps the
   coefficient doubles with `mmap` and NumPy. The type-2 descriptor
   records center, target, frame and data addresses. Its final four
   words give initial epoch, interval length, record size and record
   count. The type-2 array reshapes each record into three coefficient
   vectors and drops the stored midpoint and radius. Uniform timing
   comes from the descriptor at the end of the array.
   [Skyfield loader](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/iokit.py#L399)
   · [SPK wrappers](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/jpllib.py)
   · [DAF parser](https://github.com/brandon-rhodes/python-jplephem/blob/2.24/jplephem/daf.py)
   · [Coefficient layout](https://github.com/brandon-rhodes/python-jplephem/blob/2.24/jplephem/spk.py#L169)
2. **Time.** `Timescale.tdb_jd()` splits each input JD into whole and
   fractional days, then caches the original TDB fraction for
   interpolation. It computes a TT fraction with the seven-term USNO
   Circular 179 approximation for time properties that need TT. That
   conversion has no effect on the cached SPK time argument here.
   jplephem subtracts J2000 and the segment start in seconds, applies
   separate `divmod` operations to the whole and fractional parts, then
   combines their offsets and indices. At the final endpoint it uses the
   last record plus the full interval offset.
   [Time constructor](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/timelib.py#L346)
   · [TDB−TT series](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/timelib.py#L1050)
   · [Interval selection](https://github.com/brandon-rhodes/python-jplephem/blob/2.24/jplephem/spk.py#L202)
3. **Interpolation.** jplephem normalizes the offset to `s` and uses
   backward Clenshaw recurrence on arrays of epochs, with the
   coefficients in descending degree order. It saves recurrence
   intermediates to differentiate the same polynomial. The derivative
   is scaled by `2 / interval_seconds` and seconds per day, giving
   km/day. Skyfield converts each segment to AU and AU/day before
   composing vectors. The public `.xyz.km` and `.velocity.km_per_s`
   convert the sum back to the script's units using
   `AU_KM = 149597870.700`. The SPK algorithms are Python and NumPy;
   compiled CPython/NumPy operations supply the low-level arithmetic and
   memory access. This path calls no CSPICE interpolator.
   [Clenshaw and derivative](https://github.com/brandon-rhodes/python-jplephem/blob/2.24/jplephem/spk.py#L233)
   · [Type-2 state](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/jpllib.py#L222)
   · [Units](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/units.py)
4. **Origins.** `SpiceKernel.__getitem__()` builds an SSB-to-target chain
   by walking segment centers. Subtracting vector functions reverses
   and negates the center chain before appending the target chain.
   `.at()` sums these vectors in order and wraps the result as a
   geometric position. For the Moon this means
   `−(3→399) − (0→3) + (0→3) + (3→301)` in AU. The two EMB terms
   cancel algebraically and can leave floating-point residuals.
   A direct geocentric SPK evaluation instead differences `3→301`
   and `3→399` in native km and km/day. No light-time, aberration, or
   deflection corrections are used.
   [Segment chain](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/jpllib.py#L165)
   · [Reversal and summation](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/vectorlib.py#L57)
5. **Elements.** The PR calls `OsculatingElements` directly with its
   rotated km and km/s vectors and shared GM sum. Skyfield computes
   angular momentum and the same algebraic eccentricity vector as
   SatKit using vectorized norms and dots. From `p = |h|²/μ` it
   obtains `a = p/(1 − e²)` and periapsis and apoapsis
   `p(1 ∓ e)/(1 − e²)`. Inclination is the angle between `h` and
   the pole using the stable half-angle form, and the period in days
   uses `2π√(a³/μ_day)`. Skyfield's distance and velocity wrappers
   accept the quantities supplied by the PR and the angle wrapper
   exposes degrees.
   [Element solver](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/elementslib.py)
   · [Vector norms and angles](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/functions.py#L50)

## Shared rotation and aggregation

The script uses Skyfield for the true ecliptic and equinox of date.
`build_ecliptic_matrix()` left-multiplies the bias/precession/nutation
matrix by an x rotation through minus the true obliquity. Skyfield
computes `M = N P B` from ICRS frame bias, TDB-based four-angle
Capitaine precession, and TT-based IAU 2000A nutation. NumPy evaluates
the polynomial fundamental arguments, combines the luni-solar and
planetary coefficient series, and builds the nutation matrix from
mean obliquity and the resulting longitude and obliquity offsets. The script applies this same matrix to both
positions and velocities as a rotation of vector components at each
epoch, without an angular-rate term. Both element solvers see the same
PCK-sourced `μ_target + μ_center`. NumPy averages the six daily
elements, and the circular speed is `√(μ/mean(a))`.
[Frame construction](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/framelib.py#L148)
· [Time-dependent matrices](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/timelib.py#L749)
· [Nutation](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/nutationlib.py)
· [Precession](https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/precessionlib.py)
· [PR comparison script](compare-jpl-ephemerides.py)
