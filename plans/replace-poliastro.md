# Replace poliastro and Skyfield in Orbital Mechanics & Astrodynamics

## Recommendation

Use **SatKit 0.24.3 and JPL DE440** for both the poliastro Mercury example and the Skyfield planetary table generator. SatKit can take the chapter's UTC instant through to all six osculating elements on the book's Python 3.15 runtime. Pin `satkit-data==0.9.0` alongside SatKit in the book’s Python dependencies. The existing frozen install then supplies DE440 to the chapter, table generator and CI. Each process opens the file in place from the installed wheel. Readers of the generated static pages download only the pages and their assets. [SatKit release and wheels](https://pypi.org/project/satkit/0.24.3/), [versioned data documentation](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadirs.md)

Migrate the Mercury cells first, then port the generator with the same installed ephemeris. The generator needs the ecliptic pole of date for one column, inclination. SatKit and the book’s existing NumPy dependency suffice for all seven columns, so PyERFA can be omitted. Reconcile the published DE442s table with the new DE440 results before removing both libraries from the book environment. Skyfield 1.55 supplies an independent reference in a disposable validation environment.

## Repository inventory

- [Planetary Ephemeris](../chapters/reference/planetary-ephemeris.md) is the only chapter with poliastro imports. The library example converts a timezone-aware `datetime` through Astropy, selects its `jpl` ephemeris, gets Mercury's state with `Ephem.from_body`, and obtains six elements through `Orbit.from_ephem`. It uses `Planes` to switch from equatorial to ecliptic axes and finally specifies `attractor=Sun` to change the origin. The Standish, MATLAB, and Horizons examples provide comparisons.
- The first two legacy orbit calculations pass a solar-system-barycentric state to a method that assumes its input is relative to the attractor. The example therefore uses a Sun-centered force model with barycentric position and velocity until its final calculation. In the installed Astropy 8.0.2 used during the investigation, the `jpl` alias selects DE430. The migration selects DE440 explicitly and computes both sets of elements from the same Sun-relative state. Show the origin change with geometric vectors so readers can see what the subtraction does.
- [Planetary Parameters](../chapters/reference/planetary-parameters.md) includes checked-in MyST tables. Its [table generator](../chapters/reference/assets/generate_planetary_tables.py) uses Skyfield 1.55 as locked, DE442s, a local IERS file, and gravitational parameters from a local Horizons PCK. It samples daily from December 1849 to January 2150, uses planet-system barycenters relative to the Sun and the Moon relative to Earth, rotates states into the ecliptic of date, and uses the sum of the two bodies' gravitational parameters. The Mercury chapter example has a single epoch, fixed J2000 axes, and a Sun-only test-particle convention.
- [Project dependencies](../pyproject.toml) declare the editable poliastro workspace dependency and the `vendor/*` workspace member glob. [Original submodule metadata](https://github.com/bryanwweber/orbital-mechanics-notes/blob/540b3216e4fbbd46c5850d12ebd3b9814dd518d4/.gitmodules) points to the author's fork. The lint, PR preview, and deployment checkouts fetch submodules recursively. Upstream poliastro was archived in October 2023. [Upstream archival announcement](https://github.com/poliastro/poliastro/issues/1640)

## Alternatives considered

| Option | Assessment |
| --- | --- |
| Skyfield with the existing DE442s kernel | Use the current generator to establish the published baseline. Read DE440s with Skyfield for independent same-model comparisons, then retire its runtime dependency. [Planetary ephemerides](https://rhodesmill.org/skyfield/planets.html), [Osculating elements](https://rhodesmill.org/skyfield/elements.html), [Releases](https://pypi.org/project/skyfield/) |
| SatKit | Use for both the chapter and generator. Its native DE reader, time conversion and Kepler API cover the states and elements. Use a fixed ecliptic rotation for the chapter and the true ecliptic of date for the tables. [Python API](https://satkit.dev/api/), [Release files](https://pypi.org/project/satkit/#files) |
| Astropy and NumPy | Viable. Astropy can read DE442s by local path and return both barycentric vectors. The book would own the state-to-elements calculation, including angle quadrants, and would retain an SPK reader. Use Astropy as a migration cross-check. [Astropy state-vector API](https://docs.astropy.org/en/stable/api/astropy.coordinates.get_body_barycentric_posvel.html), [Book derivation](../chapters/classical-orbital-elements/orbital-elements-and-the-state-vector.md) |
| SpiceyPy | Viable and maintained. NAIF SPICE reads the existing SPK, produces geometric relative states, and computes all six elements. It adds a native dependency and kernel management. Use it in a disposable environment as an independent reference. [SpiceyPy releases](https://pypi.org/project/spiceypy/), [NAIF state vectors](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/IDL/req/spk.html), [NAIF osculating elements](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/oscltx_c.html) |
| hapsira and poliastro2 | Forks offer familiar interfaces. Hapsira's published release history lists 0.18.0 from December 2023 and its installation guide documents support through Python 3.11. The poliastro2 project documents installation from GitHub source. Compatibility with this Python 3.15 workspace was unverified for either fork. [hapsira package and release history](https://pypi.org/project/hapsira/), [poliastro2 repository](https://github.com/NRA-Research/poliastro2) |
| Direct jplephem or live JPL Horizons | Direct jplephem supports the local file but leaves SPK segment chaining, center subtraction, frame rotation, and element calculation to the book. A live Horizons computation would add a service dependency to builds. Keep Horizons as the separately documented online method. [jplephem project](https://pypi.org/project/jplephem/), [Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html) |

## Install DE440 with the book’s Python dependencies

Use the published `satkit-data==0.9.0` wheel. It contains `satkit_data/data/linux_p1550p2650.440` in SatKit’s native JPL format, covering both the Mercury example and the table’s full 1849–2150 interval. A wheel inspection found **102,272,352 bytes** and SHA-256 `29915576d0a6555766b99485ac3056ee415e86df4fce282611c31afb329ad062` for this file, identical to JPL’s DE440 distribution. The wheel includes additional gravity and Earth-orientation files. The book uses only its DE440 resource and the generator’s existing `gm_Horizons.pck`. [Published wheel](https://pypi.org/project/satkit-data/0.9.0/#files), [JPL DE440 distribution](https://ssd.jpl.nasa.gov/ftp/eph/planets/Linux/de440/)

1. Declare both releases in `pyproject.toml` and record their distribution hashes in `uv.lock`. The normal `uv sync --frozen --python 3.15` installs the data with the executable book environment. An offline wheelhouse can supply the same locked distributions. Document the two package names for readers running the example outside the book environment.
2. Use the setup below at the start of the Mercury example and the generator, before the first JPL query. SatKit 0.24.3 dropped automatic discovery of the `satkit-data` package. Looking up its resource in Python gives SatKit an absolute path regardless of working directory or platform. Resolving the installed path before the first query reports missing data without changing SatKit’s update settings. A fresh kernel picks up a change of ephemeris. [SatKit migration notes](https://satkit.dev/migration/), [versioned data settings](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadirs.md)

```python
import os
from importlib.metadata import distribution

kernel = distribution("satkit-data").locate_file(
    "satkit_data/data/linux_p1550p2650.440"
)
os.environ["SATKIT_JPLEPHEM_FILE"] = str(kernel.resolve(strict=True))
```

On a missing distribution or damaged installation, identify the package and recommend `uv sync --frozen --reinstall-package satkit-data`. For an upgrade, verify the wheel still contains the expected file and check its digest and numerical baselines. Package installation handles delivery for authoring, preview and deployment alike.

**Other providers considered.** SatKit’s downloader and Pooch both write a separate local data copy. The installed wheel already supplies the required file. `skyfield-data` supplies DE421 in SPK format, and `astropy-iers-data` supplies Earth-rotation and leap-second tables. A new data package would duplicate the published wheel. [SatKit downloads](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadownloads.md), [Pooch](https://pypi.org/project/pooch/), [skyfield-data](https://pypi.org/project/skyfield-data/), [astropy-iers-data](https://pypi.org/project/astropy-iers-data/)

## Migrate the Mercury chapter

1. **Capture the legacy example.** Record the fork revision and, if the legacy kernel is cached, save the printed values with the kernel, GM, time scale, origin and axes. Follow the repository's chapter-edit approval rule for implementation. Use the legacy values to explain the origin correction and model change.
2. **Replace the time and ephemeris cells.** Remove `astropy.time.Time`, `solar_system_ephemeris.set("jpl")`, and the `Ephem`, `Mercury`, `Sun`, `Orbit` and `Planes` imports. Keep the earlier timezone-aware `T_eph` (2020-12-08 21:30:00 UTC) and the Standish derivation. Construct `sk.time.from_datetime(T_eph)` once. SatKit evaluates the JPL series in TDB internally. Display `epoch.to_jd(sk.timescale.TDB)` for the Horizons comparison, keeping the original Gregorian JD for the approximation. [SatKit time API](https://satkit.dev/api/time/), [JPL state API](https://satkit.dev/api/jplephem/)
3. **Replace the origin and plane examples.** Use geometric states. Show Mercury and the Sun relative to the solar-system barycenter, then subtract both position and velocity to put the origin at the Sun. Use that state for both element sets. Apply the same passive rotation to both vectors for the fixed J2000 ecliptic. Replace `print(merc_orbit.plane)` with explicit origin and axes labels. The constant obliquity is 84,381.448 arcseconds for this J2000 convention. [Book derivation](../chapters/classical-orbital-elements/orbital-elements-and-the-state-vector.md), [NAIF frame conventions](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/frames.html)
4. **Replace each `Orbit.from_ephem` call.** Supply the solar GM explicitly to `sk.kepler.from_pv`, whose default is Earth's GM. Use the loaded DE440 header's `GMS` (au³/day²) and `AU` (km) to derive m³/s². This preserves the chapter's Sun-only test-particle convention. Format `a / 1000` in km, `eccen` as dimensionless, and `inclination`, `nu`, `argp` and `raan` in degrees. Wrap periodic angles to [0°, 360°). Keep the chapter's symbols and print precision. [SatKit Kepler API](https://satkit.dev/api/kepler/), [JPL constants API](https://satkit.dev/api/jplephem/)
5. **Update comparisons and prose.** Explain why changing axes affects inclination, node and argument of perihelion while preserving size, shape and true anomaly. Compare the ecliptic result to Standish at the book's displayed precision. Update the library links and describe the selected DE440 format. Retain MATLAB's separately identified model and approximate obliquity. For Horizons, select Mercury center `199`, Sun center `500@10`, geometric elements, ICRF with the J2000 ecliptic plane, km and seconds, and the matching TDB instant. Record the service's reported kernel and GM when refreshing the settings and result screenshots. Preserve MyST figure labels and paths. [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

After the package setup above, the following cells reuse the chapter’s `T_eph` and NumPy import.

```python
import satkit as sk

epoch = sk.time.from_datetime(T_eph)
r_mercury, v_mercury = sk.jplephem.barycentric_state(sk.solarsystem.Mercury, epoch)
r_sun, v_sun = sk.jplephem.barycentric_state(sk.solarsystem.Sun, epoch)
r, v = r_mercury - r_sun, v_mercury - v_sun

au_m = 1000 * sk.jplephem.consts("AU")
mu_sun = sk.jplephem.consts("GMS") * au_m**3 / 86400**2
equatorial = sk.kepler.from_pv(r, v, mu=mu_sun)

epsilon = np.deg2rad(84381.448 / 3600)
c, s = np.cos(epsilon), np.sin(epsilon)
Q = np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
ecliptic = sk.kepler.from_pv(Q @ r, Q @ v, mu=mu_sun)
```

## Numerical verification

An offline Linux x86-64 probe with Python 3.15.2, SatKit 0.24.3 and the native DE440 file above produced JD **2459192.396634066 TDB** and solar GM **1.3271244004127944 × 10²⁰ m³/s²**. These are checkpoints for the migrated cells.

| Sun-centered axes | Semimajor axis (km) | Eccentricity | Inclination (°) | Ascending node (°) | Argument of perihelion (°) | True anomaly (°) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ICRF equatorial | 57,909,032.4975 | 0.2056371310 | 28.553180 | 10.981081 | 67.605583 | 159.929479 |
| J2000 ecliptic | 57,909,032.4975 | 0.2056371310 | 7.003698 | 48.304745 | 29.186478 | 159.929479 |

For an independent check, Skyfield 1.55 read JPL's DE440s **SPK** at the same UTC instant, using its own time conversion and J2000 ecliptic rotation and the same solar GM. The heliocentric vectors agreed within 1.53 m and 1.09 × 10⁻⁶ m/s. With both readers evaluated at SatKit's reported TDB JD, the residuals were 0.28 m and 1.96 × 10⁻⁷ m/s. The previous Skyfield/DE442s baseline also rounds to the six values in each row, despite an approximately 8 m difference in the position vector. [JPL reference SPKs](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/)

During implementation, repeat the same-model check for both axes. Allow 2 m in position and 2 × 10⁻⁶ m/s in velocity for independent UTC conversions at this epoch. Require agreement within 1 m for semimajor axis, 10⁻⁸ for eccentricity and 10⁻⁶° for angles, comparing periodic angles modulo 360°. Verify that a pure rotation preserves semimajor axis, eccentricity and true anomaly, and that the rendered ecliptic inclination and anomaly round to 7.00° and 159.93°. Keep the reference SPK and live Horizons query in validation only.

## Replace Skyfield in the planetary table generator

The [generator](../chapters/reference/assets/generate_planetary_tables.py) is the book’s only executable Skyfield consumer. Its orbital table has ten rows and seven numerical columns. The mass and radius tables come from separate sources in the same script. Preserve their output byte for byte. Book builds include the generated Markdown, so a successful build alone cannot validate the generator.

1. **Record two baselines.** From the current lockfile and original assets, capture all three tables, the legacy generator revision, and the UTC date grid. Run the existing orbital calculation against both the checked-in DE442s SPK and a DE440s SPK in a disposable environment. Hold GM, epochs and axes fixed. The DE440s result tests the port against the same physical model. The DE442s result measures the publication impact of changing models.
2. **Replace the Skyfield timescale.** Generate one sample per UTC calendar day from 1849-12-26 through 2150-01-22 inclusive (109,601 dates). Before 1972 the legacy timescale assigns TT minus the calendar label a constant 42.184 seconds. A direct native UTC conversion shifts the first sample by 10 seconds. To reproduce the old sampling convention, construct midnight on those calendar dates as TT and add 42.184 seconds, for example `sk.time.from_jd(day.toordinal() + 1721424.5, sk.timescale.TT) + sk.duration.from_seconds(42.184)`. From 1972 onward use `sk.time.from_datetime(day)` with timezone-aware UTC dates. Check TT and TDB at both boundaries, across 1972-01-01 and at leap-second transitions. Record the future leap-second assumption alongside the kernel version.
3. **Replace SPK loading and state selection.** Open the installed DE440 using the same package lookup as the chapter. At each date obtain the Sun’s barycentric position and velocity once. For the nine solar orbits subtract both Sun vectors from the matching system barycenter. Map the row labeled Earth to `sk.solarsystem.EMB`. For the Moon use `sk.jplephem.geocentric_state(sk.solarsystem.Moon, epoch)`. Preserve the PCK parser and its existing GM selection. For solar rows sum NAIF ID 10 and the relevant system ID 1–9. For the Moon sum Earth center 399 and Moon 301. Convert the result from km³/s² to m³/s² before calling SatKit. [SatKit state API](https://satkit.dev/api/jplephem/)
4. **Compute inclination to the ecliptic pole of date.** This is the only table column that depends on the orientation of the axes. Use the IAU 2006 Fukushima–Williams angles `gamb` (γ) and `phib` (φ), including frame bias. Evaluate the two published polynomials in TT Julian centuries `T = (tt_mjd - 51544.5) / 36525` and convert their arcseconds to radians. The ecliptic north pole in ICRF axes is `p = [sin(φ) sin(γ), -sin(φ) cos(γ), cos(φ)]`. With the orbital normal `h = cross(r, v)`, the inclination in radians is `atan2(norm(cross(h, p)), dot(h, p))`. This remains well conditioned near zero for the Earth row. Nutation in longitude changes the zero of longitude within the ecliptic plane, which has no effect on this angle. Check the pole against the third row of Skyfield’s rotation at boundary and interior dates. [IAU precession formulation and published coefficients](https://aa.usno.navy.mil/downloads/reports/Hiltonetal2006.pdf), [Fukushima–Williams angle definitions and reference series](https://github.com/liberfa/erfa/blob/master/src/pfw06.c), [Skyfield frame definition](https://rhodesmill.org/skyfield/api-framelib.html)
5. **Compute the remaining columns from the inertial state.** A simple loop over dates and bodies is sufficient for this one-time static generator. For each state, call `sk.kepler.from_pv(r, v, mu=mu_si)` directly on the ICRF vectors. Average `a`, `periapsis` and `apoapsis` in km, `period` in days and `eccen` as dimensionless. Use the inclination from step 4 in degrees. Give every day equal weight. Compute the velocity column once from `sqrt(mu_km3_s2 / mean_a_km)`. Preserve body order, column order, the existing 12-significant-digit formatter, captions and MyST labels.
6. **Regenerate and review.** Compare all 70 numerical cells to the DE440s reference and report the largest absolute difference per column in its displayed unit. Investigate discrepancies before comparing to the published DE442s rows. For that second comparison, list each changed row and attribute it to the kernel, time convention or frame using the two baselines. Check the mass and radius files separately. Update the [Planetary Parameters source note](../chapters/reference/planetary-parameters.md) to cite SatKit, DE440 and the applicable frame and GM sources, and clarify the Earth row’s barycenter. Retire `de442s.bsp` and `finals2000A.all` from chapter assets after auditing references and recording where to reproduce the old baseline. Keep `gm_Horizons.pck`.

### Table verification on Python 3.15

An offline Python 3.15.2 probe read DE440 directly from the installed data wheel and processed all 1,096,010 daily states with PyERFA imports blocked. The NumPy pole calculation and SatKit elements reproduced all 70 same-model reference values within the limits below. Runtime is outside the acceptance criteria for generating static files. Compared with the published DE442s table, the mean semimajor axis shifted by about **+491.25 km for Uranus** and **−232.87 km for Neptune**. The lunar shift was about −0.03 m. Include the outer-planet differences in the implementation review even though the relative changes are small.

Reading the same DE440 model with Skyfield 1.55 and its original frame calculation gave the following maximum absolute differences across all ten rows. The limits apply to the unrounded aggregates and allow for floating-point summation order across platforms.

| Column | Observed maximum difference (rounded up) | Proposed acceptance limit |
| --- | ---: | ---: |
| Semimajor axis, perihelion, aphelion (each) | 0.000022 km | 0.0001 km |
| Period | 4.7 × 10⁻¹⁰ days | 10⁻⁸ days |
| Velocity | 1.3 × 10⁻¹³ km/s | 10⁻¹⁰ km/s |
| Eccentricity | 9.2 × 10⁻¹⁶ | 10⁻¹² |
| Inclination | 8.8 × 10⁻¹¹° | 10⁻⁸° |

## Dependencies, rollout and build checks

1. Add the validated SatKit and satkit-data releases to `pyproject.toml`. Remove the poliastro dependency, its workspace source override and stale comment. Retain `plugins/render_svg` when removing the sole vendor workspace member. Repeat the Astropy import audit across chapter cells, notebooks and scripts, then drop the direct Astropy requirement if it has no remaining consumer. Remove Skyfield once its same-model comparison passes, and check whether any remaining package still requires the separate PyPI packages `jplephem` or `sgp4`. SatKit’s `sk.jplephem` is part of SatKit. Regenerate `uv.lock` on Python 3.15 without a general upgrade. Check that the editable fork and dependencies used only by it disappear. PyPI provides CPython 3.15 wheels for glibc Linux x86-64 and ARM64, Apple silicon and Windows x86-64. [Release files](https://pypi.org/project/satkit/0.24.3/#files), [installation platforms](https://satkit.dev/getting-started/installation/)
2. Once removal is approved, verify the submodule is clean, record its gitlink revision, remove the gitlink and sole `.gitmodules` entry, and remove recursive checkout from `lint.yml`, `pr-publish.yml` and `deploy-book.yml`. Update the workspace descriptions in `AGENTS.md` and `INSTALL.md`. Point the [Pyodide plan](pyodide-support.md) to the native replacement. Browser execution requires a separate compatible wheel and data-access check.
3. From a fresh checkout without initialized submodules, run `uv lock --check` and `uv sync --frozen --python 3.15`. Run the Mercury cells from the chapter and repository directories and execute the generator from the repository root. Use a fresh process, block network access after package installation and point SatKit’s data directory at an empty test location. Verify both consumers read DE440 from the installed distribution, leave the test location empty and meet the numerical checks with PyERFA unavailable. In a disposable installation, exercise a missing package and a missing kernel and verify the recovery instruction.
4. Run scoped Markdown and workflow lint, then `uv run --frozen bun run book:build --strict --ci` and `bun run book:check-urls`. Inspect both reference pages for printed units, figures, anchors and working URLs. Run the migrated generator twice in a disposable checkout. Require identical output on the second run and review the first against all three checked-in tables. Search tracked code, notebooks, chapter prose, metadata and the lockfile for both legacy libraries. Confirm that neither is required for a frozen install, a strict build or regeneration. Release the chapter, generator, reviewed tables, lockfile and data dependency changes together so a revert restores a matching set.

## Implementation verification

The original generator, its DE442s and IERS files, and its frozen Python environment are available at book revision `540b3216e4fbbd46c5850d12ebd3b9814dd518d4`. Its poliastro gitlink was `fe7a853e142145065ca63885d0103f3452ad6434`. The original generator reproduced all three published tables byte for byte. A second run used Skyfield 1.55 and the DE440s SPK with the original generator, dates, frame and GM values.

On Python 3.15.2 the maximum absolute differences between the migrated generator and that DE440s reference, before formatting, were:

| Column | Maximum absolute difference |
| --- | ---: |
| Semimajor axis | 0.0000191 km |
| Perihelion | 0.0000210 km |
| Aphelion | 0.0000201 km |
| Period | 4.66 × 10⁻¹⁰ days |
| Velocity | 1.14 × 10⁻¹³ km/s |
| Eccentricity | 1.00 × 10⁻¹⁵ |
| Inclination | 8.79 × 10⁻¹¹° |

All ten rows changed in at least one printed column. Holding the reader and generator fixed isolates the effect of switching kernels. The changes in mean semimajor axis below come from the two Skyfield runs, before publication rounding.

| Body | DE440s minus DE442s (km) |
| --- | ---: |
| Mercury | +1.9215e-05 |
| Venus | +2.69711e-06 |
| Earth | -8.34465e-07 |
| Moon | -2.80378e-05 |
| Mars | -0.00724322 |
| Jupiter | +0.0514117 |
| Saturn | +0.0658615 |
| Uranus | +491.251 |
| Neptune | -232.877 |
| Pluto | +6.05799 |

At the Mercury chapter's UTC instant, SatKit and the independent DE440s reader agreed to 1.53 m in heliocentric position and 1.09 × 10⁻⁶ m/s in velocity. All six elements passed the limits above on both sets of axes. Sample epochs at the endpoints, the 1972 transition, leap-second boundaries, and J2000 agreed within 41 µs in TDB. The maximum absolute difference in an ecliptic pole component at those dates was 2.59 × 10⁻¹².
