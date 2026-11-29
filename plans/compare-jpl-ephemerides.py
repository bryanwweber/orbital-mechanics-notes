# /// script
# requires-python = ">=3.15,<3.16"
# dependencies = [
#     "jplephem==2.24",
#     "numpy==2.5.4",
#     "satkit==0.24.3",
#     "skyfield==1.55",
# ]
# ///
"""Compare SatKit and Skyfield on a shared epoch grid for one JPL model."""

import argparse
import csv
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import satkit as sk
from skyfield.api import load, load_file
from skyfield.elementslib import OsculatingElements
from skyfield.framelib import ecliptic_frame
from skyfield.units import Distance, Velocity


def daily_epochs() -> Iterator[sk.time]:
    day = datetime(1849, 12, 26, tzinfo=UTC)
    last_day = datetime(2150, 1, 22, tzinfo=UTC)
    while day <= last_day:
        if day.year < 1972:
            # Reproduce Skyfield 1.55's historical convention: TAI minus UTC is
            # 10 s before the first leap second, and TT minus TAI is 32.184 s.
            yield sk.time.from_jd(
                day.toordinal() + 1721424.5, sk.timescale.TT
            ) + sk.duration.from_seconds(42.184)
        else:
            yield sk.time.from_datetime(day)
        day += timedelta(days=1)


def read_gravitational_parameters(path: Path) -> dict[int, float]:
    data = path.read_text().split(r"\begindata", 1)[1].split(r"\begintext", 1)[0]
    return {
        int(body): float(value)
        for body, value in re.findall(
            r"^\s+BODY(\d+)_GM\s+=\s+\(\s*([\d.E+-]+)\s*\)$", data, re.MULTILINE
        )
    }


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("model", type=int, choices=(440, 442))
parser.add_argument("spk", type=Path, help="full JPL SPK for Skyfield")
parser.add_argument("pck", type=Path, help="book's gm_Horizons.pck file")
parser.add_argument("output_dir", type=Path)
args = parser.parse_args()
args.output_dir.mkdir(parents=True, exist_ok=True)

columns = (
    "a_km",
    "periapsis_km",
    "apoapsis_km",
    "period_days",
    "circular_speed_km_s",
    "eccentricity",
    "inclination_deg",
)
assert sk.jplephem.consts("DENUM") == args.model
kernel = load_file(str(args.spk))
assert all(
    s.spk_segment.source == f"DE-0{args.model}LE-0{args.model}".encode()
    for s in kernel.segments
)
epochs = list(daily_epochs())
jd_tdb = np.array([t.to_jd(sk.timescale.TDB) for t in epochs])
sat_times = [sk.time.from_jd(jd, sk.timescale.TDB) for jd in jd_tdb]
sky_times = load.timescale().tdb_jd(jd_tdb)
rotation = ecliptic_frame.rotation_at(sky_times)
gm = read_gravitational_parameters(args.pck)
sun = sk.jplephem.barycentric_state(sk.solarsystem.Sun, sat_times)


def sat_elements(r, v, mu):
    elements = [
        sk.kepler.from_pv(pos * 1000, vel * 1000, mu=mu * 1e9)
        for pos, vel in zip(r, v, strict=True)
    ]
    return np.array(
        [
            (
                o.a / 1000,
                o.periapsis / 1000,
                o.apoapsis / 1000,
                o.period / 86400,
                o.eccen,
                np.degrees(o.inclination),
            )
            for o in elements
        ]
    )


def sky_elements(r, v, mu):
    o = OsculatingElements(Distance(km=r.T), Velocity(km_per_s=v.T), sky_times, mu)
    return np.column_stack(
        (
            o.semi_major_axis.km,
            o.periapsis_distance.km,
            o.apoapsis_distance.km,
            o.period_in_days,
            o.eccentricity,
            o.inclination.degrees,
        )
    )


def aggregate(values, mu):
    a, peri, apo, period, e, incl = np.mean(values, axis=0)
    return a, peri, apo, period, np.sqrt(mu / a), e, incl


def rotate(vectors):
    return [np.einsum("ijk,kj->ki", rotation, vec, optimize=True) for vec in vectors]


names = (
    "Mercury",
    "Venus",
    "Earth",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
)
bodies = [
    (
        name,
        target,
        10,
        sk.solarsystem.EMB if target == 3 else getattr(sk.solarsystem, name),
    )
    for target, name in enumerate(names, 1)
]
bodies.insert(3, ("Moon", 301, 399, sk.solarsystem.Moon))
rows, diagnostics = [], []
for name, target, center, body in bodies:
    sky = (kernel[target] - kernel[center]).at(sky_times)
    sky_state = (sky.xyz.km.T, sky.velocity.km_per_s.T)
    if target == 301:
        sat_state = tuple(
            vec / 1000 for vec in sk.jplephem.geocentric_state(body, sat_times)
        )
    else:
        sat_state = tuple(
            (vec - solar) / 1000
            for vec, solar in zip(
                sk.jplephem.barycentric_state(body, sat_times), sun, strict=True
            )
        )
    mu = gm[target] + gm[center]
    sky_rotated = rotate(sky_state)
    sat_rotated = rotate(sat_state)
    sky_daily = sky_elements(*sky_rotated, mu)
    sat_daily = sat_elements(*sat_rotated, mu)
    shared_daily = sat_elements(*sky_rotated, mu)
    for reader, daily in (
        ("Skyfield", sky_daily),
        ("SatKit", sat_daily),
        ("SatKit on Skyfield states", shared_daily),
    ):
        rows.append((args.model, name, reader, *aggregate(daily, mu)))
    dr, dv = (
        np.linalg.norm(a - b, axis=1) * 1000
        for a, b in zip(sat_state, sky_state, strict=True)
    )
    diagnostics.append(
        (
            args.model,
            name,
            dr.max(),
            dv.max(),
            *np.max(np.abs(sat_daily - sky_daily), axis=0),
        )
    )
    print(args.model, name, flush=True)
for label, header, data in (
    ("values", ("model", "body", "reader", *columns), rows),
    (
        "daily_max",
        (
            "model",
            "body",
            "position_m",
            "velocity_m_s",
            *[c for c in columns if c != "circular_speed_km_s"],
        ),
        diagnostics,
    ),
):
    with (args.output_dir / f"{label}_{args.model}.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(data)
