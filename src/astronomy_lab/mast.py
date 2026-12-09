"""Explicit, metadata-only TESS archive discovery."""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from astropy.coordinates import SkyCoord
from astropy import units as u
from astroquery.mast import Observations


def discover(ra, dec, radius=0.01, limit=20, *, client=None):
    """Query a small sky region; return public TESS metadata, not FITS files."""
    if not all(math.isfinite(x) for x in (ra, dec, radius)):
        raise ValueError("Coordinates and radius must be finite")
    if not (0 <= ra < 360 and -90 <= dec <= 90 and 0 < radius <= 0.1):
        raise ValueError("Invalid coordinates or radius (maximum 0.1 degrees)")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    client = Observations if client is None else client
    rows = client.query_criteria(
        coordinates=SkyCoord(ra, dec, unit="deg", frame="icrs"),
        radius=radius * u.deg,
        obs_collection="TESS",
        dataRights="PUBLIC",
    )
    records = []
    for row in rows[:limit]:
        records.append({key: str(row[key]) for key in
                        ("obsid", "obs_id", "dataRights", "t_min", "t_max")
                        if key in rows.colnames})
    return {"archive": "MAST", "mission": "TESS",
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "query": {"ra_deg": ra, "dec_deg": dec, "radius_deg": radius,
                      "frame": "ICRS", "limit": limit},
            "total_matches": len(rows), "observations": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ra", type=float, required=True)
    parser.add_argument("--dec", type=float, required=True)
    parser.add_argument("--radius", type=float, default=0.01)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = discover(args.ra, args.dec, args.radius, args.limit)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
