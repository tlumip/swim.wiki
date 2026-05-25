This document walks through the **Commercial Transport (CT) module** execution in the SWIM model, focusing on how the **FAF (Freight Analysis Framework)** input and **AA (Activity Allocation)** outputs are processed to create the daily truck trip list (`Trips_CTTruck.csv`). It follows the structure of the runner script [run_ct.r](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r) and maps each major step to its **inputs**, **process**, and **outputs**. This document also note which workflow each step belongs to: **(FAF)** for long-distance freight flows or **(AA)** for intra-regional (local) truck tours. 

**Note:** The CT model’s R code relies on the **swimctr** R package ([tlumip/swimctr](https://github.com/tlumip/swimctr)), which implements core CT functions. Many calls in `run_ct.r` correspond to functions from `swimctr` (e.g., `create_annual_faf_truckloads`, `local_truck_generation`, etc.), as noted below. For conceptual background, see the *[CT Module Version 3.0 Update](https://github.com/tlumip/swimctr/blob/285c0113a0fcb580d0ced9f9281948ab75f92fa0/doc/revised-ct-documentation.pdf)* documentation (December 2023).

---

## 1. Initialization and Global Inputs (Shared Setup)

**Inputs:**

*   **CT configuration parameters:** via `ct.properties` in the output/t** directory – file paths, target year, scaling factors, etc.

**Process:**  
Set up the CT modeling environment and load all necessary data and parameters in memory.

**Steps:**

1.  **Load CT functions:** Attach the `swimctr` R package (ensuring all CT modeling functions are available).
2.  **Read CT parameters:** `get_runtime_parameters` reads runtime settings such as input file locations and datasets (e.g., FAF data, Make/Use coefficients). These are typically sourced from `ct.properties`.
3.  **Compute Make-Use coefficients:** `create_makeuse_coefficients` reads the AA **Make-Use tables** (detailing which industries produce and consume each commodity) and returns a structured representation (e.g., mappings of commodity codes to producing/consuming sectors). These coefficients are crucial for allocating FAF flows to zones and informing tour destinations internal to SWIM Model.


**Code Excerpt:**
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/main/root/scenario/model/code/ct/run_ct.r#L1-L46))*

```r
# Run the CT model
library(tidyverse); library(doParallel); library(swimctr)

# [1] MODEL SETUP =================
# Set up the runtime environment and populate it with data from user-supplied
# parameter file(s)

run_start <- proc.time()   # Start the timer for the overall simulation

# We will inherit the systemwide properties set for this SWIM run, the filename
# for which must be supplied as the first command-line parameter and folder
# containing the CT scripts as the second parameter. From the former we will
# extract and store the properties that CT will maintain as global variables
# throughout the simulation.
args <- commandArgs(trailingOnly=FALSE)

if (length(args)==0) {
	stop(str_c("Error: SWIM properties filename and CT ", "folders must be specified when running CT"))
} else {
    # Assume that the user has passed valid filenames
    # TO-DO: Add code that checks for existence of these files?
    if (length(args) < 6){
			stop("Error: SWIM properties filename and CT folders must be specified when running CT")
		}
    swim_properties_FN <- substr(args[8],2,nchar(args[8]))
	print(swim_properties_FN)
    ct_code_folder <- substr(args[7],2,nchar(args[7]))
	print(ct_code_folder)
}

swimctr::get_runtime_parameters(swim_properties_FN)

# Now that we've set the runtime parameters we can finish up with calls that use
# them
setwd(RTP[["ct.filePath"]])
sink(file = file.path(RTP[["ct.outdir"]], RTP[["ct.logfile"]]), append = FALSE, split = TRUE)
if (!exists(RTP[["ct.cluster.logfile"]])) {
  RTP[["ct.cluster.logfile"]] <- ""  # Since several functions depend upon it
} else {
  RTP[["ct.cluster.logfile"]] <- file.path(RTP[["ct.outdir"]], RTP[["ct.cluster.logfile"]])
}

# Import make and use coefficients from PECAS and morph into format we can use
makeuse <- swimctr::create_makeuse_coefficients(RTP[["pecas.makeuse"]],
                                                RTP[["ct.sector.equivalencies"]])
```

**Outputs:**

*   `RTP`: An environment with all CT runtime parameters and data (file paths, parameters, external station scaling factors, etc.).
*   `makeuse`: Data frame representing the **Make** and **Use** coefficients for each commodity and industry sector, used later for zone allocation and internal tour distribution.

*This setup is common to both FAF and AA workflows – it prepares the data needed by subsequent steps.*

***

## 2. Local Commercial Truck Tour Workflow (AA / Local)

**2.1 Create Synthetic Firms (AA)**  

**Inputs:**
*   **Zonal employment by sector:** from AA’s `Employment.csv` output.
*   **Industry sector mapping:** from `ct_sector_categories.csv`, equivalency between AA sectors and CT categories if needed.
*   **Zonal crosswalk:** from output directory `alpha2beta.csv`.

**Process:**  
Generate representative “pseudo-firms” for each zone and sector combination, as a basis for local trip generation.

**Steps:**
1. **Aggregate employment:** Sum AA employment data by zone and industry sector to create a single record for each zone–sector combination.  
2. **Create pseudo-firms:** For each unique zone–sector pair with non-zero employment, instantiate a synthetic firm with attributes: zone, sector, and employment size.
3. **Apply sector mappings:** Use sector equivalency tables to align AA sectors to CT model sectors.  
4. **Verify zone coverage:** Ensure all zones in the model (internal and possibly external “halo” areas) have corresponding firm records, filling any gaps (e.g., ensure intrazonal nodes exist for later steps).

**Code Excerpt (Firm Synthesis):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/main/root/scenario/model/code/ct/run_ct.r#L47-L52))*

```r
# [2] RUN FIRM SYNTHESIS =================
# Run the synthesis with employment data from the current simulation year, which
# creates pseudo-firms that are sum of employment within each sector in each
# alpha zone
firms <- swimctr::create_synthetic_firms(RTP[["pecas.zonal.employment"]],
  RTP[["ct.sector.equivalencies"]], RTP[["ct.alpha2beta"]])
```
**Outputs:** 

*    `firms` – a data frame of pseudo-firms. Each record represents an industry activity center in a zone, with attributes including:
      - zone identifiers (alpha and beta)
      - industry sector (aligned to CT categories)
      - employment (used as a proxy for firm size and activity level)
 

**2.2 Generate Local Truck Tours (AA)**
  
**Inputs:** 
*    **Synthetic Firms:** `firms` - pseudo-firms with zone & sector; 
*    **Local generation parameters:** from `ct_local_generation_probabilities.csv` with trip generation probabilities by industry category and truck type

**Process:**  
Simulate the number of local **truck tours** originating from each synthetic firm, according to industry-specific generation patterns.

**Steps:**
1. **Prepare generation rates:** Load the probability or rate of tour generation for each industry sector (and truck type) from the input table. Reshape this table into a format that can be easily applied to each firm.  
2. **Calculate expected tours:** For each sector and truck type, estimate total expected tours by multiplying that sector’s aggregate employment by the given generation probability. This provides a target count for calibration.  
3. **Simulate tour counts:** For each firm (zone–sector), randomly determine the number of tours to generate based on its employment and the sector’s generation probability. Each simulated tour is assigned a truck type according to the sector’s mix of truck usage from the probability table.  
4. **Resampling for calibration:** Compare the total number of tours generated (across all firms) with the expected total. If the simulated count deviates beyond an acceptable threshold (e.g., 0.5%), repeat the random generation up to a set maximum of attempts to better align with the target aggregate. This ensures the micro-simulation matches aggregate control totals closely.


**Code Excerpt (Local Tour Generation):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/main/root/scenario/model/code/ct/run_ct.r#L54-L59))*

```r
# [3] PROCESS LOCAL TRUCK TRIPS ================
# Simulate local truck trips (those with both ends within the modeled area, to
# include the halo), using typical sequence of model components. Start by
# generating the trucks and their attributes.
daily_local_origins <- swimctr::local_truck_generation(firms,
  RTP[["ct.generation.probabilities"]])
```

**Outputs:** 

*    `daily_local_origins` — a data frame representing each simulated local truck trip origin. Each record corresponds to a generated truck tour and includes:
      - origin zone (firm location)
      - industry category
      - assigned truck type
      - trip-level records (one row per generated trip)

**2.3 Destination Choice Model (AA)**  

**Inputs:** 
*    **Simulated local trip origins:** `daily_local_origins` with origin zones and truck attributes 
*    **Skim matrices:** distance and time between zone pairs
*    **Trip length targets:** from `ct_trip_length_targets.csv` - target distribution of trip distances (or travel times) for different truck types.
*    **Destination utility parameters:** from `ct_destination_utilities.csv` - weight parameters (e.g., α1 for distance impedance, α2 for attraction size) governing destination choice by truck type.

**Process:**  
Assign a destination zone to each locally generated tour using a simple gravity-style destination choice model that balances distance and zone “attractiveness”.

**Steps:**
1. **Prepare trip length probabilities:** Convert trip length target distributions to a usable form (tall format with probabilities for each distance by truck type, filtering out zero-probability distances). Determine a maximum distance threshold beyond which trips are considered long-distance and excluded.  
2. **Adjust intrazonal distances:** For any zone pair with extremely large intrazonal distance (beyond threshold due to network coding), cap the intrazonal distance just below the threshold to allow at least intrazonal trips as a fallback.  
3. **Filter feasible destinations:** Limit the skim matrix to zone pairs within the max distance threshold. This yields a set of **eligible destination zones** for each origin (excludes overly distant zones).  
4. **Calculate attractors:** Summarize the number of tours (or a proxy like employment or households) in each zone for each truck type to serve as an attraction weight. Merge with a copy of `daily_local_origins` (renaming origin to destination in the attractors table).  
5. **Sample destinations (by truck type):** For each truck type *t*:  
   a. Filter the distance probability table for *t*, scaling distance probabilities by weight α1 for *t*.  
   b. Filter the zone attractors for *t*, scaling attractor counts by weight α2 for *t*.  
   c. For each origin zone with truck type *t*:  
      - Take all eligible destination options (from skim data) for that origin.  
      - Join their distance *d* (rounded to nearest mile) with the probability \(P(d)\) (from trip length targets for *t*).  
      - Compute a combined weight = $P(d)^{\alpha_1}\times \text{attractor}_{j}^{\alpha_2}$ for each candidate destination (where \(j\) is a destination zone).  
      - If fewer than two candidates are eligible (rare case), include the origin itself as a fallback destination.  
      - Randomly sample one destination for each tour from the candidates, with selection probabilities proportional to these weights.
  
   d. Assign the chosen destination zone to the tour’s record.  
6. **Append trip info:** After destination sampling, join the travel distance and time from skims to each trip record, allowing calculation of travel times for these local legs.


**Code Excerpt (Destination Choice Model):**
*(From [`run_ct.R`](https://github.com/tlumip/swim/blob/main/root/scenario/model/code/ct/run_ct.r#L61-L67))*

```r
# We will need to read skim matrices for the alpha zone system, and then run our
# destination choice model
skim_matrices <- swimctr::read_skim_matrices(RTP[["ct.distance.skims"]],
  RTP[["ct.travel.time.skims"]])
daily_local_trips <- swimctr::sample_local_truck_destinations(
  daily_local_origins, skim_matrices, RTP[["ct.trip.length.targets"]],
  RTP[["ct.destination.utilities"]])
```

**Outputs:** 
*    `daily_local_trips` — a data frame where each record represents a complete local truck trip, including:
      - origin zone  
      - destination zone  
      - truck type and trip attributes  


**2.4 Assign Trip Start Times (AA)**  
**Inputs:** 
*   **Local truck trips:** `daily_local_trips` origin–destination trip records with truck attributes
*   **Temporal factors:** `ct_truck_temporal_distributions.csv` – hourly departure distribution by truck type.


**Process:**  
Assign each local truck trip a departure time (hour and minute) to spread trips across the day in a realistic manner.

**Steps:**
1. **Identify trip context:** Recognize that the input trip list is for local or FAF tours and select the appropriate local truck departure profiles.  
2. **Sample departure hour:** For each trip, randomly draw an hour of day (0–23) weighted by the truck type’s distribution (ensuring consistent peak vs off-peak patterns for different trucks).  
3. **Assign exact time:** Within the chosen hour, pick a minute at random, creating a full timestamp (HHMM).  
4. **Append to trips:** Attach the generated `tripStartTime` field to each trip in the `daily_local_trips` table.

**Code Excerpt (Time-of-Day Allocation Local):**  
*(From [`run_ct.R`](https://github.com/tlumip/swim/blob/main/root/scenario/model/code/ct/run_ct.r#L69-L71))*

```r
# Finally, append a departure time for each local trip
hourly_local_trips <- swimctr::temporal_allocation(daily_local_trips,
  RTP[["ct.temporal.factors"]])
```

**Outputs:** 
*    `hourly_local_trips` – a data frame where each trip record includes:
      - origin zone  
      - destination zone  
      - truck type  
      - assigned departure time (hour + minute)

***

## 3. Long-Distance Freight Workflow (FAF)

**3.1 Load Preprocessed FAF Flow Data (FAF)**  

**Inputs:**
- Pre-built **FAF flows data** (CSV or XZ file) with annual commodity flows generated using the [`prebuild_faf_multiyear.rmd`](https://github.com/tlumip/swimctr/blob/master/data-raw/prebuild_faf_multiyear.rmd) workflow.  
  - Example: `prebuilt_faf_multiyear.csv.xz`  
  - Contains:
    - annual tons and value
    - commodity classification (SCTG code)
    - origin FAF region
    - destination FAF region

- **Region mapping files:** Equivalency tables to map FAF regions to SWIM external zones or aggregated regions (for later steps).
- **Target simulation year:** model year (to extract the corresponding year’s records from the multi-year FAF dataset).


**Process:**  
Load and filter the annual FAF commodity flows relevant to the model year (Oregon and connected regions).

**Steps:**
1. **Import FAF flows:** Read the preprocessed multi-year FAF dataset, which already contains trucks-only flows by region and commodity.  
2. **Extract target year:** Select flows for the model’s target year.  
3. **Map FAF regions to model zones:** Translate the FAF origin and destination region identifiers to the model’s zone system using the provided mapping (e.g., assign flows bound for “Rest of California” to a specific external zone ID for the southern I-5 border). This prepares the flow data for use in the CT model.


**Code Excerpt (FAF Data Loading):** 
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L73-L82))*

```r
# [4] PROCESS INTER-REGIONAL TRUCK TRIPS ============
# The proprocessed FAF flows are stored in the `swimctr` repo so do not need to
# recreated. But we will need to extract the truck commodity flows for the
# target year.
target_year <- as.numeric(RTP[["t.year"]])+as.numeric(RTP[['base.year']])
annual_faf_flows <- swimctr::load_annual_faf_data(RTP[["faf.flow.data"]], target_year, value_deflator=as.numeric(RTP[["faf.value.deflator"]]))

# Recode the FAF regions outside of the SWIM modeled area to SWIM external zones
recoded_flows <- swimctr::recode_external_faf_regions(annual_faf_flows,  
  RTP[["faf.external.equivalencies"]], RTP[["faf.through.equivalencies"]])
```

**Outputs:** 
*    `recoded_flows` – a data frame of annual commodity flows with:
      - recoded origin regions (aligned to CT model geography)  
      - recoded destination regions   (aligned to CT model geography) 
      - SCTG commodity classification  
      - annual flow magnitude (tons, and value)


**3.2 Convert Annual Commodity Flows to Annual Truck Trips (FAF)**  

**Inputs:** 
* **Annual FAF flows:** `recoded_flows` - annual commodity flows by origin–destination FAF region and SCTG commodity  
* **Truck type allocation factors:** from `faf4_truck_allocation_factors.csv` – how to split generic truck flows into specific truck configurations (SU, CS, etc.) by distance.
* **Payload weight distribution:** from `cvs_payload_weight_distributions.csv` – typical payload capacities by truck type and commodity.


**Process:**  
Translate annual commodity flows into annual truck trip counts (truckload equivalents), determining how many loaded trucks per year are required to move the given tonnages.

**Steps:**
1. **Truck type split:** For each flow, assign portions of its tonnage to specific truck types using distance-based percentages (longer hauls get more large trucks). This yields multiple sub-flows (commodity + truck type) per original flow.  
2. **Tons to loads:** For each sub-flow (commodity/truck type segment), divide annual tonnage by the average payload of that truck type to compute loaded trips per year.


**Code Excerpt (Annual Truckload Conversion, FAF):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L84-L86))*

```r
# Generate annual truckload equivalents
annual_truckloads <- swimctr::create_annual_truckload_equivalents(recoded_flows,
  RTP[["faf.truck.allocation.factors"]], RTP[["ct.cvs.payload.wt.dist"]])
```

**Outputs:** 
- `annual_truckloads` – a data frame of inter-regional truck flows, including:
    - origin FAF region (recoded to model geography)  
    - destination FAF region  
    - commodity type (SCTG)  
    - estimated daily truck trips (truckload equivalents)


**3.3 Sample Daily Truck Trips (Inter-regional) (FAF)**  

**Inputs:** 
- **Annual truckload equivalent:** `annual_truckloads` - annual truck trip counts by O-D and truck type
- **External daily traffic constraints:** from `faf_external_constraints.csv` – observed daily truck counts at each external station (for calibrating inbound/outbound/through flows).
- **Oregon FAF codes:** `internal_faf_region`    
    - Identifier(s) representing the **modeled FAF region (e.g., Oregon)**    
    - Used to distinguish **internal vs. external flows** (inbound, outbound, or through trips)    
    - **Currently hard-coded in the function to default FAF region values** 
- **Sampling control parameters:** random seed and stochastic sampling settings used to generate discrete trips 

**Process:** Transform annual truck trips into a representative day’s truck trips, matching external traffic count constraints.

**Steps:**
1. **Constrain through-flows by external capacity:** Identify **through flows** (truck trips with both ends outside Oregon) and randomly select a subset of these flows such that each external station’s inbound and outbound through-truck counts meet the target daily volumes. Each time a through trip is selected, decrement the remaining daily quotas for its entry and exit stations.  
2. **Select inbound/outbound flows:** For flows between Oregon and an external region (internal–external and external–internal):
   - For each external station, randomize the list of flows from internal zones to that station (or vice versa) and select as many as needed to satisfy the remaining daily inbound or outbound target for that station.  
   - This yields daily inbound flows (external → internal) and outbound flows (internal → external) that match the specified counts at each border crossing after accounting for through trips.  
3. **Sample internal flows:** For flows with both ends in Oregon (internal), randomly select a subset of these flows by applying a global `daily_scaling_factor` (the fraction of annual internal flows assumed to occur on a typical day). This results in a daily list of internal trucks consistent with calibration.  
4. **Combine selected trips:** Merge the chosen through, inbound, outbound, and internal truck records into one daily trip list. The ratios of loaded to empty trucks from the annual data are preserved in the sample.


**Code Excerpt (Daily Sampling):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L88-L91))*

```r
# Sample daily truckloads using user-specified constraints at the external
# stations
daily_faf_trucks <- swimctr::sample_daily_faf_flows(annual_truckloads,
  as.numeric(RTP[["t.year"]]), RTP[["faf.external.constraints"]])
```

**Outputs:** 
- `daily_faf_trucks` — a data frame of discrete inter-regional truck trips, including:
  - origin FAF region (aligned to model geography)  
  - destination FAF region  
  - SCTG commodity classification  
  - one record per sampled truck trip


**3.4 Assign External Gateways & Internal Zone Allocation (FAF)**  

**Inputs:** 
- **Daily FAF flows:** `daily_faf_trucks` - Daily inter-regional trips (origin/destination still in FAF region terms, or external station codes).
- `firms`: Synthetic firm data (zonal employment by sector, from AA).
- `makeuse`: Make/Use coefficients (to connect commodities to industries for weighting zones).
- **External station mapping:** from `ct_external_station_equivalencies.csv` - association of external FAF regions with specific SWIM external station zones.
- **Intermodal connector data:** from `ct_intermodal_connectors.csv` - rules for assigning flows through ports/airports to particular zones.

**Process:** Allocate FAF trips from regional flows to specific model zones and gateways:

**Steps:**
1. **Replace external regions with stations:** For any trip with an origin or destination outside the SWIM region, substitute the FAF region code with the corresponding model external station ID using the provided mapping. This ensures the trip is anchored to a specific point at Oregon’s border.  
2. **Allocate internal region trip-ends:** For trips with an origin or destination initially specified as an internal FAF region (e.g., “Rest of Oregon”):
   - If the origin is an internal region, select a specific zone within that region, weighting by the zone’s share of employment in commodity-producing industries (using `makeuse` and `firms`).  
   - Similarly, if the destination is an internal region, choose a destination zone in that region weighted by employment or households in sectors consuming that commodity.  
   This ties aggregated flows to actual zones in Oregon consistent with AA’s spatial distribution of production and consumption.  
3. **Preserve through trips and intermodal flows:** Through trips now have fixed external entry and exit zones; flows via an intermodal hub (like a port) are assigned directly to that facility’s zone rather than a general external station.

**Code Excerpt (FAF Zone Allocation):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L94-L95))*

