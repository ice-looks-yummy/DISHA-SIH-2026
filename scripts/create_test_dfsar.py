
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin


output_dir = Path("data/test")
output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "test_dfsar_valid.tif"

width = 256
height = 256

np.random.seed(42)

# Simulated DFSAR radar backscatter
data = np.random.normal(
    loc=1000,
    scale=150,
    size=(height, width),
).astype(np.float32)

yy, xx = np.ogrid[:height, :width]

# Simulated radar-dark crater regions
craters = [
    (70, 80, 25),
    (175, 160, 32),
    (120, 210, 18),
]

for cy, cx, radius in craters:
    mask = (
        (yy - cy) ** 2
        + (xx - cx) ** 2
        <= radius ** 2
    )

    data[mask] -= 600


transform = from_origin(
    0,
    0,
    10,
    10,
)

with rasterio.open(
    output_path,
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


print(f"Created: {output_path}")
print(f"Size: {width} x {height}")
print("Bands: 1")
print("Data type: float32")
print("CRS: EPSG:4326")

