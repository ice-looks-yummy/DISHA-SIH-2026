from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin


OUTPUT = Path("data/test/test_tmc.tif")

WIDTH = 256
HEIGHT = 256

# Create synthetic elevation surface
y, x = np.mgrid[0:HEIGHT, 0:WIDTH]

elevation = (
    100
    + 0.15 * x
    + 0.10 * y
)

# Add a gentle hill
hill = 80 * np.exp(
    -(
        ((x - 170) ** 2 + (y - 100) ** 2)
        / (2 * 45 ** 2)
    )
)

# Add a depression
depression = -45 * np.exp(
    -(
        ((x - 70) ** 2 + (y - 180) ** 2)
        / (2 * 25 ** 2)
    )
)

elevation = elevation + hill + depression
elevation = elevation.astype(np.float32)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

transform = from_origin(
    0,
    2560,
    10,
    10,
)

with rasterio.open(
    OUTPUT,
    "w",
    driver="GTiff",
    height=HEIGHT,
    width=WIDTH,
    count=1,
    dtype="float32",
    crs="EPSG:4326",
    transform=transform,
) as dst:
    dst.write(elevation, 1)

print(f"Created: {OUTPUT}")
print(f"Size: {WIDTH} x {HEIGHT}")
print("Bands: 1")
print("Data type: float32")
print("CRS: EPSG:4326")