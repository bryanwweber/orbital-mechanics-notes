# How the SatKit and Skyfield comparison evolved

PR #65 started with a question about how two libraries compute planetary
ephemerides from JPL data. The goal was to measure the SatKit–Skyfield
difference within each of DE440 and DE442, and to see whether switching
models changed that difference. The investigation used SatKit 0.24.3,
Skyfield 1.55, and jplephem 2.24. The daily grid contained 109,601 dates
from 1849-12-26 through 2150-01-22, with nine planetary system
barycenters relative to the Sun and the Moon relative to Earth's center.

## From source trace to independent pipelines

1. **Trace each calculation.** We followed each Python entry point through
   time conversion, coefficient lookup, interpolation, vector assembly, and
   element calculation. SatKit's Python bindings call Rust, which builds
   Chebyshev basis values and their derivatives and sums the coefficient
   terms. Skyfield delegates type-2 SPK interpolation to jplephem, which
   uses a backward Clenshaw recurrence and its differentiated form.
   [Source trace](../jpl-ephemeris-source-trace.md)
2. **Reproduce the starting comparison.** The original script used the
   published SPKs and the native DE binaries, a common TDB input derived
   from SatKit, and a Skyfield ecliptic-of-date rotation for both paths.
   All 70 aggregate element-table values agreed to 12 significant
   digits for each model. An early diagnostic supplied the same
   Skyfield states to both element solvers. The 0.95 mm maximum
   difference in mean orbital distances for DE440 was between two
   implementations on shared physical inputs. SatKit derives
   semimajor axis from orbital energy and Skyfield derives it from
   angular momentum and eccentricity. The formulas are equivalent
   in exact arithmetic and round differently in floating point.
   [Original PR script and report](https://github.com/bryanwweber/orbital-mechanics-notes/commit/866306e4fe9c1da1a225e4c996f960f87c980ea9)
3. **Keep the libraries independent.** We focused on DE440 and ran
   SatKit and Skyfield in separate processes. Each library generated
   its own times, states, and elements. A third process compared the
   saved results. We used native ICRF axes because SatKit lacks a
   public true-ecliptic-of-date transform for arbitrary state vectors.
   The two runs used calendar dates and prescribed TDB midnights,
   respectively. All 70 mean table values again agreed to 12
   significant digits in each run. The largest mean orbital-distance
   differences were 3.815 mm and 2.861 mm, respectively.
   [Independent element comparison](../de440-de442-comparison.md)

## Timing and the direct state comparison

The calendar runs exposed the difference between the libraries' TT-to-TDB
approximations. SatKit's tutorial says it retains the dominant annual term
because the omitted terms are individually small. It reports a maximum
difference of 54 µs versus ERFA's full series over 1900–2100. The
SatKit–Skyfield corrections differed by up to about 55 µs on our wider
grid, enough to move Mercury by about 3 m. The tutorial also documents
integer TAI microsecond storage and its arithmetic properties.
[SatKit time tutorial](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/tutorials/Time%20Systems.ipynb#L497-L518)
· [SatKit Rust time documentation](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/rust/time.md)

The final comparison stopped at Cartesian position and velocity, removing
orbital-element conversion from the measurement. To hold the inputs fixed
across the two file formats, we repackaged the native DE440 and DE442
coefficients as type-2 SPKs for Skyfield. SatKit continued to read the
native binaries. Reopening each SPK verified **10,245,696 coefficients per
model with zero bitwise differences**, including the Earth-relative
lunar series. Each library then evaluated its own states.
[Direct-state method and reproduction commands](README.md)

| Model | Maximum position difference from calendar dates | Maximum position difference from prescribed TDB |
| --- | ---: | ---: |
| DE440 | 3.071434 m | 2.9471 cm |
| DE442 | 3.071432 m | 2.9465 cm |

Mercury set the position and velocity maxima in both models. The
centimeter-scale residual is consistent with SatKit's rounding to
integer microseconds, which can shift its effective epoch even with
common prescribed TDB. The residual also includes arithmetic from
interpolation, origin subtraction, and unit conversion. The state
comparison holds the coefficients fixed but leaves each reader's
effective epoch and arithmetic intact. Reproduction runs regenerated
both repackaged SPKs and the direct-state CSVs byte for byte.
