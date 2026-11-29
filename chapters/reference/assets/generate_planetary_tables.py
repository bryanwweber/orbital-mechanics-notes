"""Generate the native MyST tables included in Planetary Parameters.

From the book root, run:
    uv run python chapters/reference/assets/generate_planetary_tables.py
"""

import os
import re
from collections.abc import Iterable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from importlib.metadata import PackageNotFoundError, distribution
from io import StringIO
from math import isnan
from numbers import Real
from pathlib import Path
from textwrap import dedent

import numpy as np
import pandas as pd
import pint_pandas
import satkit as sk
from numpy.typing import NDArray
from pint import UnitRegistry, set_application_registry

ASSETS = Path(__file__).resolve().parent


# ERFA v2.0.1, eraPfw06: gamb and phib in arcseconds, constant term first.
# https://github.com/liberfa/erfa/blob/v2.0.1/src/pfw06.c
GAMMA_COEFFICIENTS = (
    -0.052928,
    10.556378,
    0.4932044,
    -0.00031238,
    -0.000002788,
    0.0000000260,
)
PHI_COEFFICIENTS = (
    84381.412819,
    -46.811016,
    0.0511268,
    0.00053289,
    -0.000000440,
    -0.0000000176,
)

type OrbitalRow = tuple[str, float, float, float, float, float, float, float]


def mass_parameters() -> Iterator[tuple[str, float, float, float]]:
    units = UnitRegistry()
    set_application_registry(units)

    object_identifier_map = {
        "GM1": "Mercury",
        "GM2": "Venus",
        "GM3": "Earth",
        "GM4": "Mars",
        "GM5": "Jupiter",
        "GM6": "Saturn",
        "GM7": "Uranus",
        "GM8": "Neptune",
        "GM9": "Pluto",
        "GMS": "Sun",
        "GMM": "Moon",
        "GMB": "Earth-Moon-Barycenter",
    }

    # https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de442_tech-comments.txt
    # Mass parameter (GM) for Sun, Moon, and Planets:
    #           AU**3/DAY**2                    GMSun/GM(I)         KM**3/SEC**2
    data = """\
    Celestial Body;GM_in_au;GM_ratio;GM_in_km
    GMS;2.9591220828406134e-04;1.000000;132712440041.253311
    GM1;4.9125001948893182e-11;6023657.944928;22031.868551
    GM2;7.2434523326441187e-10;408523.718656;324858.592000
    GM3;8.8876924475211348e-10;332946.048742;398600.435544
    GM4;9.5495488297258119e-11;3098703.546737;42828.375816
    GM5;2.8253458252257917e-07;1047.348631;126712764.100000
    GM6;8.4597059933762903e-08;3497.901801;37940584.841800
    GM7;1.2920265649682399e-08;22902.950783;5794556.400000
    GM8;1.5243573478851939e-08;19412.259776;6836527.100580
    GM9;2.1750964648933581e-12;136045556.167353;975.500000
    GMM;1.0931894592103165e-11;27068703.031387;4902.800104
    GMB;8.9970113934421660e-10;328900.559690;403503.235648
    """

    raw_gm_data = pd.read_csv(
        StringIO(dedent(data)),
        sep=";",
        header=0,
        index_col=0,
        engine="c",
        converters={0: lambda x: object_identifier_map[x]},
    ).drop(labels=["Moon", "Earth-Moon-Barycenter"], axis=0)

    gm_data = pd.DataFrame(
        {
            "GM_in_km": pint_pandas.PintArray(
                raw_gm_data["GM_in_km"].values, dtype="pint[km**3/s**2]"
            ),
        },
        index=raw_gm_data.index,
    )

    # Use Pint's CODATA gravitational constant to convert GM to mass.
    gm_data["mass"] = (gm_data["GM_in_km"] / units.gravitational_constant).pint.to("kg")
    gm_data["Mass Fraction [kg/kg]"] = gm_data["mass"] / gm_data["mass"].sum()
    return zip(
        gm_data.index,
        gm_data["GM_in_km"].pint.magnitude,
        gm_data["mass"].pint.magnitude,
        gm_data["Mass Fraction [kg/kg]"].pint.magnitude,
        strict=True,
    )


