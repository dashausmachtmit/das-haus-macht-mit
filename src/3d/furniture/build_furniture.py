"""Models the furniture of the 3D house and writes ../furniture.json.

Every piece is built from boxes, cylinders and spheres in Blender, then its
triangles are packed into one block. The sample house below only says which
size each piece has and where it stands in a room of that size. haus3d.js
moves the furniture into the rooms a person has drawn.

    pip install bpy==5.3.1
    python build_furniture.py

Format of furniture.json:
  materials  name: [colour, roughness]
  items      k piece, r room, x and y position in the sample room in metres,
             b outline [x0, y0, x1, y1], p parts, each
             [material, vertex offset, vertices, index offset, indices, index size]
  geometry   base64: per part all positions (int16, 1/2000 m), all normals
             (int8), then the triangle indices
"""

import base64
import json
import math
import random
from pathlib import Path

import bpy  # first, it brings bmesh
import bmesh
import numpy as np

TARGET = Path(__file__).parents[1] / "furniture.json"

# The walls are cut at this height, tall furniture ends there as well.
HEIGHT = 1.25

MATERIALS = {
    "wall": ["#f3f3f1", 0.6],
    "cap": ["#c9ccd0", 0.35],
    "iwall": ["#f6f7f8", 0.4],
    "glass": ["#cfe4f2", 0.05],
    "frame": ["#3a3d42", 0.4],
    "wood": ["#c9a784", 0.45],
    "tiles": ["#d5d8da", 0.3],
    "carpet": ["#cfcac2", 0.95],
    "concrete": ["#b9bcbf", 0.8],
    "oak": ["#b98d62", 0.45],
    "boden": ["#453932", 0.4],
    "fliesen": ["#4a4b4e", 0.35],
    "teppich": ["#ddd6ca", 0.98],
    "white": ["#f4f4f2", 0.4],
    "dark": ["#2a2c30", 0.4],
    "black": ["#111215", 0.15],
    "steel": ["#aeb4ba", 0.25],
    "sofa": ["#8b9097", 0.9],
    "sofa2": ["#a3a8ae", 0.9],
    "fab": ["#e9e6df", 0.9],
    "blan": ["#7f8c9a", 0.9],
    "acc": ["#ff6a1f", 0.6],
    "green": ["#5d8a55", 0.8],
    "pot": ["#e5e2dc", 0.6],
    "rug": ["#dedad2", 1.0],
    "lawn": ["#b4c3a6", 1.0],
    "hedge": ["#75936a", 1.0],
    "stone": ["#d9d7d2", 0.8],
    "asph": ["#c2c4c7", 0.9],
    "deck": ["#c4a88a", 0.7],
    "blue": ["#7fb0d8", 0.6],
    "yel": ["#f1c95a", 0.6],
    "pink": ["#e79aa0", 0.6],
    "carw": ["#eef0f2", 0.2],
    "carb": ["#2f6fb0", 0.25],
    "ground": ["#e9edf1", 0.9],
    "water": ["#a5d3ea", 0.05],
    "screen": ["#0c0f16", 0.1],
    "pv": ["#10141f", 0.12],
    "tile": ["#8a8f96", 0.7],
}

