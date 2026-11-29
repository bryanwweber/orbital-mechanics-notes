# /// script
# requires-python = ">=3.15,<3.16"
# dependencies = ["jplephem==2.24", "numpy==2.5.4"]
# ///
"""Losslessly repackage native JPL DE Cartesian series as SPK type 2."""

import argparse
import csv
import struct
from pathlib import Path

import numpy as np
from jplephem.daf import DAF, FTPSTR
from jplephem.spk import SPK

PAIRS = (*((0, target) for target in range(1, 10)), (399, 301), (0, 10))
SECONDS_PER_DAY = 86400
J2000 = 2451545.0


def native_layout(path):
    with path.open("rb") as stream:
        header = stream.read(2844)
    if not header.startswith(b"JPL Planetary Ephemeris DE"):
        raise ValueError("expected a little-endian native JPL DE binary")
    model = int(header[26:29])
    start, stop, step = struct.unpack_from("<3d", header, 2652)
    count = int((stop - start) / step)
    width, remainder = divmod(path.stat().st_size, count + 2)
    if remainder or width % 8 or start + count * step != stop:
        raise ValueError("native DE file size does not match its epoch range")
    table = np.memmap(
        path, mode="r", dtype="<f8", offset=2 * width, shape=(count, width // 8)
    )
    edges = start + np.arange(count + 1) * step
    np.testing.assert_array_equal(table[:, 0], edges[:-1])
    np.testing.assert_array_equal(table[:, 1], edges[1:])
    return model, start, stop, step, header, table


def native_segments(layout):
    _, _, _, step, header, table = layout
    for i, pair in enumerate(PAIRS):
        pointer, degree_count, subdivisions = struct.unpack_from(
            "<3i", header, 2696 + 12 * i
        )
        width = degree_count * 3
        series = table[:, pointer - 1 : pointer - 1 + width * subdivisions]
        yield pair, step / subdivisions, series.reshape(-1, 3, degree_count)


def write_spk(output, layout):
    model, start, stop, _, _, _ = layout
    initial = (start - J2000) * SECONDS_PER_DAY
    final = (stop - J2000) * SECONDS_PER_DAY
    with output.open("x+b") as stream:
        stream.write(
            struct.pack(
                "<8sII60sIII8s603s28s297s",
                b"DAF/SPK ",
                2,
                6,
                b"Native JPL DE Cartesian coefficients".ljust(60),
                2,
                2,
                385,
                b"LTL-IEEE",
                b"",
                FTPSTR,
                b"",
            )
        )
        stream.write(b"\0" * 2048)
        stream.flush()
        daf = DAF(stream)
        for (center, target), days, coeff in native_segments(layout):
            interval = days * SECONDS_PER_DAY
            count = len(coeff)
            width = 2 + 3 * coeff.shape[2]
            data = np.empty(count * width + 4, dtype="<f8")
            records = data[:-4].reshape(count, width)
            records[:, 0] = initial + (np.arange(count) + 0.5) * interval
            records[:, 1] = interval / 2
            records[:, 2:] = coeff.reshape(count, -1)
            data[-4:] = initial, interval, width, count
            daf.add_array(
                f"NATIVE-DE{model}".encode(),
                (initial, final, target, center, 1, 2),
                data,
            )


def verify_spk(output, layout, audit):
    _, start, stop, _, _, _ = layout
    with SPK.open(output) as kernel, audit.open("w", newline="") as stream:
        assert set(kernel.pairs) == set(PAIRS)
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (
                "center",
                "target",
                "interval_days",
                "records",
                "coefficients",
                "bitwise_differences",
            )
        )
        for pair, days, native in native_segments(layout):
            segment = kernel.pairs[pair]
            first, interval, spk = segment.load_array()
            assert (segment.data_type, segment.frame) == (2, 1)
            assert (first, interval, segment.end_jd) == (start, days, stop)
            np.testing.assert_array_equal(
                native.view("<u8"), spk.swapaxes(0, 1).view("<u8")
            )
            writer.writerow((*pair, days, len(native), native.size, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("spk", type=Path)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    layout = native_layout(args.native)
    write_spk(args.spk, layout)
    verify_spk(args.spk, layout, args.audit)


if __name__ == "__main__":
    main()