def radius_parameters() -> Iterator[tuple[str, str | float, str | float, str | float]]:
    # Data source: https://link.springer.com/article/10.1007/s10569-017-9805-5/tables/5
    planet_data = """\
    Planet,Mean radius (km),Equatorial radius (km),Polar radius (km),RMS deviation from spheroid (km),Maximum elevation (km),Maximum depression (km)
    Sun,,695700,,,,
    Mercury,2439.4 ± 0.1,2440.53 ± 0.04,2438.26 ± 0.04,1.0,4.6,2.5
    Venus,6051.8 ± 1.0,6051.8 ± 1.0,6051.8 ± 1.0,1.0,11,2
    Earth,6371.0084 ± 0.0001,6378.1366 ± 0.0001,6356.7519 ± 0.0001,3.57,8.85,11.52
    Mars,3389.50 ± 0.2,3396.19 ± 0.1,3376.20 ± 0.1,3.0,22.64 ± 0.1,7.55 ± 0.1
    #Mars,3389.50 ± 0.2,3396.19 ± 0.1,N 3373.19 ± 0.1,3.0,22.64 ± 0.1,7.55 ± 0.1
    #Mars,3389.50 ± 0.2,3396.19 ± 0.1,S 3379.21 ± 0.1,3.0,22.64 ± 0.1,7.55 ± 0.1
    Jupiter,69911 ± 6,71492 ± 4,66854 ± 10,62.1,31,102
    Saturn,58232 ± 6,60268 ± 4,54364 ± 10,102.9,8,205
    Uranus,25362 ± 7,25559 ± 4,24973 ± 20,16.8,28,0
    Neptune,24622 ± 19,24764 ± 15,24341 ± 30,8.0,14,0
    """  # noqa: E501

    # Data source: https://link.springer.com/article/10.1007/s10569-017-9805-5/tables/6
    moon_data = """\
    Planet,Unnamed: 1,Satellite,Mean radius (km),Subplanetary equatorial radius (km),Along orbit equatorial radius (km),Polar radius (km),RMS deviation from ellipsoid (km),Maximum elevation (km),Maximum depression (km)
    Earth,,Moon,1737.4,Same,Same,Same,2.5,7.5,5.6
    Mars,I,Phobos,11.08 ± 0.04,13.0,11.4,9.1,0.5,,
    Mars,II,Deimos,6.2 ± 0.25,7.8,6.0,5.1,0.2,,
    Jupiter,XVI,Metis,21.5 ± 4,30,20,17,,,
    Jupiter,XV,Adrastea,8.2 ± 4,10,8,7,,,
    Jupiter,V,Amalthea,83.5 ± 3,125,73,64,3.2,,
    Jupiter,XIV,Thebe,49.3 ± 4,58,49,42,,,
    Jupiter,I,Io,1821.49,1829.4,1819.4,1815.7,,13.0,3.0
    Jupiter,II,Europa,1560.8 ± 0.3,1562.6,1560.3,1559.5,0.32,,
    Jupiter,III,Ganymede,2631.2± 1.7,Same,Same,Same,,,
    Jupiter,IV,Callisto,2410.3± 1.5,Same,Same,Same,0.6,,
    Jupiter,XIII,Leda,5,,,,,,
    Jupiter,VI,Himalia,85 ± 10,,,,,,
    Jupiter,X,Lysithea,12,,,,,,
    Jupiter,VII,Elara,40 ± 10,,,,,,
    Jupiter,XII,Ananke,10,,,,,,
    Jupiter,XI,Carme,15,,,,,,
    Jupiter,VIII,Pasiphae,18,,,,,,
    Jupiter,IX,Sinope,14,,,,,,
    Saturn,XVIII,Pan,14.0 ± 1.2,17.2 ± 1.7,15.4 ± 1.2,10.4 ± 0.9,,,
    Saturn,XXXV,Daphnis,3.8 ± 0.8,4.6 ± 0.7,4.5 ± 0.9,2.8 ± 0.8,,,
    Saturn,XV,Atlas,15.1 ± 0.8,20.5 ± 0.9,17.8 ± 0.7,9.4 ± 0.8,,,
    Saturn,XVI,Prometheus,43.1 ± 1.2,68.2 ± 0.8,41.6 ± 1.8,28.2 ± 0.8,,,
    Saturn,XVII,Pandora,40.6 ± 1.5,52.2 ± 1.8,40.8 ± 2.0,31.5 ± 0.9,,,
    Saturn,XI,Epimetheus,58.2 ± 1.2,64.9 ± 1.3,57.3 ± 2.5,53.0 ± 0.5,,,
    Saturn,X,Janus,89.2 ± 0.8,101.7 ± 1.6,93.0 ± 0.7,76.3 ± 0.4,,,
    Saturn,I,Mimas,198.2 ± 0.4,207.8 ± 0.5,196.7 ± 0.5,190.6 ± 0.3,,,
    Saturn,LIII,Aegaeon,0.33 ± 0.06,0.7 ± 0.05,0.25 ± 0.06,0.2 ± 0.08,,,
    Saturn,XXXII,Methone,1.45 ± 0.03,1.94 ± 0.02,1.29 ± 0.04,1.21 ± 0.02,,,
    Saturn,XLIX,Anthe,0.5,,,,,,
    Saturn,XXXIII,Pallene,2.23 ± 0.07,2.88 ± 0.07,2.08 ± 0.07,1.8 ± 0.07,,,
    Saturn,II,Enceladus,252.1 ± 0.2,256.6 ± 0.6,251.4 ± 0.2,248.3 ± 0.2,0.4,,
    Saturn,III,Tethys,531.0 ± 0.6,538.4± 0.3,528.3 ± 1.1,526.3 ± 0.6,,,
    Saturn,XIII,Telesto,12.4 ± 0.4,16.3 ± 0.5,11.8 ± 0.3,9.8 ± 0.3,,,
    Saturn,XIV,Calypso,9.6 ± 0.6,15.3 ± 0.3,9.3 ± 2.2,6.3 ± 0.6,,,
    Saturn,IV,Dione,561.4 ± 0.4,563.4 ± 0.6,561.3 ± 0.5,559.6 ± 0.4,0.5,,
    Saturn,XII,Helene,18.0 ± 0.4,22.5 ± 0.5,19.6 ± 0.3,13.3 ± 0.2,,,
    Saturn,XXXIV,Polydeuces,1.3 ± 0.4,1.5 ± 0.6,1.2 ± 0.4,1.0 ± 0.2,,,
    Saturn,V,Rhea,763.5 ± 0.6,765.0 ± 0.7,763.1 ± 0.6,762.4 ± 0.6,,,
    Saturn,VI,Titan,2575.0,2575.15 ± 0.02,2574.78 ± 0.06,2574.47 ± 0.06,0.26,,
    Saturn,VII,Hyperion,135 ± 4,180.1 ± 2.0,133.0 ± 4.5,102.7 ± 4.5,,,
    Saturn,VIII,Iapetus,734.3 ± 2.8,745.7 ± 2.9,745.7 ± 2.9,712.1 ± 1.6,,,
    Saturn,IX,Phoebe,106.5 ± 0.7,109.4 ± 1.4,108.5 ± 0.6,101.8 ± 0.3,,,
    Uranus,VI,Cordelia,13 ± 2,,,,,,
    Uranus,VII,Ophelia,15 ± 2,,,,,,
    Uranus,VIII,Bianca,21 ± 3,,,,,,
    Uranus,IX,Cressida,31 ± 4,,,,,,
    Uranus,X,Desdemona,27 ± 3,,,,,,
    Uranus,XI,Juliet,42 ± 5,,,,,,
    Uranus,XII,Portia,54 ± 6,,,,,,
    Uranus,XIII,Rosalind,27 ± 4,,,,,,
    Uranus,XIV,Belinda,33 ± 4,,,,,,
    Uranus,XV,Puck,77 ± 51.9,,,,1.9,,
    Uranus,V,Miranda,235.8 ± 0.7,240.4 ± 0.6,234.2 ± 0.9,232.9 ± 1.2,1.6,5.0,8.0
    Uranus,I,Ariel,578.9 ± 0.6,581.1 ± 0.9,577.9 ± 0.6,577.7 ± 1.0,0.9,4.0,4.0
    Uranus,II,Umbriel,584.7 ± 2.8,Same,Same,Same,2.6,,6.0
    Uranus,III,Titania,788.9 ± 1.8,Same,Same,Same,1.3,4.0,
    Uranus,IV,Oberon,761.4 ± 2.6,Same,Same,Same,1.5,12.0,2.0
    Neptune,III,Naiad,29 ± 6,,,,,,
    Neptune,IV,Thalassa,40 ± 8,,,,,,
    Neptune,V,Despina,74 ± 10,,,,,,
    Neptune,VI,Galatea,79 ± 12,,,,,,
    Neptune,VII,Larissa,96 ± 7,104,,89,2.9,6.0,5.0
    Neptune,VIII,Proteus,208 ± 8,218,208,201,7.9,18.0,13.0
    Neptune,I,Triton,1352.6 ± 2.4,,,,,,
    Neptune,II,Nereid,170 ± 25,,,,,,
    """  # noqa: E501

    # Data source: https://link.springer.com/article/10.1007/s10569-017-9805-5/tables/7
    dwarf_data = """\
    Body,Mean radius (km),Radii measured along principal axes.x (km),Radii measured along principal axes.y (km),Radii measured along principal axes.z (km),Unnamed: 5
    #(1) Ceres,470,487.3,487.3,446,(a)
    #(4) Vesta,,289 ± 5,280 ± 5,229 ± 5,
    #(16) Psyche,113 ± 23,139.5 ± 10%,116 ± 10%,94.5 ± 10%,(b)
    #(21) Lutetia,52.5 ± 2.5,62.0 ± 2.5,50.5 ± 2.0,46.5 ± 6.5,
    #(52) Europa,157.5 ± 7,189.5 ± 16,165 ± 8,124.5 ± 10,
    #(243) Ida,15.65 ± 0.6,26.8,12.0,7.6,
    #(253) Mathilde,26.5 ± 1.3,33,24,23,
    #(433) Eros,8.45 ± 0.02,17.0,5.5,5.5,
    #(511) Davida,150,180,147,127,(c)
    #(951) Gaspr,6.1 ± 0.4,9.1,5.2,4.4,
    #(2867) Šteins,2.70,3.24,2.73,2.04,
    #(4179) Toutatis,,2.13,1.015,0.85,
    #(25143) Itokawa,,0.268,0.147,0.104,
    (134340) Pluto,1188.3 ± 1.6,1188.3 ± 1.6,1188.3 ± 1.6,1188.3 ± 1.6,
    (134340) Pluto: I Charon,606.0 ± 1.0,Same,Same,Same,
    1P/Halley,,8.0 ± 0.5,4.0 ± 0.25,4.0 ± 0.25,
    9P/Tempel 1,3.0 ± 0.1,3.7,2.5,,(d)
    19P/Borrelly,4.22 ± 0.05,3.5 ± 0.2,–,–,(e)
    67P/Churyumov–Gerasimenko,1.65,2.40,1.55,1.20,(f)
    81P/Wild 2,1.975,2.7,1.9,1.5,
    103P/Hartley 2,0.58,0.34,1.16,1.16,(g)
    """  # noqa: E501, RUF001

    planets_df = pd.read_csv(
        StringIO(dedent(planet_data)), sep=",", header=0, index_col=0, comment="#"
    )

    moon_df = pd.read_csv(
        StringIO(dedent(moon_data)),
        sep=",",
        header=0,
        index_col=2,
        nrows=1,
        dtype=object,
    )

    dwarf_df = pd.read_csv(
        StringIO(dedent(dwarf_data)),
        sep=",",
        header=0,
        index_col=0,
        nrows=1,
        comment="#",
        converters={0: lambda x: x.split()[1]},
    )

    all_planets_df = pd.concat(
        [
            planets_df[
                ["Mean radius (km)", "Equatorial radius (km)", "Polar radius (km)"]
            ],
            dwarf_df["Mean radius (km)"],
            moon_df["Mean radius (km)"],
        ]
    )
    return all_planets_df.itertuples(name=None)