# Floor: rooms (x, y, width, depth) and pieces (type, x, y, rotation, width, depth, height)
SAMPLE_HOUSE = {
    "eg": {
        "rooms": {"wohnen": (0, 0, 5, 7), "kueche": (5, 0, 4, 4), "flur": (5, 4, 4, 3)},
        "pieces": [
            ("rug", 2.4, 2.0, 0, 3.0, 2.2, 0.03),
            ("tv_board", 2.4, 0.24, 0, 2.2, 0.42, 0.5),
            ("tv", 2.4, 0.12, 0, 1.5, 0.05, 0.75),
            ("sofa_l", 2.4, 3.55, 180, 2.9, 0.95, 0.8),
            ("coffee_table", 2.4, 2.15, 0, 1.1, 0.6, 0.38),
            ("bookshelf_wide", 4.78, 4.3, 90, 1.4, 0.32, 1.9),
            ("armchair", 3.7, 6.1, 150, 0.85, 0.85, 0.85),
            ("plant", 4.5, 0.5, 0, 0.6, 0.6, 1.35),
            ("plant", 0.5, 6.5, 0, 0.55, 0.55, 1.1),
            ("coffee_table", 2.7, 6.35, 0, 0.5, 0.5, 0.45),
            ("bookshelf_wide", 1.6, 6.78, 180, 1.5, 0.3, 0.8),
            ("kitchen", 6.5, 0.32, 0, 2.4, 0.6, 0.92),
            ("stove", 8.0, 0.32, 0, 0.6, 0.6, 0.92),
            ("fridge", 8.66, 0.34, 0, 0.62, 0.62, 1.9),
            ("worktop", 8.68, 1.75, 90, 1.9, 0.6, 0.92),
            ("table", 6.75, 2.75, 0, 1.7, 0.9, 0.75),
            ("chair", 6.35, 2.1, 0, 0.45, 0.45, 0.9),
            ("chair", 7.15, 2.1, 0, 0.45, 0.45, 0.9),
            ("chair", 6.35, 3.4, 180, 0.45, 0.45, 0.9),
            ("chair", 7.15, 3.4, 180, 0.45, 0.45, 0.9),
            ("stairs", 7.1, 4.5, 0, 3.3, 0.9, 1.25),
            ("wardrobe", 8.72, 6.1, 90, 1.3, 0.45, 1.9),
            ("rug", 6.6, 6.2, 0, 1.3, 0.8, 0.03),
            ("sideboard", 7.55, 5.25, 180, 0.9, 0.32, 0.75),
        ],
    },
    "og": {
        "rooms": {
            "schlafen": (0, 0, 4.5, 4),
            "kind": (4.5, 0, 4.5, 4),
            "bad": (0, 4, 3, 3),
            "treppe": (3, 4, 6, 3),
        },
        "pieces": [
            ("bed", 2.1, 1.2, 0, 1.8, 2.1, 0.95),
            ("nightstand", 0.75, 0.3, 0, 0.45, 0.4, 0.5),
            ("nightstand", 3.45, 0.3, 0, 0.45, 0.4, 0.5),
            ("rug", 2.1, 1.9, 0, 2.8, 1.9, 0.03),
            ("wardrobe", 4.18, 2.1, 90, 1.9, 0.55, 2.0),
            ("plant", 0.45, 3.5, 0, 0.5, 0.5, 1.0),
            ("kbed", 5.15, 1.3, 0, 0.95, 2.0, 0.8),
            ("rug2", 7.2, 2.3, 0, 2.0, 1.6, 0.03),
            ("desk", 7.3, 0.4, 0, 1.3, 0.6, 0.72),
            ("chair", 7.3, 1.0, 180, 0.42, 0.42, 0.75),
            ("bookshelf_wide", 8.8, 2.6, 90, 1.6, 0.3, 1.2),
            ("toy_boxes", 7.9, 3.72, 180, 1.2, 0.36, 0.4),
            ("ball", 6.8, 2.7, 0, 0.3, 0.3, 0.3),
            ("tub", 1.0, 4.5, 0, 1.7, 0.8, 0.55),
            ("vanity", 2.45, 4.36, 0, 0.9, 0.5, 0.82),
            ("wc", 0.36, 5.45, 270, 0.42, 0.62, 0.5),
            ("shower", 0.55, 6.45, 0, 0.95, 0.95, 0.1),
            ("rug", 1.75, 5.75, 0, 0.9, 0.6, 0.03),
            ("stairhole", 7.2, 4.62, 0, 3.2, 1.0, 0.9),
            ("sideboard", 7.9, 6.75, 180, 1.3, 0.34, 0.8),
            ("plant", 8.6, 5.9, 0, 0.5, 0.5, 1.1),
            ("armchair", 4.6, 6.3, 200, 0.8, 0.8, 0.8),
            ("coffee_table", 5.5, 6.5, 0, 0.5, 0.5, 0.45),
        ],
    },
    "dg": {
        "rooms": {"buero": (0, 0, 6.4, 4.6)},
        "pieces": [
            ("desk", 2.2, 0.5, 0, 1.9, 0.75, 0.74),
            ("chair", 2.2, 1.35, 180, 0.55, 0.55, 1.0),
            ("bookshelf_wide", 4.7, 0.22, 0, 2.6, 0.34, 2.0),
            ("rug", 2.9, 2.9, 0, 2.6, 1.7, 0.03),
            ("armchair", 1.0, 3.7, 215, 0.85, 0.85, 0.85),
            ("coffee_table", 2.0, 3.55, 0, 0.5, 0.5, 0.45),
            ("sofa", 5.85, 3.0, 90, 1.7, 0.85, 0.8),
            ("plant", 0.5, 0.5, 0, 0.55, 0.55, 1.2),
            ("printer", 3.55, 0.5, 0, 0.5, 0.45, 0.75),
        ],
    },
    "kg": {
        "rooms": {"wasch": (0, 0, 5, 4), "technik": (5, 0, 4, 4), "keller": (0, 4, 9, 3)},
        "pieces": [
            ("washer", 0.6, 0.38, 0, 0.62, 0.62, 0.86),
            ("washer", 1.3, 0.38, 0, 0.62, 0.62, 0.86),
            ("worktop", 2.7, 0.35, 0, 1.8, 0.6, 0.9),
            ("sink", 4.1, 0.35, 0, 0.8, 0.6, 0.9),
            ("basket", 2.2, 1.7, 0, 0.5, 0.4, 0.35),
            ("basket2", 2.9, 1.75, 0, 0.5, 0.4, 0.35),
            ("heavy_shelf", 4.75, 2.4, 90, 1.8, 0.4, 1.8),
            ("rack", 1.3, 2.7, 0, 1.7, 0.6, 1.0),
            ("boiler", 5.6, 0.6, 0, 0.8, 0.8, 1.2),
            ("boiler2", 6.55, 0.55, 0, 0.65, 0.65, 1.15),
            ("home_battery", 8.0, 0.2, 0, 0.8, 0.3, 0.9),
            ("meter", 8.85, 1.6, 90, 0.9, 0.2, 0.8),
            ("home_battery", 8.85, 2.9, 90, 0.6, 0.25, 0.7),
            ("pipes", 6.1, 0.12, 0, 2.4, 0.1, 1),
            ("heavy_shelf", 2.0, 6.72, 180, 2.4, 0.42, 1.7),
            ("heavy_shelf", 0.3, 5.4, 270, 1.6, 0.42, 1.0),
            ("workbench", 5.4, 6.6, 180, 1.8, 0.65, 0.88),
            ("stairs", 7.65, 4.6, 0, 2.5, 0.9, 1.25),
            ("toy_boxes", 7.8, 6.7, 180, 1.4, 0.4, 0.4),
        ],
    },
}


