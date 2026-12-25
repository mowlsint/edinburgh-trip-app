# Edinburgh print atlas · data source and reproduction
Cartography: custom render from 24 vector tiles at z14, 8044–8049/5104–5107, OpenFreeMap/OpenMapTiles snapshot 2026-12-20:
`https://tiles.openfreemap.org/planet/20261220_080001_pt/{z}/{x}/{y}.pbf`

**Map data © OpenStreetMap contributors**, available under the Open Database License (ODbL): https://www.openstreetmap.org/copyright. Also credit OpenFreeMap (https://openfreemap.org) and OpenMapTiles (https://www.openmaptiles.org/). OSM-derived data in the map assets and geocoding in data/print-guide.json is available under ODbL. The map-making script and source tile URLs allow reproduction. The trip POI master is an independent accompanying dataset. No external tile requests are made when opening the print view. The printed map is a general pedestrian orientation aid, not a surveyed or live map, and does not establish access rights or path safety.

The SVG backgrounds use Web Mercator with geographic bounds and print scale bars calculated at the centers; grid labels and POI label anchors use the identical projection. Named POI points are matched against OSM with explicit aliases and proximity checks; unverified positions from the POI master remain approximate and are printed with hollow dots and dashed labels. Altered markers are only used by the print guide.

Rebuild: Python with mapbox-vector-tile and shapely; use `python scripts/build-print-maps.py --download` from the repository. The snapshot URL may age out; if updating, record new tile source/date in the generator and data. Avoid committing downloaded tiles. Keep the stable code registry between rebuilds. Refresh the standard two-page PDF from the print view after changes.

Druckansicht 1.1: In der Übersicht werden Orte, die auf D1 oder D2 vollständig beschriftet sind, ausschließlich als dezente Standortpunkte gezeigt (H0 bleibt beschriftet). Ziele außerhalb beider Detailkarten behalten verkleinerte Kennungen. Das Verzeichnis führt die Detailreferenz zuerst. So bleiben Straßennamen und Fußwege besser lesbar.
