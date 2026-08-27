const API_BASE = "http://127.0.0.1:8000";


const uploadedFiles = {
    ohrc: null,
    dfsar: null,
    tmc: null,
    lro: null
};


/* =====================================================
   API STATUS
   ===================================================== */

async function checkAPI() {

    const dot =
        document.getElementById("apiDot");

    const status =
        document.getElementById("apiStatus");

    try {

        const response =
            await fetch(`${API_BASE}/docs`);

        if (response.ok) {

            dot.style.background =
                "#43d89a";

            status.textContent =
                "API Connected";

        } else {

            dot.style.background =
                "#f0b429";

            status.textContent =
                "API Error";
        }

    } catch (error) {

        dot.style.background =
            "#ff5c5c";

        status.textContent =
            "API Offline";
    }
}


/* =====================================================
   UPDATE DATASET SELECTOR
   ===================================================== */

function updateDatasetSelector() {

    const selector =
        document.getElementById("datasetSelector");

    if (!selector) {
        return;
    }


    selector.innerHTML = "";


    let availableCount = 0;


    const sensors = [
        ["ohrc", "OHRC"],
        ["dfsar", "DFSAR"],
        ["tmc", "TMC"],
        ["lro", "LRO"]
    ];


    sensors.forEach(([key, label]) => {

        if (uploadedFiles[key]) {

            const option =
                document.createElement("option");

            option.value =
                key;

            option.textContent =
                `${label} — ${uploadedFiles[key]}`;

            selector.appendChild(option);

            availableCount++;
        }
    });


    if (availableCount === 0) {

        const option =
            document.createElement("option");

        option.value = "";

        option.textContent =
            "Upload a dataset first";

        selector.appendChild(option);
    }
}


/* =====================================================
   UPDATE FUSION STATUS
   ===================================================== */

function updateFusionStatus() {

    const sensors = [
        ["ohrc", "OHRC"],
        ["dfsar", "DFSAR"],
        ["tmc", "TMC"],
        ["lro", "LRO"]
    ];


    let readyCount = 0;


    sensors.forEach(([key, label]) => {

        const element =
            document.getElementById(
                `fusion-${key}`
            );


        if (!element) {
            return;
        }


        if (uploadedFiles[key]) {

            element.textContent =
                `${label} • Ready`;

            element.style.color =
                "#43d89a";

            readyCount++;

        } else {

            element.textContent =
                `${label} • Awaiting data`;

            element.style.color =
                "";
        }

    });


    const countElement =
        document.getElementById(
            "fusionReadyCount"
        );


    if (countElement) {

        countElement.textContent =
            `${readyCount} / 4`;
    }
}


/* =====================================================
   SENSOR STATUS
   ===================================================== */

function updateSensorStatus(sensor, message) {

    const statusElement =
        document.getElementById(
            `${sensor}Status`
        );


    if (!statusElement) {
        return;
    }


    statusElement.textContent =
        message;


    if (
        message.toLowerCase().includes("ready") ||
        message.toLowerCase().includes("uploaded")
    ) {

        statusElement.style.color =
            "#43d89a";

    } else {

        statusElement.style.color =
            "";
    }
}


/* =====================================================
   UPLOAD FILE
   ===================================================== */

async function uploadFile(sensor) {

    const input =
        document.getElementById(
            `${sensor}File`
        );


    const result =
        document.getElementById(
            `${sensor}Result`
        );


    if (!input || !input.files.length) {

        result.textContent =
            "Please choose a file first.";

        return;
    }


    const file =
        input.files[0];


    const formData =
        new FormData();


    formData.append(
        "file",
        file
    );


    result.textContent =
        `Uploading ${file.name}...`;


    updateSensorStatus(
        sensor,
        "Uploading..."
    );


    try {

        const response =
            await fetch(
                `${API_BASE}/api/upload/${sensor}`,
                {
                    method: "POST",
                    body: formData
                }
            );


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Upload failed."
            );
        }


        /*
         * Save uploaded path.
         */

        uploadedFiles[sensor] =
            data.path;


        /*
         * Display successful upload.
         */

        result.innerHTML = `
            <strong>Upload successful</strong><br>
            ${data.filename}<br>
            ${data.size_bytes} bytes<br>
            Path: ${data.path}
        `;


        updateSensorStatus(
            sensor,
            "Data Ready"
        );


        /*
         * Refresh analysis dataset selector.
         */

        updateDatasetSelector();


        /*
         * Refresh fusion status.
         */

        updateFusionStatus();


        console.log(
            "Upload response:",
            data
        );


    } catch (error) {

        result.textContent =
            `Error: ${error.message}`;


        updateSensorStatus(
            sensor,
            "Upload failed"
        );


        console.error(
            "Upload error:",
            error
        );
    }
}


