from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin


output_dir = Path("data/test")
output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "test_lro_valid.tif"

width = 256
height = 256

np.random.seed(84)

data = np.random.normal(
    loc=1000,
    scale=100,
    size=(height, width),
).astype(np.float32)

yy, xx = np.ogrid[:height, :width]

# Add simulated lunar terrain depressions
craters = [
    (60, 60, 22, 300),
    (160, 170, 35, 400),
    (210, 100, 20, 250),
]

for cy, cx, radius, depth in craters:

    distance_squared = (
        (yy - cy) ** 2
        + (xx - cx) ** 2
    )

    mask = distance_squared <= radius ** 2

    data[mask] -= depth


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
) as dataset:

    dataset.write(data, 1)


print("LRO test raster created successfully.")
print(f"Path: {output_path}")
print(f"Size: {width} x {height}")
print("Bands: 1")
print("Data type: float32")
print("CRS: EPSG:4326")