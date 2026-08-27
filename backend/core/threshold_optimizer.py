import numpy as np


def optimize_threshold(
    values,
    iterations=6,
    percentile_low=5,
    percentile_high=50,
):
    """
    Automatically searches for an adaptive threshold
    for detecting dark/depressed regions in raster data.

    The crater detector uses:

        values < optimized_threshold

    Therefore the optimizer evaluates the same direction.
    """

    values = np.asarray(
        values,
        dtype=np.float64,
    )

    values = values[
        np.isfinite(values)
    ]

    if values.size == 0:
        raise ValueError(
            "No valid raster values available."
        )

    if values.size < 10:
        raise ValueError(
            "Not enough valid raster values."
        )

    lower = float(
        np.percentile(
            values,
            percentile_low,
        )
    )

    upper = float(
        np.percentile(
            values,
            percentile_high,
        )
    )

    if lower >= upper:

        lower = float(
            np.min(values)
        )

        upper = float(
            np.max(values)
        )


    def score_threshold(threshold):
        """
        Score a threshold based on separation
        between dark pixels and the remaining pixels.
        """

        below = values[
            values < threshold
        ]

        above = values[
            values >= threshold
        ]

        if (
            len(below) == 0 or
            len(above) == 0
        ):
            return -np.inf


        mean_below = float(
            np.mean(below)
        )

        mean_above = float(
            np.mean(above)
        )


        std_below = float(
            np.std(below)
        )

        std_above = float(
            np.std(above)
        )


        separation = abs(
            mean_above -
            mean_below
        )


        spread = (
            std_below +
            std_above +
            1e-9
        )


        balance = (
            min(
                len(below),
                len(above),
            )
            /
            len(values)
        )


        return (
            separation /
            spread
        ) * balance


    best_threshold = None
    best_score = -np.inf

    history = []


    current_low = lower
    current_high = upper


    for iteration in range(
        1,
        iterations + 1,
    ):

        candidates = np.linspace(
            current_low,
            current_high,
            11,
        )


        iteration_best_threshold = None
        iteration_best_score = -np.inf


        for threshold in candidates:

            score = score_threshold(
                threshold
            )


            history.append(
                {
                    "iteration":
                        iteration,

                    "threshold":
                        float(threshold),

                    "score":
                        float(score),
                }
            )


            if score > iteration_best_score:

                iteration_best_score = score

                iteration_best_threshold = (
                    float(threshold)
                )


        if (
            iteration_best_threshold
            is not None
        ):

            if (
                iteration_best_score
                > best_score
            ):

                best_score = (
                    iteration_best_score
                )

                best_threshold = (
                    iteration_best_threshold
                )


            span = (
                current_high -
                current_low
            )


            current_low = max(
                lower,
                iteration_best_threshold -
                span / 5,
            )


            current_high = min(
                upper,
                iteration_best_threshold +
                span / 5,
            )


    if best_threshold is None:

        best_threshold = float(
            np.median(values)
        )

        best_score = score_threshold(
            best_threshold
        )


    # IMPORTANT:
    # Crater detection uses values < threshold.
    detected_pixels = int(
        np.sum(
            values < best_threshold
        )
    )


    detection_percentage = (
        detected_pixels /
        values.size
    ) * 100.0


    return {

        "optimized_threshold":
            float(
                best_threshold
            ),

        "optimization_score":
            float(
                best_score
            ),

        "iterations":
            int(iterations
            ),

        "valid_pixels":
            int(
                values.size
            ),

        "detected_pixels":
            detected_pixels,

        "detection_percentage":
            float(
                detection_percentage
            ),

        "search_range": {

            "minimum":
                float(lower),

            "maximum":
                float(upper),
        },

        "history":
            history,
    }