/* =====================================================
   CRATER ANALYSIS
   ===================================================== */

async function analyzeCraters() {

    const selector =
        document.getElementById(
            "datasetSelector"
        );


    const result =
        document.getElementById(
            "analysisResult"
        );


    const status =
        document.getElementById(
            "analysisStatus"
        );


    const analysisSensor =
        document.getElementById(
            "analysisSensor"
        );


    if (!selector) {

        result.textContent =
            "Dataset selector not found.";

        return;
    }


    const sensor =
        selector.value;


    if (!sensor) {

        result.textContent =
            "No raster file selected.";

        status.textContent =
            "Upload a dataset first.";

        return;
    }


    const filePath =
        uploadedFiles[sensor];


    if (!filePath) {

        result.textContent =
            "Selected dataset is not available.";

        status.textContent =
            "Upload the selected dataset first.";

        return;
    }


    if (analysisSensor) {

        analysisSensor.textContent =
            sensor.toUpperCase();
    }


    status.textContent =
        "Running analysis...";


    result.textContent =
        "Running crater analysis...";


    try {

        const url =
            `${API_BASE}/api/analyze/craters?file_path=${encodeURIComponent(filePath)}`;


        const response =
            await fetch(url);


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Analysis failed."
            );
        }


        /*
         * Display raw response.
         */

        result.textContent =
            JSON.stringify(
                data,
                null,
                2
            );


        /*
         * Update summary.
         */

        updateAnalysisSummary(data);


        /*
         * Display crater candidates.
         */

        displayCraters(
            data.candidates || []
        );


        status.textContent =
            "Analysis complete";


    } catch (error) {

        console.error(
            "Analysis error:",
            error
        );


        result.textContent =
            `Error: ${error.message}`;


        status.textContent =
            "Analysis failed";
    }
}


/* =====================================================
   ANALYSIS SUMMARY
   ===================================================== */

function updateAnalysisSummary(data) {

    const candidateCount =
        document.getElementById(
            "candidateCount"
        );


    const thresholdValue =
        document.getElementById(
            "thresholdValue"
        );


    const rasterSize =
        document.getElementById(
            "rasterSize"
        );


    const rasterCrs =
        document.getElementById(
            "rasterCrs"
        );


    if (candidateCount) {

        candidateCount.textContent =
            data.detection?.candidate_count
            ?? "0";
    }


    const threshold =
        data.detection?.threshold;


    if (thresholdValue) {

        thresholdValue.textContent =
            threshold !== undefined
                ? Number(threshold).toFixed(2)
                : "—";
    }


    const width =
        data.raster?.width;


    const height =
        data.raster?.height;


    if (rasterSize) {

        rasterSize.textContent =
            width && height
                ? `${width} × ${height}`
                : "—";
    }


    if (rasterCrs) {

        rasterCrs.textContent =
            data.raster?.crs
            ?? "—";
    }
}


/* =====================================================
   DISPLAY CRATERS
   ===================================================== */