def parse_pck_file(filename: Path) -> dict[int | None, float]:
    m = re.compile(
        r"^\s+BODY(?P<identifier>\d+)_GM\s+=\s+\(\s*(?P<value>[\d.E+-]+)\s*\)$"
    )
    GM_dict: dict[int | None, float] = {None: 0.0}
    identifier_int = 0
    lines = filename.read_text().splitlines()
    start_processing = False
    for line in lines:
        if not line.strip():
            continue
        if "begindata" in line:
            start_processing = True
            continue
        if "begintext" in line and start_processing:
            break
        if not start_processing:
            continue
        mat = m.search(line)
        if mat is not None:
            identifier = mat.group("identifier")
            value = mat.group("value")
            if isinstance(value, str) and isinstance(identifier, str):
                identifier_int = int(identifier)
                GM_dict[identifier_int] = float(value)
            else:
                raise ValueError(value)

    return GM_dict


def daily_epochs() -> Iterator[sk.time]:
    day = datetime(1849, 12, 26, tzinfo=UTC)
    while day <= datetime(2150, 1, 22, tzinfo=UTC):
        if day.year < 1972:
            # Skyfield 1.55 extended its first TAI - UTC offset (10 s) backward.
            # Add TT - TAI (32.184 s) to reproduce the published sampling grid.
            # https://github.com/skyfielders/python-skyfield/blob/1.55/skyfield/timelib.py#L116-L127
            yield sk.time.from_jd(
                day.toordinal() + 1721424.5, sk.timescale.TT
            ) + sk.duration.from_seconds(42.184)
        else:
            yield sk.time.from_datetime(day)
        day += timedelta(days=1)