```r
# Allocate them to zones within the modeled area
allocated_faf_trips <- swimctr::allocate_faf_to_zones(daily_faf_trucks, firms,
  makeuse, RTP[["ct.intermodal.connectors"]])
```

**Outputs:** 
- `allocated_faf_trips` — a data frame of inter-regional truck trips with:
  - origin TAZ  
  - destination TAZ  
  - SCTG commodity classification  


**3.5 Assign Departure Times (FAF)**  

**Inputs:** 

- **Daily FAF truck trips:** `allocated_faf_trips` - Daily inter-regional truck trips with definitive origin and destination zones.
- **FAF truck departure profiles:** from `ct_truck_temporal_distributions.csv` - distribution of departure times by truck type for long-distance trucks.
- **Sampling control parameters:** Randomization used to assign departure times (hour and minute)

**Process:** 
Assign a departure time to each inter-regional truck trip.

**Steps:**
1. **Pick departure distribution:** Determine the time-of-day profile for the trip’s truck type (if truck-specific profiles are provided; otherwise use a generic freight departure distribution).  
2. **Randomly assign departure time:** For each trip, sample a departure hour 0–23 according to the profile probabilities, then sample a minute within that hour. This yields a specific `tripStartTime` (in HHMM format) for the trip.  
3. **Append departure time:** Add the sampled `tripStartTime` to each record in `allocated_faf_trips`.

