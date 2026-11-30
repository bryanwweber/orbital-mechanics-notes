# Direct state comparison with identical JPL coefficients

This is the Cartesian state comparison for PR 65. SatKit 0.24.3 and
Skyfield 1.55 ran in separate processes on 109,601 daily samples from
1849-12-26 through 2150-01-22 for each of DE440 and DE442. Every
comparison is within one JPL model.
See the [investigation summary](investigation-summary.md) for how the
comparison evolved from the original orbital-element runs.

## Results

The maximum Euclidean residuals across all ten targets are below.
Mercury sets all four position and velocity maxima.

| Model | Epoch input | Max position difference (m) | Max velocity difference (m/s) |
| --- | --- | ---: | ---: |
| DE440 | Calendar | 3.071434 | 3.264419 × 10⁻⁶ |
| DE442 | Calendar | 3.071432 | 3.264423 × 10⁻⁶ |
| DE440 | Prescribed TDB midnight | 0.029471 | 3.132654 × 10⁻⁸ |
| DE442 | Prescribed TDB midnight | 0.029465 | 3.132814 × 10⁻⁸ |

On the calendar grid Mercury's maximum position difference occurs on
2118-08-16 and the RMS is 0.963 m for both models. On the TDB grid it
peaks on 2116-06-15 and the RMS is 0.0138 m. The lunar position
difference drops from 59.8 mm to 0.551 mm for both models. The two
states being subtracted are direct Cartesian position and velocity.
The result includes no coordinate rotation, orbital elements, or GM
input. [Per-body results for DE440](states/440_calendar_states.csv) ·
[DE440 with prescribed TDB](states/440_tdb-midnight_states.csv) ·
[Per-body results for DE442](states/442_calendar_states.csv) ·
[DE442 with prescribed TDB](states/442_tdb-midnight_states.csv)

The large reduction with prescribed TDB is consistent with the
libraries' different time conversions. On calendar inputs SatKit
applies a one-term TT-to-TDB series and Skyfield applies a seven-term
series. With prescribed TDB, SatKit still rounds the converted instant
to a whole microsecond before deriving its split TDB interpolation
epoch. Skyfield preserves the supplied TDB fraction. At Mercury's
speed a half-microsecond epoch offset can account for about 3 cm.
The comparison also includes numerical differences from Chebyshev
evaluation, unit conversions, and origin subtraction. The prescribed
grid does not force the libraries' internal interpolation epochs to
be bitwise equal. [Source trace](../jpl-ephemeris-source-trace.md)

## Identical coefficients

SatKit reads the original little-endian native DE binary. Skyfield
reads that same coefficient payload repackaged as a type-2 SPK with a
small Python converter. The converter copies all Cartesian coefficient
doubles, writes each interval's midpoint and radius, and reopens the
file using jplephem 2.24. It then verifies the target and center IDs,
frame, interval size, coverage, and every coefficient's binary64 bit
pattern per segment. There are **10,245,696 verified coefficients and
zero bitwise differences per model**. This holds across the full
native coverage for the Sun, nine planetary system barycenters, and
Earth-relative Moon. [DE440 coefficient audit](states/de440_coefficients.csv) ·
[DE442 coefficient audit](states/de442_coefficients.csv)

For the planets, each library computes the target and Sun in ICRF
axes and differences their states. For the Moon, SatKit reads the
native geocentric series and Skyfield evaluates the matching
Earth-to-Moon segment directly. The generated kernel contains the
eleven series used here. Its Earth-relative lunar segment is accessed
directly because the kernel has no separate SSB-to-Earth chain.
[Compiler-independent converter](native-de-to-spk.py) ·
[Comparison script](../compare-jpl-ephemerides.py)

## Reproduce

Run from the repository root with Python 3.15 and `uv`. Each command
accepts a native DE file and writes a new SPK, an audit CSV, raw
per-body NPZs, and two state summary CSVs. The NPZs contain the date
labels and Cartesian states in km and km/s. Summary CSVs give the
maximum, RMS, 95th percentile, and peak date in SI units. The kernels
and raw NPZs are generated locally.

```bash
set -e
data="$(mktemp -d)"
jpl=https://ssd.jpl.nasa.gov/ftp/eph/planets
curl -fSL "$jpl/Linux/de440/linux_p1550p2650.440" -o "$data/linux_p1550p2650.440"
bash plans/ephemeris-comparison/run-states.sh 440 \
    "$data/linux_p1550p2650.440" "$data/de440-results"
```

JPL publishes DE442 as ASCII in its native coefficient layout. Use
JPL's Fortran converter on little-endian Linux to build the binary,
then pass it to the same comparison script.

```bash
mkdir "$data/de442"
curl -fSL "$jpl/ascii/de442/header.442" -o "$data/de442/header.442"
for year in {1550..2550..100}; do
    curl -fSL "$jpl/ascii/de442/ascp0$year.442" -o "$data/de442/ascp0$year.442"
done
curl -fSL "$jpl/fortran/asc2eph.f" -o "$data/de442/asc2eph.f"
(
    set -eo pipefail
    cd "$data/de442"
    sed 's/^C      PARAMETER ( NRECL = 4 )/       PARAMETER ( NRECL = 4 )/' \
        asc2eph.f > asc2eph-linux.f
    gfortran -o asc2eph asc2eph-linux.f
    cat header.442 ascp*.442 | ./asc2eph
)
bash plans/ephemeris-comparison/run-states.sh 442 \
    "$data/de442/JPLEPH" "$data/de442-results"
```

| File | SHA-256 |
| --- | --- |
| Native DE440 | `29915576d0a6555766b99485ac3056ee415e86df4fce282611c31afb329ad062` |
| Native DE442 | `18e6a286d5d0a2dafae0a36ce5152d2d567a35d4e8c7c0a09f6309e936d2c9ea` |
| Generated DE440 SPK | `34c3b3591c4549ddd63fa2fde9c73348d82ae76d33d1262cd6a42343b7ece77a` |
| Generated DE442 SPK | `0049feac34797fa22ec109d908079e89986894844999c9b6523e9fd68d305570` |

The DE442 binary used here was produced from JPL's ASCII data by a
Python implementation of the same direct-access layout. It matches
the documented Fortran output SHA-256 and has 12,556 records ending
at JD 2688976.50.

The earlier independent DE440 orbital-element run used JPL's published
SPK and native binary. Its script, method, and CSVs document the
separate element comparison. [Orbital-element comparison](../de440-de442-comparison.md)