def obj(n, me, m, bev=0):
    o = bpy.data.objects.new(n, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(bpy.data.materials[m])
    if bev:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bev
        b.segments = 2
        b.limit_method = "ANGLE"
        for p in me.polygons:
            p.use_smooth = True
        o.modifiers.new("w", "WEIGHTED_NORMAL")
    return o


def bx(x, y, z, w, d, h, m, bev=0.012, rot=0, par=None):
    v = [(sx * w / 2, sy * d / 2, sz * h) for sz in (0, 1) for sy in (-1, 1) for sx in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    me = bpy.data.meshes.new("b")
    me.from_pydata(v, [], f)
    me.update()
    o = obj("b", me, m, min(bev, w * 0.45, d * 0.45, h * 0.45))
    o.location = (x, y, z)
    o.rotation_euler[2] = rot
    if par:
        o.parent = par
    return o


def cyl(x, y, z, r, h, m, par=None, r2=None, seg=32, bev=0.008):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=min(seg, 14),
        radius1=r,
        radius2=r if r2 is None else r2,
        depth=h,
    )
    me = bpy.data.meshes.new("c")
    bm.to_mesh(me)
    bm.free()
    o = obj("c", me, m, bev)
    o.location = (x, y, z + h / 2)
    if par:
        o.parent = par
    return o


def sph(x, y, z, r, m, par=None, sc=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    me = bpy.data.meshes.new("s")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = obj("s", me, m)
    o.location = (x, y, z)
    o.scale = sc
    if par:
        o.parent = par
    return o


def empty(x, y, rot, z):
    """Everything of one piece hangs on an empty object, the front looks to -y."""
    e = bpy.data.objects.new("e", None)
    bpy.context.scene.collection.objects.link(e)
    e.location = (x, -y, z)
    e.rotation_euler[2] = -math.radians(rot)
    return e


def legs(w, d, h, m, p, r=0.025, ins=0.06):
    for a in (-1, 1):
        for b in (-1, 1):
            cyl(a * (w / 2 - ins), b * (d / 2 - ins), 0, r, h, m, p, r * 0.8, 12, 0)


def basic(t, x, y, rot, w, d, h):
    e = empty(x, y, rot, 0)
    B = lambda *a, **k: bx(*a, par=e, **k)
    # lokale Front zeigt nach -Y
    if t == "bed":
        B(0, d / 2 - 0.05, 0, w + 0.1, 0.1, h, "oak", 0.03)
        B(0, 0, 0.12, w, d, 0.2, "oak", 0.03)
        B(0, -0.02, 0.3, w - 0.06, d - 0.1, 0.22, "white", 0.07)
        B(0, -0.32, 0.42, w + 0.02, d - 0.72, 0.16, "blan", 0.07)
        for a in (-1, 1):
            B(a * w / 4, d / 2 - 0.38, 0.5, w / 2 - 0.12, 0.42, 0.15, "fab", 0.07)
    elif t in ("sofa", "sofa_l"):
        B(0, 0, 0.08, w, d, 0.32, "sofa", 0.06)
        B(0, d / 2 - 0.12, 0.2, w, 0.24, h - 0.2, "sofa", 0.08)
        for a in (-1, 1):
            B(a * (w / 2 - 0.1), -0.02, 0.2, 0.2, d - 0.04, 0.42, "sofa", 0.07)
        n = max(2, round((w - 0.4) / 0.85))
        for i in range(n):
            cw = (w - 0.42) / n
            B(-w / 2 + 0.21 + cw * (i + 0.5), -0.1, 0.38, cw - 0.02, d - 0.36, 0.15, "sofa2", 0.06)
            B(
                -w / 2 + 0.21 + cw * (i + 0.5),
                d / 2 - 0.3,
                0.5,
                cw - 0.05,
                0.18,
                0.32,
                "sofa2",
                0.07,
            )
        B(w / 2 - 0.45, d / 2 - 0.42, 0.52, 0.4, 0.14, 0.34, "acc", 0.06)
        if t == "sofa_l":
            B(-w / 2 + 0.45, -d / 2 - 0.35, 0.08, 0.9, 0.8, 0.32, "sofa", 0.06)
            B(-w / 2 + 0.45, -d / 2 - 0.35, 0.38, 0.84, 0.76, 0.13, "sofa2", 0.06)
    elif t == "armchair":
        B(0, 0, 0.1, w, d, 0.28, "sofa", 0.06)
        B(0, d / 2 - 0.1, 0.1, w, 0.2, h - 0.1, "sofa", 0.08)
        [B(a * (w / 2 - 0.08), 0, 0.1, 0.16, d, 0.5, "sofa", 0.06) for a in (-1, 1)]
        B(0, -0.06, 0.36, w - 0.34, d - 0.28, 0.13, "fab", 0.05)
    elif t in ("table", "coffee_table", "desk", "workbench"):
        B(0, 0, h - 0.045, w, d, 0.045, "oak" if t != "desk" else "white", 0.012)
        legs(w, d, h - 0.04, "dark", e)
        if t == "table" and w > 2:
            cyl(0, 0, h, 0.13, 0.05, "pot", e, 0.17)
            sph(0.02, 0, h + 0.1, 0.09, "green", e)
        if t == "desk":
            B(0, 0.1, h + 0.12, 0.55, 0.03, 0.34, "black", 0.01)
            B(0, 0.1, h, 0.2, 0.14, 0.02, "dark", 0.005)
            B(0, -0.14, h, 0.42, 0.14, 0.015, "white", 0.005)
    elif t == "chair":
        B(0, 0, 0.42, w * 0.85, d * 0.75, 0.06, "fab", 0.03)
        B(0, d * 0.36, 0.48, w * 0.8, 0.05, h - 0.48, "fab", 0.025)
        legs(w * 0.85, d * 0.75, 0.42, "oak", e, 0.02, 0.05)
    elif t in ("wardrobe", "tall_cabinet", "kitchen_tall") and h > 1.2:
        m = "white" if t != "tall_cabinet" else "oak"
        hh = min(h, HEIGHT + 0.02)
        B(0, 0.01, 0, w, d - 0.02, hh, m, 0.01)
        n = max(1, round(w / 0.6))
        for i in range(n):
            B(-w / 2 + w / n * (i + 0.5), -d / 2, 0.05, w / n - 0.012, 0.02, hh - 0.06, m, 0.006)
    elif t in (
        "tall_cabinet",
        "sideboard",
        "nightstand",
        "changing_table",
        "tv_board",
        "vanity_120",
        "play_kitchen",
    ):
        m = {
            "vanity_120": "oak",
            "play_kitchen": "pink",
            "changing_table": "white",
            "nightstand": "oak",
        }.get(t, "oak" if t != "tall_cabinet" else "dark")
        hh = min(h, HEIGHT)
        B(0, 0.01, 0.06, w, d - 0.02, hh - 0.06, m, 0.012)
        n = max(1, round(w / 0.6))
        for i in range(n):
            B(-w / 2 + w / n * (i + 0.5), -d / 2, 0.1, w / n - 0.012, 0.02, hh - 0.14, m, 0.006)
        if t == "vanity_120":
            B(0, 0, hh, w, d, 0.03, "white", 0.01)
            cyl(0, 0, hh + 0.02, 0.2, 0.1, "white", e, 0.23)
        if t == "nightstand":
            cyl(0, 0, hh, 0.05, 0.2, "dark", e)
            cyl(0, 0, hh + 0.18, 0.11, 0.17, "fab", e, 0.08)
        if t == "sideboard" and hh > 0.6:
            cyl(w * 0.3, 0, hh, 0.06, 0.22, "pot", e, 0.04)
            B(-w * 0.2, 0.05, hh, 0.3, 0.03, 0.24, "white", 0.005)
        if t == "changing_table":
            B(0, 0, hh, w - 0.1, d - 0.06, 0.07, "blue", 0.03)
    elif t in ("shelf", "bookshelf_wide", "heavy_shelf", "pantry_shelf"):
        hh = min(h, HEIGHT)
        [
            B(
                a * (w / 2 - 0.012),
                0,
                0,
                0.024,
                d,
                hh,
                "oak" if "heavy" not in t else "steel",
                0.004,
            )
            for a in (-1, 1)
        ]
        B(0, d / 2 - 0.008, 0, w, 0.012, hh, "white", 0.002)
        n = max(2, int(hh / 0.36))
        for i in range(n + 1):
            zz = min(i * hh / n, hh - 0.024)
            B(0, 0, zz, w, d, 0.024, "oak", 0.004)
            if i < n:
                x = -w / 2 + 0.05
                while x < w / 2 - 0.08:
                    bw = (
                        random.uniform(0.03, 0.07)
                        if "heavy" not in t and "pantry" not in t
                        else random.uniform(0.16, 0.3)
                    )
                    B(
                        min(x + bw / 2, w / 2 - 0.05 - bw / 2),
                        0,
                        zz + 0.024,
                        bw - 0.004,
                        d * 0.7,
                        random.uniform(0.15, min(0.27, hh / n - 0.05)),
                        random.choice(["fab", "blan", "white", "dark", "acc", "blue", "sofa2"]),
                        0.004,
                    )
                    x += bw + (0.12 if random.random() < 0.12 else 0)
    elif t in ("kitchen", "worktop", "sink", "dishwasher", "stove"):
        B(0, 0.02, 0.08, w, d - 0.04, h - 0.12, "white", 0.006)
        B(0, 0, h - 0.04, w, d, 0.04, "oak" if t == "worktop" else "dark", 0.006)
        n = max(1, round(w / 0.6))
        if t != "worktop":
            [
                B(
                    -w / 2 + w / n * (i + 0.5),
                    -d / 2 + 0.01,
                    0.12,
                    w / n - 0.01,
                    0.02,
                    h - 0.2,
                    "white" if t != "dishwasher" else "steel",
                    0.005,
                )
                for i in range(n)
            ]
        if t == "stove":
            B(0, 0, h, w * 0.85, d * 0.8, 0.012, "black", 0.004)
            [
                cyl(a * 0.2, b * 0.13, h + 0.012, 0.08, 0.002, "steel", e, bev=0)
                for a in (-1, 1)
                for b in (-1, 1)
            ]
        if t == "sink":
            B(0, -0.02, h - 0.005, w * 0.7, d * 0.62, 0.012, "steel", 0.02)
            cyl(0, d * 0.36, h, 0.015, 0.25, "steel", e)
    elif t == "washer":
        B(0, 0, 0, w, d, h, "white", 0.02)
        o = cyl(0, -d / 2 - 0.005, h * 0.45, 0.17, 0.02, "black", e)
        o.rotation_euler[0] = math.pi / 2
        o.location = (0, -d / 2 - 0.005, h * 0.5)
    elif t in ("plant",):
        r = w / 2
        cyl(0, 0, 0, r * 0.55, 0.32, "pot", e, r * 0.75)
        for i in range(16):
            a = i * 2.4
            rr = r * (0.35 + 0.5 * random.random())
            zz = 0.42 + (h - 0.55) * random.random()
            sph(
                math.cos(a) * rr,
                math.sin(a) * rr,
                zz,
                0.13 + 0.05 * random.random(),
                "green",
                e,
                (1, 0.5, 0.8),
            )
    elif t == "rug" or t == "play_mat":
        B(0, 0, 0.02, w, d, 0.025, "rug" if t == "rug" else "blue", 0.01)
    elif t == "toy_boxes":
        [
            B(-w / 2 + w / 3 * (i + 0.5), 0, 0, w / 3 - 0.03, d, h * 0.8, m, 0.03)
            for i, m in enumerate(["yel", "blue", "pink"])
        ]
    elif t == "wc":
        B(0, d / 2 - 0.1, 0, w, 0.18, h, "white", 0.04)
        cyl(0, -0.06, 0, w * 0.36, 0.4, "white", e, w * 0.46)
        cyl(0, -0.06, 0.4, w * 0.47, 0.04, "white", e)
    elif t in ("home_battery", "inverter", "meter", "wallbox"):
        B(0, d / 2, 0.3, w, d, min(h, 0.8), "white", 0.03)
        B(0, 0, 0.3 + 0.15, w * 0.4, 0.01, 0.03, "acc", 0.002)


def extra(t, x, y, rot, w, d, h):
    e = empty(x, y, rot, 0.02)
    B = lambda *a, **k: bx(*a, par=e, **k)
    if t == "tv":
        B(0, 0, 0.55, w, d, 0.68, "black", 0.01)
    elif t == "fridge":
        B(0, 0, 0, w, d, HEIGHT, "steel", 0.02)
        B(-w / 2 + 0.05, -d / 2 - 0.02, 0.5, 0.02, 0.03, 0.6, "dark", 0.004)
    elif t == "stairs":
        n = 9
        for i in range(n):
            hh = (i + 1) * HEIGHT / n
            B(-w / 2 + w / n * (i + 0.5), 0, 0, w / n + 0.01, d, hh - 0.05, "white", 0.004)
            B(-w / 2 + w / n * (i + 0.5) - 0.01, 0, hh - 0.05, w / n + 0.03, d, 0.05, "oak", 0.008)
    elif t == "stairhole":
        B(0, 0, -0.015, w, d, 0.02, "dark", 0.001)
        for i in range(6):
            B(
                -w / 2 + w / 9 * (i + 0.5) + 0.9,
                0,
                -0.01 + 0.002 * i,
                w / 9 - 0.03,
                d - 0.06,
                0.02,
                "oak",
                0.004,
            )
        B(0, -d / 2, 0.86, w, 0.05, 0.05, "oak", 0.01)
        [
            B(-w / 2 + 0.05 + i * (w - 0.1) / 12, -d / 2, 0, 0.025, 0.025, 0.88, "dark", 0.004)
            for i in range(13)
        ]
    elif t == "kbed":
        B(0, d / 2 - 0.04, 0, w + 0.08, 0.08, 0.8, "white", 0.03)
        B(0, 0, 0.1, w, d, 0.2, "white", 0.03)
        B(0, 0, 0.28, w - 0.05, d - 0.08, 0.18, "fab", 0.06)
        B(0, -0.25, 0.38, w, d - 0.6, 0.13, "yel", 0.06)
        B(0, d / 2 - 0.35, 0.44, w - 0.2, 0.4, 0.13, "white", 0.06)
    elif t == "rug2":
        cyl(0, 0, 0.02, w / 2, 0.025, "blue", e)
        cyl(0, 0, 0.03, w / 2 * 0.62, 0.02, "yel", e)
    elif t == "ball":
        sph(0, 0, 0.17, 0.17, "acc", e)
    elif t == "tub":
        B(0, 0, 0, w, d, h, "white", 0.14)
        B(0, 0, h - 0.05, w - 0.24, d - 0.24, 0.055, "water", 0.12)
        cyl(w / 2 - 0.14, 0, h, 0.018, 0.18, "steel", e)
    elif t == "vanity":
        B(0, 0, 0.3, w, d, h - 0.3, "oak", 0.015)
        B(0, 0, h, w + 0.02, d + 0.02, 0.03, "white", 0.01)
        cyl(-0.25, -0.02, h + 0.02, 0.18, 0.09, "white", e, 0.21)
        cyl(-0.25, 0.17, h, 0.013, 0.2, "steel", e)
        B(0, d / 2 - 0.01, 1.0, w, 0.02, 0.25, "glass", 0.004)
    elif t == "shower":
        B(0, 0, 0.0, w, d, 0.05, "white", 0.02)
        B(0, d / 2, 0.05, w, 0.015, HEIGHT - 0.05, "glass", 0.002)
        B(w / 2, 0, 0.05, 0.015, d, HEIGHT - 0.05, "glass", 0.002)
        cyl(-w / 2 + 0.08, -d / 2 + 0.12, 0.05, 0.015, HEIGHT - 0.05, "steel", e)
    elif t.startswith("basket"):
        B(0, 0, 0, w, d, h, "oak" if t == "basket" else "blan", 0.04)
        B(0, 0, h - 0.04, w - 0.08, d - 0.08, 0.09, "fab" if t == "basket" else "white", 0.04)
    elif t == "rack":
        for i in range(7):
            B(0, -d / 2 + i * d / 6, 0.95, w, 0.014, 0.014, "steel", 0.002)
        for a in (-1, 1):
            B(a * w / 2, 0, 0.95, 0.02, d, 0.02, "steel", 0.003)
            B(a * w / 2, -d / 2 + 0.05, 0, 0.02, 0.02, 0.95, "steel", 0.003)
            B(a * w / 2, d / 2 - 0.05, 0, 0.02, 0.02, 0.95, "steel", 0.003)
        for i, m in enumerate(["blue", "fab", "acc", "fab", "yel"]):
            B(
                -w / 2 + 0.2 + i * 0.32,
                -d / 2 + (i % 4) * d / 6 + 0.05,
                0.4 + 0.1 * (i % 2),
                0.26,
                0.012,
                0.55 - 0.1 * (i % 2),
                m,
                0.004,
            )
    elif t.startswith("boiler"):
        cyl(0, 0, 0.06, w / 2, h - 0.06, "white" if t == "boiler" else "steel", e, bev=0.05)
        cyl(0, 0, 0, w / 2 - 0.06, 0.07, "dark", e)
        B(0, -w / 2 - 0.004, 0.7, 0.18, 0.02, 0.12, "black", 0.004)
    elif t == "pipes":
        [B(0, 0, 0.95 + i * 0.1, w, 0.035, 0.035, m, 0.015) for i, m in enumerate(["acc", "blue"])]
    elif t == "printer":
        B(0, 0, 0, w, d, 0.55, "oak", 0.01)
        B(0, 0, 0.55, w - 0.06, d - 0.06, 0.2, "dark", 0.02)
    else:
        return False
    return True


def triangles(objects):
    """Return positions and normals of all triangles, sorted by material."""
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    parts = {}
    for o in objects:
        evaluated = o.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        world = np.array(evaluated.matrix_world)
        if not len(mesh.loop_triangles):
            continue
        co = np.empty(len(mesh.vertices) * 3, "f")
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        co = (np.c_[co, np.ones(len(co))] @ world.T)[:, :3]
        no = np.empty(len(mesh.loops) * 3, "f")
        mesh.corner_normals.foreach_get("vector", no)
        no = no.reshape(-1, 3) @ np.linalg.inv(world[:3, :3])
        no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
        corner = np.empty(len(mesh.loops), "i")
        mesh.loops.foreach_get("vertex_index", corner)
        loops = np.empty(len(mesh.loop_triangles) * 3, "i")
        mesh.loop_triangles.foreach_get("loops", loops)
        parts.setdefault(mesh.materials[0].name, []).append((co[corner[loops]], no[loops]))
        evaluated.to_mesh_clear()
    return parts


class Export:
    def __init__(self):
        self.items = []
        self.blob = bytearray()

    def pad(self):
        while len(self.blob) % 4:
            self.blob.append(0)

    def add(self, key, room, build, x, y):
        """Build one piece, pack it and remove it again."""
        before = set(bpy.data.objects)
        build()
        objects = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for o in objects:
            bevel = o.modifiers.get("b")
            if bevel and min(o.dimensions) < 0.045:
                o.modifiers.remove(bevel)
        parts = triangles(objects)
        packed = []
        for material, pieces in parts.items():
            c = np.concatenate([a for a, _ in pieces])
            n = np.concatenate([b for _, b in pieces])
            # Blender has z up, three.js has y up
            c = np.c_[c[:, 0], c[:, 2], -c[:, 1]]
            n = np.c_[n[:, 0], n[:, 2], -n[:, 1]]
            both = np.c_[np.round(c * 2000).astype("i4"), np.round(n * 127).astype("i4")]
            unique, index = np.unique(both, axis=0, return_inverse=True)
            index = index.reshape(-1)
            start = len(self.blob)
            self.blob.extend(unique[:, :3].astype("<i2").tobytes())
            self.blob.extend(unique[:, 3:].astype("i1").tobytes())
            self.pad()
            start_index = len(self.blob)
            size = 2 if len(unique) < 65536 else 4
            self.blob.extend(index.astype("<u2" if size == 2 else "<u4").tobytes())
            self.pad()
            packed.append([material, start, len(unique), start_index, len(index), size])
        points = np.concatenate([c for pieces in parts.values() for c, _ in pieces])
        outline = [
            points[:, 0].min(),
            (-points[:, 1]).min(),
            points[:, 0].max(),
            (-points[:, 1]).max(),
        ]
        self.items.append(
            dict(
                k=key,
                r=room,
                x=round(x, 3),
                y=round(y, 3),
                b=[round(float(v), 2) for v in outline],
                p=packed,
            )
        )
        for o in list(bpy.data.objects):
            if o not in before:
                bpy.data.objects.remove(o)


def piece(t, rot, w, d, h):
    def build():
        if not extra(t, 0, 0, rot, w, d, h):
            basic(t, 0, 0, rot, w, d, h)

    return build


def tree():
    cyl(0, 0, 0, 0.09, 0.9, "oak")
    for i in range(9):
        sph(math.cos(i * 2.4) * 0.32, math.sin(i * 2.4) * 0.32, 0.95 + 0.25 * (i % 3), 0.4, "green")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in MATERIALS:
        bpy.data.materials.new(name)
    random.seed(4)  # books and leaves look the same in every build
    export = Export()
    for floor in SAMPLE_HOUSE.values():
        rooms = floor["rooms"]
        for t, x, y, rot, w, d, h in floor["pieces"]:
            room = next(
                n for n, (a, b, c, e) in rooms.items() if a <= x <= a + c and b <= y <= b + e
            )
            a, b, _, _ = rooms[room]
            export.add(t, room, piece(t, rot, w, d, h), x - a, y - b)
    export.add("baum", "garten", tree, 0, 0)
    for t, rot, w, d, h in (
        ("table", 90, 1.6, 0.9, 0.74),
        ("chair", 270, 0.5, 0.5, 0.85),
        ("chair", 90, 0.5, 0.5, 0.85),
    ):
        export.add(f"g{t}{rot}", "garten", piece(t, rot, w, d, h), 0, 0)
    TARGET.write_text(
        json.dumps(
            {
                "materials": MATERIALS,
                "items": export.items,
                "geometry": base64.b64encode(bytes(export.blob)).decode(),
            },
            separators=(",", ":"),
        )
        + "\n"
    )
    print(len(export.items), "pieces,", len(export.blob) // 1024, "KB")


if __name__ == "__main__":
    main()