**Code Excerpt (Time-of-Day Allocation FAF):**
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L97-L99))*

```r
# Read the temporal allocation factors and apply them to the daily FAF trips
hourly_faf_trips <- swimctr::temporal_allocation(allocated_faf_trips,
  RTP[["ct.temporal.factors"]])
```

**Outputs:** 
- `hourly_faf_trips` - a data frame of inter-regional truck trips with:
  - origin TAZ  
  - destination TAZ  
  - preserved external gateways (if applicable)  
  - SCTG commodity classification  
  - assigned departure time (hour + minute)


***

## 4. Merging and Exporting the Trip List (Combined Output)

**4.1 Combine FAF and Local Trips, Write Output**  

**Inputs:**
- **Hourly FAF truck trips:** `hourly_faf_trips`  
  - Inter-regional (FAF) truck trips with:
    - origin and destination TAZ  
    - departure time  
    - truck type, commodity (SCTG), tons, and value  

- **Hourly local truck trips:** `hourly_local_trips`  
  - Local (AA-based) truck trips with:
    - origin and destination TAZ  
    - departure time  
    - truck type and travel attributes


**Process:** 
Combine FAF and local truck trips into a unified trip dataset and export to file:

**Steps:**
1. **Standardize fields:** Ensure both trip lists have identical columns (origin, destination, tripStartTime, truckType, etc.). Fill fields not applicable to one subset with placeholders (e.g., leave commodity fields blank for local trips, or distance fields blank for long-distance trips).  
2. **Concatenate trip records:** Append the local trip records to the inter-regional trip records to form a single combined data frame of all commercial trips.  
3. **Save to CSV:** Write the combined data frame to `Trips_CTTruck.csv` in the output directory, preserving the combined trip attributes.

