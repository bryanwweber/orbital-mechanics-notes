# /// script
# requires-python = ">=3.15,<3.16"
# dependencies = [
#     "jplephem==2.24",
#     "numpy==2.5.4",
#     "satkit==0.24.3",
#     "skyfield==1.55",
# ]
# ///
"""Generate independent SatKit and Skyfield results and compare saved outputs."""

import argparse
import csv
import re
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np

START = date(1849, 12, 26).toordinal()
STOP = date(2150, 1, 22).toordinal()
BODIES = (
    ("Mercury", 1, 10),
    ("Venus", 2, 10),
    ("Earth-Moon barycenter", 3, 10),
    ("Moon", 301, 399),
    ("Mars", 4, 10),
    ("Jupiter", 5, 10),
    ("Saturn", 6, 10),
    ("Uranus", 7, 10),
    ("Neptune", 8, 10),
    ("Pluto", 9, 10),
)
DAILY_COLUMNS = (
    "a_km",
    "periapsis_km",
    "apoapsis_km",
    "period_days",
    "eccentricity",
    "inclination_deg",
)
MODES = ("calendar", "tdb-midnight")


def parse_gm(path):
    data = path.read_text().split(r"\begindata", 1)[1].split(r"\begintext", 1)[0]
    return {
        int(body): float(value)
        for body, value in re.findall(
            r"^\s+BODY(\d+)_GM\s+=\s+\(\s*([\d.E+-]+)\s*\)$", data, re.MULTILINE
        )
    }


