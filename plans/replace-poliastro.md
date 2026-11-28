# Replace poliastro and Skyfield in Orbital Mechanics & Astrodynamics

## Recommendation

Use **SatKit 0.24.3 and JPL DE440** for both the poliastro Mercury example and the Skyfield planetary table generator. SatKit can take the chapter's UTC instant through to all six osculating elements on the book's Python 3.15 runtime. Provision the ephemeris once with SatKit's verified downloader, then execute the chapter and regenerate the tables offline. A published data wheel also contains the exact file for readers who install from an offline wheelhouse. These two paths cover the book's needs without maintaining a new package. [SatKit release and wheels](https://pypi.org/project/satkit/0.24.3/), [versioned data documentation](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadirs.md)

Migrate the Mercury cells first, then port the generator with the same cached ephemeris. Use PyERFA for the generator’s time-dependent ecliptic rotation. Reconcile the published DE442s table with the new DE440 results before removing both libraries from the book environment. Skyfield 1.55 supplies an independent reference in a disposable validation environment.

## Repository inventory

- [Planetary Ephemeris](../chapters/reference/planetary-ephemeris.md) is the only chapter with poliastro imports. The library example converts a timezone-aware `datetime` through Astropy, selects its `jpl` ephemeris, gets Mercury's state with `Ephem.from_body`, and obtains six elements through `Orbit.from_ephem`. It uses `Planes` to switch from equatorial to ecliptic axes and finally specifies `attractor=Sun` to change the origin. The Standish, MATLAB, and Horizons examples provide comparisons.
- The first two legacy orbit calculations pass a solar-system-barycentric state to a method that assumes its input is relative to the attractor. The example therefore uses a Sun-centered force model with barycentric position and velocity until its final calculation. In the installed Astropy 8.0.2 used during the investigation, the `jpl` alias selects DE430. The migration selects DE440 explicitly and computes both sets of elements from the same Sun-relative state. Show the origin change with geometric vectors so readers can see what the subtraction does.
- [Planetary Parameters](../chapters/reference/planetary-parameters.md) includes checked-in MyST tables. Its [table generator](../chapters/reference/assets/generate_planetary_tables.py) uses Skyfield 1.55 as locked, DE442s, a local IERS file, and gravitational parameters from a local Horizons PCK. It samples daily from December 1849 to January 2150, uses planet-system barycenters relative to the Sun and the Moon relative to Earth, rotates states into the ecliptic of date, and uses the sum of the two bodies' gravitational parameters. The Mercury chapter example has a single epoch, fixed J2000 axes, and a Sun-only test-particle convention.
- [Project dependencies](../pyproject.toml) declare the editable poliastro workspace dependency and the `vendor/*` workspace member glob. [Submodule metadata](../.gitmodules) points to the author's fork. The lint, PR preview, and deployment checkouts fetch submodules recursively. Upstream poliastro was archived in October 2023. [Upstream archival announcement](https://github.com/poliastro/poliastro/issues/1640)

## Alternatives considered

| Option | Assessment |
| --- | --- |
| Skyfield with the existing DE442s kernel | Use the current generator to establish the published baseline. Read DE440s with Skyfield for independent same-model comparisons, then retire its runtime dependency. [Planetary ephemerides](https://rhodesmill.org/skyfield/planets.html), [Osculating elements](https://rhodesmill.org/skyfield/elements.html), [Releases](https://pypi.org/project/skyfield/) |
| SatKit | Use for both the chapter and generator. Its native DE reader, time conversion and Kepler API cover the states and elements. Use a fixed ecliptic rotation for the chapter and the true ecliptic of date for the tables. [Python API](https://satkit.dev/api/), [Release files](https://pypi.org/project/satkit/#files) |
| Astropy and NumPy | Viable. Astropy can read DE442s by local path and return both barycentric vectors. The book would own the state-to-elements calculation, including angle quadrants, and would retain an SPK reader. Use Astropy as a migration cross-check. [Astropy state-vector API](https://docs.astropy.org/en/stable/api/astropy.coordinates.get_body_barycentric_posvel.html), [Book derivation](../chapters/classical-orbital-elements/orbital-elements-and-the-state-vector.md) |
| SpiceyPy | Viable and maintained. NAIF SPICE reads the existing SPK, produces geometric relative states, and computes all six elements. It adds a native dependency and kernel management. Use it in a disposable environment as an independent reference. [SpiceyPy releases](https://pypi.org/project/spiceypy/), [NAIF state vectors](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/IDL/req/spk.html), [NAIF osculating elements](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/oscltx_c.html) |
| hapsira and poliastro2 | Forks offer familiar interfaces. Hapsira's published release history lists 0.18.0 from December 2023 and its installation guide documents support through Python 3.11. The poliastro2 project documents installation from GitHub source. Compatibility with this Python 3.15 workspace was unverified for either fork. [hapsira package and release history](https://pypi.org/project/hapsira/), [poliastro2 repository](https://github.com/NRA-Research/poliastro2) |
| Direct jplephem or live JPL Horizons | Direct jplephem supports the local file but leaves SPK segment chaining, center subtraction, frame rotation, and element calculation to the book. A live Horizons computation would add a service dependency to builds. Keep Horizons as the separately documented online method. [jplephem project](https://pypi.org/project/jplephem/), [Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html) |

## Provision the ephemeris

SatKit reads JPL's original direct-access binary format on its supported platforms. The book's `de442s.bsp` is an SPK file for Skyfield. Select `linux_p1550p2650.440` by name for SatKit. DE440 covers the 2020 lesson date and the table generator's full 1849–2150 interval. The smaller native DE421 covers Mercury's example but misses both ends of the table interval. The DE binary is the only new data file. The generator also reads its existing Horizons GM text kernel. Its date-dependent frame calculation uses analytical ERFA routines. Earth orientation, space weather and terrestrial gravity data serve different calculations. [JPL ephemeris formats and coverage](https://ssd.jpl.nasa.gov/planets/eph_export.html), [SatKit 0.24.3 data files](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datafiles.md)

| Existing provider | What it supplies | Decision for the book |
| --- | --- | --- |
| SatKit's built-in downloader | On a named ephemeris query, downloads the selected DE file, checks its size and SHA-256, and caches it. The broader `sk.utils.update_datafiles()` also fetches Earth-orientation and space-weather files. | Use this to fetch the one file the chapter needs before executing notebooks. [Versioned download documentation](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadownloads.md) |
| `satkit-data==0.9.0` | Inspection of the PyPI wheel found `satkit_data/data/linux_p1550p2650.440` with the same SHA-256 as the native download, alongside gravity and other tables. SatKit 0.24 removed the `[data]` extra and automatic package discovery. | An offline wheelhouse can supply this wheel. Copy just that file into the cache, or set `SATKIT_JPLEPHEM_FILE` to its installed absolute path. Both avoid depending on the wheel's older Earth-orientation snapshot. [Published wheel](https://pypi.org/project/satkit-data/0.9.0/#files), [SatKit migration notes](https://satkit.dev/migration/) |
| `skyfield-data` and `astropy-iers-data` | The first bundles DE421 in SPK format plus an IERS table. The second supplies Earth rotation and leap-second tables for Astropy. | Neither supplies the native DE440 file. The legacy SPK and IERS file support baseline comparisons. The migrated generator continues to use the GM table. [skyfield-data contents](https://pypi.org/project/skyfield-data/), [astropy-iers-data contents](https://pypi.org/project/astropy-iers-data/) |
| Pooch | Downloads arbitrary files by URL and hash into a cache. | A second downloader would duplicate SatKit's existing support for the only new file. [Pooch](https://pypi.org/project/pooch/) |

### Reader setup and CI

Add the following one-time setup to `INSTALL.md` and a short pointer in the lesson and the generator’s usage instructions. The example uses a user-owned cache. CI can set an absolute path under its runner cache. Lock SatKit in the project before running these commands. [SatKit directory and offline settings](https://github.com/ssmichael1/satkit/blob/v0.24.3/docs/getting-started/datadirs.md)

```bash
export SATKIT_DATA="${XDG_CACHE_HOME:-$HOME/.cache}/orbital-mechanics/satkit"
export SATKIT_JPLEPHEM_FILE=linux_p1550p2650.440
uv run --frozen python -c 'import satkit as sk; sk.jplephem.barycentric_state(sk.solarsystem.Mercury, sk.time(2020, 12, 8))'
```

1. Record the data provenance with setup instructions. The JPL binary is **102,272,352 bytes**, with SHA-256 `29915576d0a6555766b99485ac3056ee415e86df4fce282611c31afb329ad062`. Use that digest for the CI cache key and verify the restored file before use. On a miss or mismatch, fetch a verified copy in the setup step. If SatKit finds an existing copy in a shared search directory, copy that file into the chosen cache and verify its digest there. A model update should change the filename, digest and numerical baseline together. [JPL DE440 distribution](https://ssd.jpl.nasa.gov/ftp/eph/planets/Linux/de440/)
2. Before starting Jupyter or MyST, export `SATKIT_JPLEPHEM_FILE="$SATKIT_DATA/linux_p1550p2650.440"` and `SATKIT_OFFLINE=1`. Pass both variables to the preview and deployment builds. An absolute path makes the choice independent of other installed ephemerides and the notebook's working directory. Start a fresh kernel after changing the selection because SatKit caches the first load in the process.
3. For an air-gapped machine, copy the verified binary from a connected machine or extract it from the pinned wheel above. Check the digest and use the same two runtime settings. If a file is missing or corrupt, report its expected path and point to the setup command. Keep the network operation out of the chapter cells.

## Migrate the Mercury chapter

1. **Capture the legacy example.** Record the fork revision and, if the legacy kernel is cached, save the printed values with the kernel, GM, time scale, origin and axes. Follow the repository's chapter-edit approval rule for implementation. Use the legacy values to explain the origin correction and model change.
2. **Replace the time and ephemeris cells.** Remove `astropy.time.Time`, `solar_system_ephemeris.set("jpl")`, and the `Ephem`, `Mercury`, `Sun`, `Orbit` and `Planes` imports. Keep the earlier timezone-aware `T_eph` (2020-12-08 21:30:00 UTC) and the Standish derivation. Construct `sk.time.from_datetime(T_eph)` once. SatKit evaluates the JPL series in TDB internally. Display `epoch.to_jd(sk.timescale.TDB)` for the Horizons comparison, keeping the original Gregorian JD for the approximation. [SatKit time API](https://satkit.dev/api/time/), [JPL state API](https://satkit.dev/api/jplephem/)
3. **Replace the origin and plane examples.** Use geometric states. Show Mercury and the Sun relative to the solar-system barycenter, then subtract both position and velocity to put the origin at the Sun. Use that state for both element sets. Apply the same passive rotation to both vectors for the fixed J2000 ecliptic. Replace `print(merc_orbit.plane)` with explicit origin and axes labels. The constant obliquity is 84,381.448 arcseconds for this J2000 convention. [Book derivation](../chapters/classical-orbital-elements/orbital-elements-and-the-state-vector.md), [NAIF frame conventions](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/frames.html)
4. **Replace each `Orbit.from_ephem` call.** Supply the solar GM explicitly to `sk.kepler.from_pv`, whose default is Earth's GM. Use the loaded DE440 header's `GMS` (au³/day²) and `AU` (km) to derive m³/s². This preserves the chapter's Sun-only test-particle convention. Format `a / 1000` in km, `eccen` as dimensionless, and `inclination`, `nu`, `argp` and `raan` in degrees. Wrap periodic angles to [0°, 360°). Keep the chapter's symbols and print precision. [SatKit Kepler API](https://satkit.dev/api/kepler/), [JPL constants API](https://satkit.dev/api/jplephem/)
5. **Update comparisons and prose.** Explain why changing axes affects inclination, node and argument of perihelion while preserving size, shape and true anomaly. Compare the ecliptic result to Standish at the book's displayed precision. Update the library links and describe the selected DE440 format. Retain MATLAB's separately identified model and approximate obliquity. For Horizons, select Mercury center `199`, Sun center `500@10`, geometric elements, ICRF with the J2000 ecliptic plane, km and seconds, and the matching TDB instant. Record the service's reported kernel and GM when refreshing the settings and result screenshots. Preserve MyST figure labels and paths. [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html)

The following cells reuse the chapter’s `T_eph` and NumPy import.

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
3. **Replace SPK loading and state selection.** Read the pinned native DE440 through SatKit. For each batch of dates, query the Sun’s barycentric position and velocity once. For the nine solar orbits subtract both Sun vectors from the matching system barycenter. Map the row labeled Earth to `sk.solarsystem.EMB`. For the Moon use `sk.jplephem.geocentric_state(sk.solarsystem.Moon, times)`. Preserve the PCK parser and its existing GM selection. For solar rows sum NAIF ID 10 and the relevant system ID 1–9. For the Moon sum Earth center 399 and Moon 301. Convert the result from km³/s² to m³/s² before calling SatKit. [SatKit state API](https://satkit.dev/api/jplephem/)
4. **Replace the true ecliptic of date.** Use vectorized PyERFA (`import erfa`) on TT dates. For each batch, pass the two-part date `(2400000.5, tt_mjd)` to `erfa.pn06a`. Take nutation in obliquity (`deps`), mean obliquity (`epsa`) and the bias-precession-nutation matrix (`rbpn`) from its outputs. Form `Q = erfa.rx(epsa + deps, rbpn)` and apply `np.einsum("nij,nj->ni", Q, vectors)` to position and velocity separately. This expresses the instantaneous inertial velocity on the chosen axes. Adding a rotating-frame velocity term would change the elements. Check the resulting matrices against Skyfield at both ends and interior dates, including the Earth row whose inclination is close to zero. [ERFA pn06a](https://github.com/liberfa/erfa/blob/master/src/pn06a.c), [Skyfield frame definition](https://rhodesmill.org/skyfield/api-framelib.html)
5. **Replace Skyfield’s elements and unit wrappers.** Process dates in bounded batches (1,024 days worked in the probe). For each pair of rotated vectors, call `sk.kepler.from_pv(r, v, mu=mu_si)`. Average `a`, `periapsis` and `apoapsis` in km, `period` in days, `eccen` as dimensionless and `inclination` in degrees. Weight each day equally, including the short final batch. Compute the velocity column once from `sqrt(mu_km3_s2 / mean_a_km)`. Preserve body order, column order, the existing 12-significant-digit formatter, captions and MyST labels.
6. **Regenerate and review.** Compare all 70 numerical cells to the DE440s reference and report the largest absolute difference per column in its displayed unit. Investigate discrepancies before comparing to the published DE442s rows. For that second comparison, list each changed row and attribute it to the kernel, time convention or frame using the two baselines. Check the mass and radius files separately. Update the [Planetary Parameters source note](../chapters/reference/planetary-parameters.md) to cite SatKit, DE440 and the applicable frame and GM sources, and clarify the Earth row’s barycenter. Retire `de442s.bsp` and `finals2000A.all` from chapter assets after auditing references and recording where to reproduce the old baseline. Keep `gm_Horizons.pck`.

### Table verification on Python 3.15

An offline prototype using SatKit, DE440, PyERFA and the book’s existing GM parser processed 1,096,010 daily states in about six seconds on the test host. Compared with the published DE442s table, the mean semimajor axis shifted by about **+491.25 km for Uranus** and **−232.87 km for Neptune**. The lunar shift was about −0.03 m. Include the outer-planet differences in the implementation review even though the relative changes are small.

Reading the same DE440 model with Skyfield 1.55 and its original frame calculation gave the following maximum absolute differences across all ten rows. The limits apply to the unrounded aggregates and allow for floating-point summation order across platforms.

| Column | Observed maximum difference (rounded up) | Proposed acceptance limit |
| --- | ---: | ---: |
| Semimajor axis, perihelion, aphelion (each) | 0.000022 km | 0.0001 km |
| Period | 4.7 × 10⁻¹⁰ days | 10⁻⁸ days |
| Velocity | 1.3 × 10⁻¹³ km/s | 10⁻¹⁰ km/s |
| Eccentricity | 9.2 × 10⁻¹⁶ | 10⁻¹² |
| Inclination | 8.8 × 10⁻¹¹° | 10⁻⁸° |

## Dependencies, rollout and build checks

1. Add the validated SatKit release to `pyproject.toml`. Remove the poliastro dependency, its workspace source override and stale comment. Retain `plugins/render_svg` when removing the sole vendor workspace member. Repeat the Astropy import audit across chapter cells, notebooks and scripts, then drop the direct Astropy requirement if it has no remaining consumer. Declare the generator’s direct PyERFA dependency. Remove Skyfield once its same-model comparison passes, and check whether any remaining package still requires the separate PyPI packages `jplephem` or `sgp4`. SatKit’s `sk.jplephem` is part of SatKit. Regenerate `uv.lock` on Python 3.15 without a general upgrade. Check that the editable fork and dependencies used only by it disappear. PyPI provides CPython 3.15 wheels for glibc Linux x86-64 and ARM64, Apple silicon and Windows x86-64. Document the source-build or conda-forge route for Intel Macs. [Release files](https://pypi.org/project/satkit/0.24.3/#files), [installation platforms](https://satkit.dev/getting-started/installation/)
2. Once removal is approved, verify the submodule is clean, record its gitlink revision, remove the gitlink and sole `.gitmodules` entry, and remove recursive checkout from `lint.yml`, `pr-publish.yml` and `deploy-book.yml`. Update the workspace descriptions in `AGENTS.md` and `INSTALL.md`. Point the [Pyodide plan](pyodide-support.md) to the native replacement. Browser execution requires a separate compatible wheel and data-access check.
3. From a fresh checkout without initialized submodules, run `uv lock --check` and `uv sync --frozen --python 3.15`. Exercise a cold data setup, a cache hit and an offline run from both the chapter and repository directories. Verify the generator’s documented command from the repository root with the provisioned file. In disposable caches check missing, truncated and wrong-format files. Start a fresh process for each case and confirm the failure identifies the file and the recovery step.
4. Run scoped Markdown and workflow lint, then `uv run --frozen bun run book:build --strict --ci` and `bun run book:check-urls`. Inspect both reference pages for printed units, figures, anchors and working URLs. Run the migrated generator twice in a disposable checkout. Require identical output on the second run and review the first against all three checked-in tables. Search tracked code, notebooks, chapter prose, metadata and the lockfile for both legacy libraries. Confirm that neither is required for a frozen install, a strict build or regeneration. Release the chapter, generator, reviewed tables, lockfile and provisioning changes together so a revert restores a matching set.
