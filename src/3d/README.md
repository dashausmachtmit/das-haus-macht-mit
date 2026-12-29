# 3D house

Source of `custom_components/haus_macht_mit/frontend/haus3d-<version>.js`, the 3D view in the sidebar panel.

| File | What it is |
| --- | --- |
| `haus3d.js` | Builds floors, walls, windows and furniture from the floor plan and draws them with three.js |
| `furniture.json` | Furniture geometry, generated |
| `furniture/build_furniture.py` | Models every piece of furniture in Blender and writes `furniture.json` |
| `build.mjs` | Bundles everything with esbuild |

The other frontend files, `mein-haus-<version>.js` and `uebernehmen-<version>.js`, are shipped as written and need no build.

## Build

Node.js 20 or newer. The versions of three.js and esbuild are pinned in `package-lock.json`.

```
cd src/3d
npm ci
npm run build   # writes the bundle for the version in manifest.json
npm run check   # fails if the bundle in the repository was not built from this source
```

The check runs on every push, see [validate.yml](../../.github/workflows/validate.yml).

## Furniture

Only needed after changing a piece. Python 3.13 with Blender as a module:

```
pip install bpy==5.3.1
python src/3d/furniture/build_furniture.py
```

The result is the same byte for byte in every run.