def satkit_results(model, mode, ordinals, gm):
    import satkit as sk

    assert sk.jplephem.consts("DENUM") == model
    if mode == "tdb-midnight":
        times = [
            sk.time.from_jd(int(day) + 1721424.5, sk.timescale.TDB) for day in ordinals
        ]
    else:
        times = []
        for ordinal in ordinals:
            day = date.fromordinal(int(ordinal))
            if day.year < 1972:
                midnight = sk.time.from_jd(int(ordinal) + 1721424.5, sk.timescale.TT)
                times.append(midnight + sk.duration.from_seconds(42.184))
            else:
                midnight = datetime(day.year, day.month, day.day, tzinfo=UTC)
                times.append(sk.time.from_datetime(midnight))

    sun = sk.jplephem.barycentric_state(sk.solarsystem.Sun, times)
    for name, target, center in BODIES:
        if target == 301:
            r, v = sk.jplephem.geocentric_state(sk.solarsystem.Moon, times)
        else:
            body = sk.solarsystem.EMB if target == 3 else getattr(sk.solarsystem, name)
            pos, vel = sk.jplephem.barycentric_state(body, times)
            r, v = pos - sun[0], vel - sun[1]
        if gm is None:
            yield name, r / 1000, v / 1000, None
            continue
        mu = (gm[target] + gm[center]) * 1e9
        elements = (sk.kepler.from_pv(p, q, mu=mu) for p, q in zip(r, v, strict=True))
        daily = np.array(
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
        yield name, r / 1000, v / 1000, daily


def skyfield_results(model, mode, ordinals, gm, spk, matched_coefficients):
    from skyfield.api import load, load_file
    from skyfield.elementslib import osculating_elements_of

    ts = load.timescale()
    if mode == "tdb-midnight":
        times = ts.tdb_jd(ordinals + 1721424.5)
    else:
        days = [date.fromordinal(int(day)) for day in ordinals]
        year, month, day = np.array([(d.year, d.month, d.day) for d in days]).T
        times = ts.utc(year, month, day)

    with closing(load_file(str(spk))) as kernel:
        source = (
            f"NATIVE-DE{model}" if matched_coefficients else f"DE-0{model}LE-0{model}"
        )
        assert all(s.spk_segment.source == source.encode() for s in kernel.segments)
        segments = {(s.center, s.target): s for s in kernel.segments}
        for name, target, center in BODIES:
            if matched_coefficients and target == 301:
                state = segments[center, target].at(times)
            else:
                state = (kernel[target] - kernel[center]).at(times)
            if gm is None:
                yield name, state.xyz.km.T, state.velocity.km_per_s.T, None
                continue
            o = osculating_elements_of(state, gm_km3_s2=gm[target] + gm[center])
            daily = np.column_stack(
                (
                    o.semi_major_axis.km,
                    o.periapsis_distance.km,
                    o.apoapsis_distance.km,
                    o.period_in_days,
                    o.eccentricity,
                    o.inclination.degrees,
                )
            )
            yield name, state.xyz.km.T, state.velocity.km_per_s.T, daily


def generate(args, ordinals, gm):
    if args.command == "satkit":
        results = satkit_results(args.model, args.mode, ordinals, gm)
    else:
        results = skyfield_results(
            args.model, args.mode, ordinals, gm, args.spk, args.matched_coefficients
        )
    path = args.output / f"{args.model}_{args.mode}_{args.command}"
    path.mkdir(exist_ok=True)
    for name, r, v, daily in results:
        arrays = {"ordinals": ordinals, "r": r, "v": v}
        if daily is not None:
            arrays["daily"] = daily
        np.savez(path / f"{name}.npz", **arrays)
        print(args.command, args.mode, name, flush=True)


def compare(args, ordinals, gm):
    mean_rows, state_rows, daily_rows = [], [], []
    for name, target, center in BODIES:
        means, states, elements = [], [], []
        for reader in ("satkit", "skyfield"):
            path = args.output / f"{args.model}_{args.mode}_{reader}" / f"{name}.npz"
            with np.load(path) as data:
                np.testing.assert_array_equal(data["ordinals"], ordinals)
                states.append((data["r"], data["v"]))
                if gm is not None:
                    elements.append(data["daily"])
                    base = data["daily"].mean(axis=0)
                    means.append([*base, np.sqrt((gm[target] + gm[center]) / base[0])])
        for quantity, a, b in zip(("position_m", "velocity_m_s"), *states, strict=True):
            norms = np.linalg.norm(a - b, axis=1) * 1000
            index = norms.argmax()
            state_rows.append(
                (
                    name,
                    quantity,
                    norms[index],
                    np.sqrt(np.mean(norms**2)),
                    np.percentile(norms, 95),
                    date.fromordinal(int(ordinals[index])),
                )
            )
        if gm is None:
            continue
        for quantity, a, b in zip(
            (*DAILY_COLUMNS, "circular_speed_km_s"), *means, strict=True
        ):
            mean_rows.append(
                (name, quantity, a, b, a - b, format(a, ".12g") == format(b, ".12g"))
            )
        for quantity, residual in zip(
            DAILY_COLUMNS, (elements[0] - elements[1]).T, strict=True
        ):
            errors = np.abs(residual)
            index = errors.argmax()
            daily_rows.append(
                (
                    name,
                    quantity,
                    errors[index],
                    np.sqrt(np.mean(errors**2)),
                    np.percentile(errors, 95),
                    date.fromordinal(int(ordinals[index])),
                )
            )
    summary_columns = ("body", "quantity", "max_abs", "rms", "p95_abs", "peak_date")
    for label, columns, rows in (
        (
            "means",
            (
                "body",
                "quantity",
                "satkit",
                "skyfield",
                "satkit_minus_skyfield",
                "match_12_digits",
            ),
            mean_rows,
        ),
        ("states", summary_columns, state_rows),
        ("daily_elements", summary_columns, daily_rows),
    ):
        if not rows:
            continue
        with (args.output / f"{args.model}_{args.mode}_{label}.csv").open(
            "w", newline=""
        ) as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("satkit", "skyfield", "compare"))
    parser.add_argument("model", type=int, choices=(440, 442))
    parser.add_argument("mode", choices=MODES)
    parser.add_argument(
        "--pck", type=Path, help="also calculate elements using this GM file"
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--spk", type=Path)
    parser.add_argument(
        "--matched-coefficients",
        action="store_true",
        help="Skyfield SPK is the bitwise-verified repackaging of the native DE file",
    )
    args = parser.parse_args()
    if args.command == "skyfield" and args.spk is None:
        parser.error("the skyfield command requires --spk")
    args.output.mkdir(parents=True, exist_ok=True)
    ordinals = np.arange(START, STOP + 1)
    gm = parse_gm(args.pck) if args.pck else None
    if args.command == "compare":
        compare(args, ordinals, gm)
    else:
        generate(args, ordinals, gm)


if __name__ == "__main__":
    main()