def ecliptic_poles(epochs: Sequence[sk.time]) -> NDArray[np.float64]:
    # IAU 2006 Fukushima-Williams bias and precession (ERFA pfw06).
    centuries = (
        np.array([t.to_mjd(sk.timescale.TT) for t in epochs]) - 51544.5
    ) / 36525
    gamma_arcsec = np.polynomial.polynomial.polyval(centuries, GAMMA_COEFFICIENTS)
    phi_arcsec = np.polynomial.polynomial.polyval(centuries, PHI_COEFFICIENTS)
    gamma = np.deg2rad(gamma_arcsec / 3600)
    phi = np.deg2rad(phi_arcsec / 3600)
    return np.column_stack(
        (np.sin(phi) * np.sin(gamma), -np.sin(phi) * np.cos(gamma), np.cos(phi))
    )


def orbital_elements() -> list[OrbitalRow]:
    try:
        kernel = distribution("satkit-data").locate_file(
            "satkit_data/data/linux_p1550p2650.440"
        )
        os.environ["SATKIT_JPLEPHEM_FILE"] = str(kernel.resolve(strict=True))
    except (PackageNotFoundError, FileNotFoundError) as exc:
        raise RuntimeError(
            "Restore the satkit-data DE440 file with "
            "uv sync --frozen --reinstall-package satkit-data"
        ) from exc
    # JPL Horizons publishes these GMs for osculating elements:
    # https://ssd.jpl.nasa.gov/ftp/xfr/gm_Horizons.pck
    # This snapshot already uses DE440/441 and satellite-system solutions.
    # Refresh it when adopting revised GMs and regenerate the table together.
    gm = parse_pck_file(ASSETS / "gm_Horizons.pck")
    epochs = list(daily_epochs())
    poles = ecliptic_poles(epochs)
    sun_states = np.array(
        [sk.jplephem.barycentric_state(sk.solarsystem.Sun, t) for t in epochs]
    )
    rows = []
    for name, body, naif_id in (
        ("Mercury", sk.solarsystem.Mercury, 1),
        ("Venus", sk.solarsystem.Venus, 2),
        ("Earth", sk.solarsystem.EMB, 3),
        ("Moon", sk.solarsystem.Moon, 301),
        ("Mars", sk.solarsystem.Mars, 4),
        ("Jupiter", sk.solarsystem.Jupiter, 5),
        ("Saturn", sk.solarsystem.Saturn, 6),
        ("Uranus", sk.solarsystem.Uranus, 7),
        ("Neptune", sk.solarsystem.Neptune, 8),
        ("Pluto", sk.solarsystem.Pluto, 9),
    ):
        if name == "Moon":
            states = np.array([sk.jplephem.geocentric_state(body, t) for t in epochs])
            mu = gm[399] + gm[naif_id]
        else:
            states = (
                np.array([sk.jplephem.barycentric_state(body, t) for t in epochs])
                - sun_states
            )
            mu = gm[10] + gm[naif_id]

        normals = np.cross(states[:, 0], states[:, 1])
        inclinations = np.arctan2(
            np.linalg.norm(np.cross(normals, poles), axis=1),
            np.sum(normals * poles, axis=1),
        )
        elements = [sk.kepler.from_pv(r, v, mu=mu * 1e9) for r, v in states]
        a = np.mean([el.a for el in elements]) / 1000
        rows.append(
            (
                name,
                a,
                np.mean([el.periapsis for el in elements]) / 1000,
                np.mean([el.apoapsis for el in elements]) / 1000,
                np.mean([el.period for el in elements]) / 86400,
                np.sqrt(mu / a),
                np.mean([el.eccen for el in elements]),
                np.degrees(np.mean(inclinations)),
            )
        )
    return rows


