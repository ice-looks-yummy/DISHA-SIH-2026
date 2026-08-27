from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin


OUTPUT = Path("data/test/test_lunar.tif")
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

width = 256
height = 256

# Create a synthetic terrain surface.
y, x = np.mgrid[0:height, 0:width]

center_x = width / 2
center_y = height / 2

distance = np.sqrt(
    (x - center_x) ** 2 +
    (y - center_y) ** 2
)

# Background terrain
data = 1000 + 0.5 * x + 0.3 * y

# Synthetic crater-like depression
crater = distance < 45
data[crater] -= 120

data = data.astype(np.float32)

transform = from_origin(
    0,
    0,
    10,
    10,
)

with rasterio.open(
    OUTPUT,
    "w",
    driver="GTiff",
    height=height,
    width=width,
    count=1,
    dtype="float32",
    crs="EPSG:4326",
    transform=transform,
) as dst:
    dst.write(data, 1)

print(f"Created: {OUTPUT}")
print(f"Size: {width} x {height}")
print("Bands: 1")
print("Data type: float32")
print("CRS: EPSG:4326")