function displayCraters(candidates) {

    const container =
        document.getElementById(
            "craterResults"
        );


    if (!container) {
        return;
    }


    if (!candidates.length) {

        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◯</div>
                <p>
                    No crater candidates were detected.
                </p>
            </div>
        `;

        return;
    }


    container.innerHTML =
        candidates
            .map(
                crater => `

                <div class="crater-card">

                    <div class="crater-top">

                        <div class="crater-id">
                            ${crater.id}
                        </div>

                        <div class="confidence">
                            ${Number(
                                crater.confidence
                            ).toFixed(1)}%
                        </div>

                    </div>


                    <div class="crater-metrics">

                        <div class="metric">

                            <span>
                                Estimated Diameter
                            </span>

                            <strong>
                                ${Number(
                                    crater.estimated_diameter
                                ).toFixed(2)}
                            </strong>

                        </div>


                        <div class="metric">

                            <span>
                                Area
                            </span>

                            <strong>
                                ${crater.area_pixels}
                                px
                            </strong>

                        </div>


                        <div class="metric">

                            <span>
                                Depth Proxy
                            </span>

                            <strong>
                                ${Number(
                                    crater.mean_depth_proxy
                                ).toFixed(2)}
                            </strong>

                        </div>


                        <div class="metric">

                            <span>
                                Centroid
                            </span>

                            <strong>
                                ${Number(
                                    crater.centroid?.x
                                ).toFixed(2)},
                                ${Number(
                                    crater.centroid?.y
                                ).toFixed(2)}
                            </strong>

                        </div>

                    </div>

                </div>
            `
            )
            .join("");
}


/* =====================================================
   ESI + ICE ESTIMATION
   ===================================================== */

async function calculateESI() {

    const result =
        document.getElementById(
            "esiResult"
        );


    const status =
        document.getElementById(
            "esiStatus"
        );


    if (!result || !status) {
        return;
    }


    /*
     * Make sure all four sensors
     * have been uploaded.
     */

    const requiredSensors = [
        "ohrc",
        "dfsar",
        "tmc",
        "lro"
    ];


    const missingSensors =
        requiredSensors.filter(
            sensor => !uploadedFiles[sensor]
        );


    if (missingSensors.length > 0) {

        const missingNames =
            missingSensors
                .map(
                    sensor =>
                        sensor.toUpperCase()
                )
                .join(", ");


        status.textContent =
            `Missing: ${missingNames}`;


        result.textContent =
            `Please upload all four datasets first: ${missingNames}`;

        return;
    }


    status.textContent =
        "Calculating ESI...";


    result.textContent =
        "Running ESI + Ice Estimation...";


    try {

        const params =
            new URLSearchParams({

                ohrc_path:
                    uploadedFiles.ohrc,

                dfsar_path:
                    uploadedFiles.dfsar,

                tmc_path:
                    uploadedFiles.tmc,

                lro_path:
                    uploadedFiles.lro
            });


        const url =
            `${API_BASE}/api/esi/calculate?${params.toString()}`;


        const response =
            await fetch(url);


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "ESI calculation failed."
            );
        }


        /*
         * Display raw response.
         */

        result.textContent =
            JSON.stringify(
                data,
                null,
                2
            );


        /*
         * Update ESI percentage.
         */

        const esiPercentage =
            document.getElementById(
                "esiPercentage"
            );


        if (esiPercentage) {

            esiPercentage.textContent =
                data.esi?.percentage !== undefined
                    ? `${Number(
                        data.esi.percentage
                    ).toFixed(2)}%`
                    : "—";
        }


        /*
         * Update ESI classification.
         */

        const esiClassification =
            document.getElementById(
                "esiClassification"
            );


        if (esiClassification) {

            esiClassification.textContent =
                data.esi?.classification
                ?? "—";
        }


        /*
         * Update ice percentage.
         */

        const icePercentage =
            document.getElementById(
                "icePercentage"
            );


        if (icePercentage) {

            icePercentage.textContent =
                data.ice_estimation?.percentage !== undefined
                    ? `${Number(
                        data.ice_estimation.percentage
                    ).toFixed(2)}%`
                    : "—";
        }


        /*
         * Update ice classification.
         */

        const iceClassification =
            document.getElementById(
                "iceClassification"
            );


        if (iceClassification) {

            iceClassification.textContent =
                data.ice_estimation?.classification
                ?? "—";
        }


        /*
         * Update individual sensor scores.
         */

        const sensorScores =
            data.sensor_scores || {};


        const scoreElements = {
            ohrc: "esi-ohrc",
            dfsar: "esi-dfsar",
            tmc: "esi-tmc",
            lro: "esi-lro"
        };


        Object.entries(scoreElements)
            .forEach(
                ([sensor, elementId]) => {

                    const element =
                        document.getElementById(
                            elementId
                        );


                    if (!element) {
                        return;
                    }


                    const score =
                        sensorScores[
                            sensor.toUpperCase()
                        ];


                    element.textContent =
                        score !== undefined
                            ? Number(score).toFixed(4)
                            : "—";
                }
            );


        status.textContent =
            "ESI analysis complete";


        console.log(
            "ESI response:",
            data
        );


    } catch (error) {

        console.error(
            "ESI analysis error:",
            error
        );


        status.textContent =
            "ESI analysis failed";


        result.textContent =
            `Error: ${error.message}`;
    }
}


/* =====================================================
   MODULE 05 — SITE INTELLIGENCE
   ===================================================== */

async function calculateSiteIntelligence() {

    const result =
        document.getElementById(
            "siteIntelligenceResult"
        );


    const status =
        document.getElementById(
            "siteIntelligenceStatus"
        );


    const percentageElement =
        document.getElementById(
            "siteSuitabilityPercentage"
        );


    const classificationElement =
        document.getElementById(
            "siteSuitabilityClassification"
        );


    const recommendationElement =
        document.getElementById(
            "siteRecommendation"
        );


    if (!result || !status) {
        return;
    }


    /*
     * Make sure all four sensors
     * have been uploaded.
     */

    const requiredSensors = [
        "ohrc",
        "dfsar",
        "tmc",
        "lro"
    ];


    const missingSensors =
        requiredSensors.filter(
            sensor => !uploadedFiles[sensor]
        );


    if (missingSensors.length > 0) {

        const missingNames =
            missingSensors
                .map(
                    sensor =>
                        sensor.toUpperCase()
                )
                .join(", ");


        status.textContent =
            `Missing: ${missingNames}`;


        result.textContent =
            `Please upload all four datasets first: ${missingNames}`;


        if (recommendationElement) {

            recommendationElement.textContent =
                "Upload all four sensor datasets before running Site Intelligence.";
        }


        return;
    }


    status.textContent =
        "Running Site Intelligence...";


    result.textContent =
        "Processing multi-sensor site suitability...";


    if (recommendationElement) {

        recommendationElement.textContent =
            "Processing multi-sensor suitability...";
    }


    try {

        const params =
            new URLSearchParams({

                ohrc_path:
                    uploadedFiles.ohrc,

                dfsar_path:
                    uploadedFiles.dfsar,

                tmc_path:
                    uploadedFiles.tmc,

                lro_path:
                    uploadedFiles.lro

            });


        const url =
            `${API_BASE}/api/site-intelligence/rank?${params.toString()}`;


        const response =
            await fetch(url);


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Site Intelligence calculation failed."
            );
        }


        /*
         * Display raw response.
         */

        result.textContent =
            JSON.stringify(
                data,
                null,
                2
            );


        /*
         * Site suitability.
         */

        const suitability =
            data.site_suitability || {};


        const percentage =
            suitability.percentage;


        const classification =
            suitability.classification;


        if (
            percentageElement &&
            percentage !== undefined
        ) {

            percentageElement.textContent =
                `${Number(
                    percentage
                ).toFixed(2)}%`;
        }


        if (classificationElement) {

            classificationElement.textContent =
                classification ||
                "Unknown";
        }


        /*
         * Sensor scores.
         */

        const scores =
            data.sensor_scores || {};


        updateSiteScore(
            "site-ohrc",
            scores.OHRC
        );


        updateSiteScore(
            "site-dfsar",
            scores.DFSAR
        );


        updateSiteScore(
            "site-tmc",
            scores.TMC
        );


        updateSiteScore(
            "site-lro",
            scores.LRO
        );


        /*
         * Mission recommendation.
         */

        if (recommendationElement) {

            recommendationElement.textContent =
                data.recommendation ||
                "No recommendation available.";
        }


        /*
         * Analysis status.
         */

        status.textContent =
            "Analysis completed successfully";


        console.log(
            "Site Intelligence response:",
            data
        );


    } catch (error) {

        console.error(
            "Site Intelligence error:",
            error
        );


        status.textContent =
            "Analysis failed";


        result.textContent =
            `Error: ${error.message}`;


        if (percentageElement) {

            percentageElement.textContent =
                "—";
        }


        if (classificationElement) {

            classificationElement.textContent =
                "Analysis failed";
        }


        if (recommendationElement) {

            recommendationElement.textContent =
                "Unable to generate site recommendation.";
        }
    }
}


/* =====================================================
   SITE SCORE FORMATTER
   ===================================================== */

function updateSiteScore(
    elementId,
    value
) {

    const element =
        document.getElementById(
            elementId
        );


    if (!element) {
        return;
    }


    if (
        value === undefined ||
        value === null ||
        Number.isNaN(Number(value))
    ) {

        element.textContent =
            "—";

        return;
    }


    element.textContent =
        `${(
            Number(value) * 100
        ).toFixed(2)}%`;
}


/* =====================================================
   INITIALIZE
   ===================================================== */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        checkAPI();

        updateDatasetSelector();

        updateFusionStatus();

    }
);