def format_cell(value: object) -> str:
    if value is None or (isinstance(value, Real) and isnan(value)):
        return "—"
    if isinstance(value, Real):
        return format(value, ".12g")
    return str(value).replace("|", r"\|")


def write_table(
    label: str, caption: str, headings: Sequence[str], rows: Iterable[Sequence[object]]
) -> None:
    body = [
        f":::{{table}} {caption}",
        f":name: tab:{label}",
        "",
        "| " + " | ".join(headings) + " |",
        "| " + " | ".join(["---"] * len(headings)) + " |",
    ]
    body.extend("| " + " | ".join(map(format_cell, row)) + " |" for row in rows)
    (ASSETS / f"{label}.md").write_text("\n".join([*body, ":::", ""]), encoding="utf-8")


def main() -> None:
    orbits = orbital_elements()
    write_table(
        "planetary-mass-parameters",
        "Mass, gravitational parameter, and mass fraction of the Sun, planets, "
        "and other solar system bodies",
        (
            "Celestial body",
            "μ [km<sup>3</sup>/s<sup>2</sup>]",
            "Mass [kg]",
            "Mass Fraction [kg/kg]",
        ),
        mass_parameters(),
    )
    write_table(
        "planetary-radius-parameters",
        "Radial parameters for objects in the Solar System. The gas giants assume "
        "a surface at the 1-bar pressure altitude.",
        (
            "Celestial body",
            "Mean radius (km)",
            "Equatorial radius (km)",
            "Polar radius (km)",
        ),
        radius_parameters(),
    )
    write_table(
        "planetary-orbital-elements",
        "Orbital elements for objects in the Solar System. The values for the Moon "
        "are relative to Earth; all other values are relative to the Sun.",
        (
            "Celestial body",
            "Semi-Major Axis (km)",
            "Perihelion (km)",
            "Aphelion (km)",
            "Period (days)",
            "Velocity (km/s)",
            "Eccentricity",
            "Inclination (degrees)",
        ),
        orbits,
    )


if __name__ == "__main__":
    main()
