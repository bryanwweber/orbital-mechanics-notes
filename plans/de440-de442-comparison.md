# Independent DE440 orbital-element comparison

SatKit 0.24.3 and Skyfield 1.55 each compute their own times, geometric
states, and osculating elements in a separate Python process. A third
process reads the saved outputs and computes differences. The three
processes share calendar dates, body identifiers, and gravitational
parameters from the book's Horizons PCK. Skyfield uses jplephem 2.24
to read the SPK. [Source trace](jpl-ephemeris-source-trace.md)

For the direct position and velocity comparison using bitwise-identical
coefficient payloads, see the [DE440 and DE442 state study](ephemeris-comparison/README.md).

## Results

The comparison covers 109,601 daily samples from 1849-12-26 to
2150-01-22 and ten bodies. The first pass lets each library convert
the calendar to its effective interpolation time. A second pass supplies
TDB midnight directly to each API to reduce differences caused by their
TT-to-TDB approximations.

| Epoch input | Max position difference | Max velocity difference (m/s) | Max daily orbital-distance difference | Max mean orbital-distance difference | Means matching at 12 significant digits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calendar | 3.071 m | 3.264 × 10⁻⁶ | 9.06 cm | 3.815 mm | 70 / 70 |
| Prescribed TDB midnight | 2.947 cm | 3.133 × 10⁻⁸ | 2.575 cm | 2.861 mm | 70 / 70 |

Mercury accounts for both state maxima in each pass. On the calendar
grid its position difference peaks on 2118-08-16, with an RMS of 0.963 m
over the grid. With prescribed TDB its RMS falls to 1.380 cm. SatKit
still constructs a microsecond-resolution instant from the TDB input
and reconstructs split TDB internally. Skyfield preserves the supplied
TDB fraction directly. The control also shifts the sampled physical
times from calendar midnight to TDB midnight.

Pluto's apoapsis accounts for the largest daily and mean orbital-distance
differences in both passes. The largest mean semimajor-axis differences
are 2.384 mm for Uranus on the calendar grid and 1.907 mm for Pluto on
the TDB grid. The largest mean inclination differences are
1.42 × 10⁻¹⁴ degrees (Moon) and 1.07 × 10⁻¹⁴ degrees (Earth–Moon
barycenter), respectively.

## Method

- Both paths use the native ICRF axes of their JPL states. Inclination
  is relative to the ICRF equator. SatKit 0.24.3 has no public
  true-ecliptic-of-date transform for arbitrary state vectors. The
  earlier PR 65 comparison supplied Skyfield's rotation to both
  paths. The results above use states and elements wholly from each
  library's own path.
- In calendar mode, Skyfield builds its own UTC calendar epochs using
  `Timescale.utc`. SatKit uses `time.from_datetime` from 1972 onward
  and TT midnight plus 42.184 s before 1972, implementing the PR's
  historical calendar convention. Each library independently applies
  its TDB correction. In prescribed-TDB mode both constructors take
  the exact half-integer Julian date derived from the date label.
- Planetary targets are the system barycenters (NAIF 1–9) relative to
  the Sun. The Moon is relative to Earth's center. SatKit interpolates
  its native DE440 file and uses its SI states directly for
  `kepler.from_pv`. Skyfield evaluates its own SPK vector functions
  and passes their unrotated position objects to `osculating_elements_of`.
  Both element solvers receive the same target-plus-center GM in their
  documented units.
- The comparison process computes the daily Euclidean position and
  velocity residuals and absolute element residuals. It reports the
  maximum, RMS, 95th percentile, and peak date. It averages the six
  daily elements and computes circular speed at the mean semimajor
  axis. The formatted agreement applies to those seven quantities
  for each of the ten bodies.

## Reproduce

Use the pinned [comparison script](compare-jpl-ephemerides.py). Supply
the full DE440 SPK from NAIF and the little-endian native DE440
binary from JPL SSD. This run used Python 3.15.2.

| Input | SHA-256 |
| --- | --- |
| DE440 SPK | `a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5` |
| Native DE440 | `29915576d0a6555766b99485ac3056ee415e86df4fce282611c31afb329ad062` |
| Horizons PCK | `f3d881e97ad58e6dc5c285d1ad4ce1c03903c574966d29d082a79cac92c8dcac` |

```bash
set -e
data="$(mktemp -d)"
curl -fSL https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440.bsp \
    -o "$data/de440.bsp"
curl -fSL https://ssd.jpl.nasa.gov/ftp/eph/planets/Linux/de440/linux_p1550p2650.440 \
    -o "$data/linux_p1550p2650.440"

pck=chapters/reference/assets/gm_Horizons.pck
script=plans/compare-jpl-ephemerides.py
export SATKIT_OFFLINE=1 OPENBLAS_NUM_THREADS=1
for mode in calendar tdb-midnight; do
    SATKIT_JPLEPHEM_FILE="$data/linux_p1550p2650.440" uv run \
        "$script" satkit 440 "$mode" "$data/results" --pck "$pck"
    uv run "$script" skyfield 440 "$mode" "$data/results" --pck "$pck" \
        --spk "$data/de440.bsp"
    uv run "$script" compare 440 "$mode" "$data/results" --pck "$pck"
done
```

Each reader writes one NPZ per body containing the date labels, native
frame states in km and km/s, and daily elements. The comparison writes
`440_<mode>_states.csv`, `440_<mode>_daily_elements.csv`, and
`440_<mode>_means.csv`. The independent element rerun covers DE440. Its [result CSVs](ephemeris-comparison/elements/) are recorded with this plan. PR 65
contains the earlier DE442 comparison under its shared-rotation
procedure. [PR 65](https://github.com/bryanwweber/orbital-mechanics-notes/pull/65)
