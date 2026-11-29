# Comparing DE440 and DE442 in SatKit and Skyfield

Run SatKit and Skyfield against each JPL ephemeris using the same dates, reference frame, and gravitational parameters. This reproduces the orbital-elements table calculation as a standalone investigation.

## Results

For each ephemeris, all 70 SatKit and Skyfield table values matched when formatted to 12 significant digits. The table below gives the maximum absolute differences before formatting. The orbital-distance maximum covers the mean semimajor axis, periapsis, and apoapsis columns for all ten bodies. The position and velocity maxima cover individual daily states.

| Ephemeris | Mean orbital distance (mm) | Daily orbital distance (cm) | Daily position (cm) | Daily velocity (m/s) |
| --- | ---: | ---: | ---: | ---: |
| DE440 | 0.95 | 3.15 | 8.35 | 8.88 × 10⁻⁸ |
| DE442 | 1.91 | 3.43 | 8.35 | 8.88 × 10⁻⁸ |

Both packages found the same changes in mean semimajor axis when switching ephemerides, to the precision shown below. JPL refit DE440 with additional observations for DE442, primarily to improve the orbit of the Uranus system barycenter. [JPL DE442 technical notes](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de442_tech-comments.txt)

| Body | DE442 minus DE440 (km) |
| --- | ---: |
| Uranus | −491.251 |
| Neptune | +232.877 |
| Pluto | −6.058 |

A control run fed the exact same Skyfield state vectors to both element solvers. The maximum mean distance differences were still 0.95 mm for DE440 and 1.91 mm for DE442. This confirms the element calculation and averaging can produce millimeter-scale residuals even with shared inputs. The earlier 2.1 cm value came from a comparison in which only the Skyfield workflow rotated the state vectors before calculating the distances.

## Method

- Generate 109,601 daily epochs, inclusive from 1849-12-26 through 2150-01-22. Before 1972, emulate the original timescale by placing each calendar midnight 42.184 s later on the TT scale. Then use UTC midnight. Supply the same floating-point TDB Julian dates to both readers.
- Use geometric states of the nine planetary system barycenters relative to the Sun and of the Moon relative to Earth's center. Both calculations use the same sums of the corresponding gravitational parameters from the book's [Horizons PCK](../chapters/reference/assets/gm_Horizons.pck).
- Use Skyfield's ecliptic-of-date rotation for both sets of position and velocity vectors. Feed each rotated state to the package's built-in element solver, `OsculatingElements` in Skyfield and `kepler.from_pv` in SatKit.
- Average semimajor axis, periapsis, apoapsis, period, eccentricity, and inclination over the daily grid. Calculate the circular speed at the mean semimajor axis. Compare the unrounded means as well as the 12-significant-digit output.

## Reproduce the comparison

Use the [uv script](compare-jpl-ephemerides.py) from the repository root. It declares its Python dependencies inline and was verified on Python 3.15.2. The setup below uses Bash, curl, and GFortran on little-endian Linux. The script uses the full SPKs so the final sample lies within the coverage of both models.

```bash
data="$(mktemp -d)"
naif=https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets
jpl=https://ssd.jpl.nasa.gov/ftp/eph/planets
curl -fSL "$naif/de440.bsp" -o "$data/de440.bsp"
curl -fSL "$naif/de442.bsp" -o "$data/de442.bsp"
curl -fSL "$jpl/Linux/de440/linux_p1550p2650.440" -o "$data/linux_p1550p2650.440"

# Build the native DE442 binary from JPL's complete ASCII coefficient set.
mkdir "$data/de442"
curl -fSL "$jpl/ascii/de442/header.442" -o "$data/de442/header.442"
for year in {1550..2550..100}; do
    curl -fSL "$jpl/ascii/de442/ascp0$year.442" -o "$data/de442/ascp0$year.442" || exit 1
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
```

Check that the converter reports 12,556 records and ends at JD 2688976.50. The script checks the ephemeris identifiers in both readers. The inputs used in the investigation had these SHA-256 digests.

| Input | SHA-256 |
| --- | --- |
| DE440 SPK | `a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5` |
| DE442 SPK | `8d5001fab315eeff222cc51f7cf7ffcdb43fb38fb9ac73ff09e09a5b361fd388` |
| Native DE440 | `29915576d0a6555766b99485ac3056ee415e86df4fce282611c31afb329ad062` |
| Native DE442, converted | `18e6a286d5d0a2dafae0a36ce5152d2d567a35d4e8c7c0a09f6309e936d2c9ea` |
| Horizons PCK | `f3d881e97ad58e6dc5c285d1ad4ce1c03903c574966d29d082a79cac92c8dcac` |

```bash
pck=chapters/reference/assets/gm_Horizons.pck
export SATKIT_OFFLINE=1 OPENBLAS_NUM_THREADS=1
SATKIT_JPLEPHEM_FILE="$data/linux_p1550p2650.440" uv run \
    plans/compare-jpl-ephemerides.py 440 "$data/de440.bsp" "$pck" "$data/results"
SATKIT_JPLEPHEM_FILE="$data/de442/JPLEPH" uv run \
    plans/compare-jpl-ephemerides.py 442 "$data/de442.bsp" "$pck" "$data/results"
```

Each run writes `values_<model>.csv` with the unrounded table values for each reader and the shared-state control, and `daily_max_<model>.csv` with maximum absolute differences over the daily epochs for each body. To compare the table values, match rows by body and subtract corresponding columns. For the model change, subtract DE440 from DE442 within each reader. For the reader difference, subtract Skyfield from SatKit within the same model.

## Data and package contacts

- JPL Solar System Dynamics maintains the native ephemeris archive and the ASCII converter. [JPL SSD contact page](https://ssd.jpl.nasa.gov/contact/)
- JPL NAIF distributes the SPK kernels. [NAIF contact page](https://naif.jpl.nasa.gov/naif/contactinfo.html)
- Package-specific issues can be reported to the respective maintainers. [SatKit issues](https://github.com/ssmichael1/satkit/issues) · [Skyfield issues](https://github.com/skyfielders/python-skyfield/issues)