**Code Excerpt (Merge & Export):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L102-L108))*

```r
# [5] EXPORT TRUCK TRIP LIST
# Write a combined trip list with all of the attributes that Ben had formerly
# exported, as well as a few new ones (including distance and travel time for
# each trip)
swimctr::export_trip_list(hourly_faf_trips, hourly_local_trips) %>%
select(origin, tripStartTime, destination, everything()) %>%
readr::write_csv(path=RTP[["ct.truck.trips"]])
```

**Outputs:**
- `Trips_CTTruck.csv` — a unified trip list containing:
  - origin TAZ  
  - destination TAZ  
  - departure time  
  - truck type  
  - commodity attributes (for FAF trips)  
  - travel attributes (distance and time for local, distance for FAF)  
  - dataset identifier (FAF vs. local)  
  - unique truck ID for each trip 

**4.2 Create Empty External–External (ET) Trip File for Compatibility**

**Inputs:**
- Output file path for the external–external (ET) truck trip file `RTP[["et.truck.trips"]]`.
- Hard-coded default values:  
  - origin = "5001"  
  - destination = "5002"  
  - tripStartTime = "1300"  
  - truck classes = ["TRK2", "TRK3"]  

**Process:** 
Generate a placeholder ET trip file to maintain compatibility with legacy workflows:

