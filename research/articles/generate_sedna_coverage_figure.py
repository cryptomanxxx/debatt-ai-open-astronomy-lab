"""Reproduce the draft's cover from archived metadata, not FITS pixels.
Requires numpy and matplotlib. No network access.
Run: python research/articles/generate_sedna_coverage_figure.py
"""
import base64
import hashlib
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ARCHIVES = {
    "001": ("6f3c9702067bc672848026787c3584701e66f0d1960a4e2ceb2c2e91a6dcc5ed", "horizons"),
    "002": ("8590fcb14e4dd9eced0523ae87bfeaaadd99b661c6a3511805f8b8050d003a1e", "mast"),
}


def read_archive(id):
    digest, kind = ARCHIVES[id]
    raw = base64.b64decode((ROOT / "research/archive" / f"experiment-{id}" / "original.zip.b64").read_text())
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Archive {id} hash mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return json.loads(archive.read(f"responses/{kind}.json"))


def unit(ra, dec):
    a, d = np.radians(ra), np.radians(dec)
    return np.column_stack((np.cos(d)*np.cos(a), np.cos(d)*np.sin(a), np.sin(d)))


def normalized(v):
    return v / np.linalg.norm(v)


def main():
    ephem = read_archive("001")["result"].split("$$SOE")[1].split("$$EOE")[0]
    dates, radec = [], []
    for line in ephem.strip().splitlines():
        day, time, h, m, s, d, dm, ds = line.split()
        dates.append(datetime.strptime(day + " " + time, "%Y-%b-%d %H:%M"))
        dec = (-1 if d.startswith("-") else 1) * (abs(float(d)) + float(dm)/60 + float(ds)/3600)
        radec.append((15*(float(h) + float(m)/60 + float(s)/3600), dec))
    mjd = np.array([(d - datetime(1858, 11, 17)).total_seconds()/86400 for d in dates])
    obs, = read_archive("002")["data"]
    if str(obs["obsid"]) != "61577643" or obs["obs_id"] != "tess-s0005-1-4":
        raise ValueError("Unexpected observation")
    coords = np.array(obs["s_region"].split()[1:], dtype=float).reshape(-1, 2)
    if not np.array_equal(coords[0], coords[-1]):
        raise ValueError("Expected closed polygon")
    vertices = unit(*coords[:-1].T)
    track = unit(*np.array(radec).T)
    center = normalized(vertices.mean(axis=0))
    normals = np.array([normalized(np.cross(v, w)) for v, w in zip(vertices, np.roll(vertices, -1, axis=0))])
    normals *= np.sign(normals @ center)[:, None]
    if np.min(vertices @ normals.T) < -1e-10:
        raise ValueError("Expected convex polygon")
    distances = track @ normals.T
    inside = (distances >= 0).all(axis=1)
    time = (mjd >= obs["t_min"]) & (mjd <= obs["t_max"])
    count = int((inside & time).sum())
    clearance = np.degrees(np.arcsin(np.clip(distances, -1, 1))).min()
    if (len(track), int(inside.sum()), count) != (27, 27, 26) or abs(clearance - 2.956) > .001:
        raise ValueError("Result differs from archived preflight")

    east = normalized(np.cross([0, 0, 1], center))
    north = np.cross(center, east)
    def project(v):
        # Gnomonic tangent plane: great circles project to straight lines.
        return np.degrees(np.column_stack((v @ east, v @ north)) / (v @ center)[:, None])
    poly = project(np.vstack([vertices, vertices[0]]))
    xy = project(track)

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": "#e6f4ff",
                         "axes.labelcolor": "#c7d9ed", "xtick.color": "#92abc5", "ytick.color": "#92abc5",
                         "axes.edgecolor": "#34506b", "font.size": 11})
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="#071321")
    fig.text(.06, .925, "OPEN ASTRONOMY LAB", fontsize=14, fontweight="bold", color="#6bd8ef")
    fig.text(.06, .84, "Sedna i TESS observationsområde", fontsize=32, fontweight="bold")
    fig.text(.06, .79, "Förstudie med arkiverade positions- och observationsmetadata  ·  15 nov–11 dec 2018",
             fontsize=13, color="#a6c2da")
    ax = fig.add_axes([.09, .17, .50, .56], facecolor="#0b1c2d")
    ax.fill(poly[:,0], poly[:,1], color="#164966", alpha=.55)
    ax.plot(poly[:,0], poly[:,1], color="#6bd8ef", lw=2)
    ax.plot(xy[:,0], xy[:,1], color="#f0c478", lw=1.5)
    ax.scatter(*xy[time].T, s=22, color="#ffe09b", zorder=4)
    ax.scatter(*xy[~time].T, s=45, facecolor="#0b1c2d", edgecolor="#ff9c79", zorder=5)
    ax.annotate("Beräknad bana", xy=xy[len(xy)//2], xytext=(xy[0,0]+1.5,xy[0,1]+2.5),
                arrowprops=dict(arrowstyle="->", color="#ffe09b"), color="#ffe09b", fontsize=12)
    ax.text(.03,.94,"TESS · sektor 5, kamera 1, CCD 4", transform=ax.transAxes, fontsize=11, color="#c7d9ed")
    ax.set_aspect("equal")
    ax.set_xlabel("Tangentplan, x (grader)")
    ax.set_ylabel("Tangentplan, y (grader)")
    ax.grid(color="#34506b", alpha=.35)
    ax.margins(.12)
    ax.invert_xaxis()

    fig.text(.65, .66, "26 / 27", fontsize=63, fontweight="bold", color="#ffe09b")
    fig.text(.655, .585, "positioner inom både katalogfält\noch tidsintervall", fontsize=16, linespacing=1.4)
    inset = fig.add_axes([.66, .22, .27, .30], facecolor="#0b1c2d")
    ra, dec = np.array(radec).T
    inset.plot(ra, dec, color="#ffe09b", lw=1.3, alpha=.7)
    inset.scatter(ra[time], dec[time], s=18, color="#ffe09b")
    inset.scatter(ra[~time], dec[~time], s=48, facecolor="#0b1c2d", edgecolor="#ff9c79")
    inset.annotate("15 nov", (ra[0], dec[0]), xytext=(-10,-16), textcoords="offset points", color="#ff9c79")
    inset.annotate("11 dec", (ra[-1],dec[-1]), xytext=(6,6), textcoords="offset points", color="#ffe09b")
    inset.set_title("Förstorad beräknad bana", loc="left", fontsize=11, color="#c7d9ed")
    inset.set_xlabel("Rektascension (°)", fontsize=10)
    inset.set_ylabel("Deklination (°)", fontsize=10)
    inset.ticklabel_format(useOffset=False)
    inset.invert_xaxis()
    inset.grid(color="#34506b", alpha=.35)
    fig.text(.06,.065,"METADATAANALYS – INGEN DETEKTION", fontsize=13, color="#ffb799", fontweight="bold")
    fig.text(.06,.035,"Källor: NASA/JPL Horizons (TESS-observatör) och MAST CAOM, arkiverade experiment 001–002. Katalogfält ≠ individuell bild.",
             fontsize=10, color="#a6c2da")
    target = ROOT / "research/article-images/sedna-coverage.webp"
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, format="webp", pil_kwargs={"quality": 90})
    print(f"{count}/{len(track)} joint overlap; {inside.sum()} positional; min clearance {clearance:.3f} deg; {target}")
    plt.close(fig)


if __name__ == "__main__":
    main()