**Steps:**
1. **Create a empty truck dataset:** A small dataset is created representing **external–external (ET) truck trips with zero volume**.
2. **Write ET file to output location:** The dataset is written to a **Trips_ETTruck.csv** file at the specified path.

**Code Excerpt (Export):**  
*(From [`run_ct.r`](https://github.com/tlumip/swim/blob/ad6851cd4acfed845d472aaaca6fe0b34259346b/root/scenario/model/code/ct/run_ct.r#L111-L119))*

```r
# Also, legacy compatibility requires that there be an empty ET file

# Create a table with the zero volumes between a single OD pair, for each
# truck type. Use external stations that are not likely to be revised or
# eliminated (based on discussion in 30-Dec-2014 teleconference).
dplyr::data_frame(origin = "5001", destination = "5002", tripStartTime = "1300",
	truckClass = c("TRK2", "TRK3"), truckVolume = 0) %>%
  # Write the result
  readr::write_csv(path=RTP[["et.truck.trips"]])
```

**Outputs:**
- `Trips_ETTruck.csv` (CSV file) — a placeholder dataset containing:
  - origin external gateway  
  - destination external gateway  
  - departure time  
  - truck class  
  - zero trip volume for all records  



### How to Distinguish AA vs. FAF Records in Trips\_CTTruck.csv

The final output includes both the long-distance (FAF-based) and local (AA-based) truck movements. Key ways to identify each:

*   **Commodity fields (`sctg2`, `value`, `tons`):** Only FAF-derived freight trips carry commodity info. If `sctg2` (2-digit SCTG code) and cargo `value`/`tons` are non-empty, that trip came from the FAF flows. Local trips have these fields empty (NA or blank) because they aren’t tied to a single commodity shipment.
*   **Tour Mode:** CT assigns a `tourMode` or similar field indicating trip category. FAF trips often have values like `"Through"`, `"Outbound"`, `"Inbound"`, or `"Internal"` (meaning a long-distance trip within Oregon), corresponding to how the trip interacts with Oregon’s borders. Local AA trips are usually labeled `"local"`.
*   **Dataset Label (if present):** CT outputs include a `dataset` column explicitly stating `"FAF"` or `"CT"` for each record.
*   **Travel distance/time:** Local trips include computed intrazonal travel distances and times (finite values), whereas FAF trips often have travel time blank in the CSV (since their full route is not simulated in detail).

**Example Filters:**

*   In R or Python, to separate: `faf_trips <- trips_df[!is.na(trips_df$sctg2), ]` (FAF trips have a commodity code), and `local_trips <- trips_df[is.na(trips_df$sctg2), ]`.
*   Or using `tourMode`: `subset(trips_df, tourMode == "local")` vs. `tourMode %in% c("Through","Inbound","Outbound","Internal")`.

By design, *FAF trucks represent long-haul freight moving partly or fully outside the region, while AA-derived trucks represent local freight distribution and services.* The CT runner script ensures both are included in `Trips_CTTruck.csv`, providing a comprehensive list of commercial vehicle trips for each simulated day.

***
