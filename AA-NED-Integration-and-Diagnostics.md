# AA Documentation: NED Feedback Integration, Traceability, and Scenario Guidance

## 1. Purpose

This document explains how the SWIM Activity Allocation (AA) module connects to New Economic Development (NED) forecasts and feedback. It is intended for model developers who need to understand, trace, validate, troubleshoot, or modify the workflow.

It consolidates:

- AA's role in the SWIM sequence;
- the NED-to-AA and AA-to-NED interfaces;
- PECAS activity allocation, technology choice, market-clearing, and composite utility concepts;
- input, output, property, script, and Java dependencies;
- the construction and use of `ActivitySummary.csv`;
- module interfaces with SPG, ALD, PT, and CT;
- diagnostic, validation, and troubleshooting procedures; and

Reference wiki pages:

- [TLUMIP SWIM AA wiki](https://github.com/tlumip/swim/wiki/AA)
- [TLUMIP SWIM NED wiki](https://github.com/tlumip/swim/wiki/NED)

## 2. Documentation Need

The existing AA documentation does not provide enough detail for model developers to understand, trace, validate, or modify the connection between AA and NED feedback. Model users need clearer guidance on:

- how NED forecasts enter AA;
- how AA transforms and uses those inputs;
- how AA outputs support feedback enabled runs;
- how AA connects to SPG, ALD, PT, and CT;
- which files, scripts, properties, and Java classes control the workflow; and
- how composite utility and feedback results can be diagnosed.

Without this traceability, it is difficult to maintain the workflow, diagnose integration issues, assess scenario impacts, or explain why a scenario changes later-year economic and demographic controls.

## 3. Summary

The NED-AA connection is a year-to-year accessibility feedback loop:

1. NED creates model-wide activity, trade, construction, government, and population forecasts.
2. `prepare_aa.py` and supporting preprocessors translate those forecasts and other current-year inputs into AA working files.
3. SWIM launches the Java PECAS AA application.
4. AA solves activity location, technology choice, commodity exchange, prices, flows, and market conditions.
5. AA writes `ActivitySummary.csv` with `Activity`, `CompositeUtility`, and `Size`.
6. In a later feedback-enabled NED run, NED compares the prior-year scenario composite utility with the corresponding prior-year reference utility.
7. NED uses `ned.feedback_elasticity` to moderate the utility difference and adjusts its baseline year-to-year forecast ratio.

NED directly uses only `ActivitySummary.csv` from AA for this feedback calculation. `CompositeUtility` is the feedback signal. `Size` is used to weight household activities when NED constructs the household feedback measure.

NED production totals feed AA in the same period, while AA activity logsums feed the Economic Feedback (EF) pathway for a later NED period. AA also sends labor-dollar flows to PT and commodity-dollar flows to CT in the same period. The AA-ALD exchange and PT-to-AA mode-choice logsums are next-period feedback.


## 4. AA's Role in SWIM

AA is the PECAS-based economic allocation and market-clearing component of SWIM. It distributes model-wide activity totals among eligible beta zones while accounting for:

- zonal size and prior allocation effects;
- commodity buying and selling accessibility;
- transport impedance from skims;
- technology or make-use alternatives;
- floorspace availability and exchange size terms;
- zonal constants, taxes, and constraints; and
- commodity prices and market-clearing conditions.

NED supplies forecast-scale information. SPG supplies household-related controls. PT and CT supply transportation conditions used in commodity accessibility. ALD affects the floorspace environment. AA returns spatial activity, labor, commodity, price, and utility results used by downstream modules and later feedback cycles.

## 5. Annual Execution Sequence and Feedback Timing


### 5.1 Same-Period Flow

```mermaid
flowchart TD
    NED[NED] -->|Employment by industry| SPG[SPG]
    NED -->|Production totals| AA[AA]
    NED -->|Construction dollar totals| ALD[ALD]
    SPG -->|Household labor by zone| AA
    SPG -->|Synthetic population| PT[PT]
    AA -->|Labor dollar flows| PT
    AA -->|Commodity dollar flows| CT[CT]
    PT -->|OD trip matrices| VISUM[VISUM]
    CT -->|OD trip matrices| VISUM
```

| Producer | Consumer | Same-period information |
|---|---|---|
| NED | SPG | Employment by industry |
| NED | AA | Production totals |
| NED | ALD | Construction dollar totals |
| SPG | AA | Household labor by zone, with the geography conversion shown in the model-flow diagram |
| SPG | PT | Synthetic population |
| AA | PT | Labor-dollar flows |
| AA | CT | Commodity-dollar flows |
| PT | VISUM | OD trip matrices |
| CT | VISUM | OD trip matrices, with the geography conversion shown in the model-flow diagram |

### 5.2 Next-Period Feedback

```mermaid
flowchart TD
    AA_t[AA in period t] -.->|Activity logsums| EF_next[EF in the next period]
    EF_next -.->|Economic feedback| NED_next[NED in a later period]
    AA_t -.->|Space prices and occupied-space demand| ALD_next[ALD in the next period]
    ALD_t[ALD in period t] -.->|Space inventory| AA_next[AA in the next period]
    PT_t[PT in period t] -.->|Mode-choice logsums| AA_next
    VISUM_t[VISUM in period t] -.->|Travel time and cost| PT_next[PT in the next period]
    VISUM_t -.->|Travel time and cost| CT_next[CT in the next period]
```

| Feedback producer | Later-period consumer | Feedback information |
|---|---|---|
| AA | NED | Economic feedback derived from the AA activity-logsum signal |
| AA | ALD | Space prices and occupied-space demand |
| ALD | AA | Space inventory |
| PT | AA | Mode-choice logsums, with the geography conversion shown in the model-flow diagram |
| VISUM | PT | Travel time and cost, with the geography conversion shown in the model-flow diagram |
| VISUM | CT | Travel time and cost |

### 5.3 Combined Timing Interpretation

```text
Same period t
  NED(t) -> SPG(t), AA(t), ALD(t)
  SPG(t) -> AA(t), PT(t)
  AA(t)  -> PT(t), CT(t)
  PT(t) and CT(t) -> VISUM(t)

Feedback carried forward
  AA(t)    -> NED Feedback (next period)
  AA(t)    -> ALD(next period)
  ALD(t)   -> AA(next period)
  PT(t)    -> AA(next period)
  VISUM(t) -> PT(next period), CT(next period)
```

In the current NED feedback implementation documented here, the activity-logsum signal is represented by `ActivitySummary.CompositeUtility`. A feedback-enabled NED run reads the applicable prior-period scenario and reference `ActivitySummary.csv` files. This implementation detail corresponds to the conceptual AA-to-NED path in the model-flow diagram.


## 6. NED Forecast Inputs to AA

| NED forecast file | Purpose | AA target or use | Primary checks |
|---|---|---|---|
| `activity_forecast.csv` | Activity employment and output forecasts | Activity totals and related activity inputs | Activity keys, units, year, employment/output fields, completeness |
| `trade_forecast.csv` | Import/export forecasts | Importer/exporter AA activities | Commodity/activity mapping, `_impt` and `_expt` keys, units |
| `construction_forecast.csv` | Residential and nonresidential construction | `CNST_res_xxx` and `CNST_nres_xxx` | Dollar units, year ratios, both categories present |
| `government_forecast.csv` | Government activity forecasts | Government AA activities | `FGOV_acct_gov`, `SLGOV_acct_gov`, and feedback dependencies |
| `population_forecast.csv` | Population forecast categories | SPG controls and AA household activities | Category coverage, year, household/population reconciliation |

### 6.1 Activity-Key Mapping

NED and AA communicate through shared activity names, including:

- standard activities such as `RET_auto_ret` and `MFG_food_hi`;
- construction activities `CNST_res_xxx` and `CNST_nres_xxx`;
- government activities `FGOV_acct_gov`, `SLGOV_acct_gov`, and `CAP_acct_gov`;
- trade activities ending in `_impt` or `_expt`; and
- household activities beginning with `HH`.

The feedback-enabled run must contain every AA row referenced by the NED code.

## 7. AA Input Preparation

### 7.1 `prepare_aa.py`

`prepare_aa.py` is the main preprocessing entry point. It coordinates model-year files, invokes exchange preprocessing, copies or initializes floorspace/activity/technology files where required, and launches the AA preprocessor.

Document for this script:

- arguments and year conventions;
- source and destination directories;
- property-controlled branches;
- files copied versus recalculated;
- Java preprocessor invocation;
- overwrite and restart behavior; and
- expected log messages and failure behavior.

### 7.2 `retexchange.py`

`retexchange.py` rebuilds current-year exchange size inputs using:

- `alpha2beta.csv`;
- `FloorspaceI.csv`;
- `ExchangeSizeTermTypes.csv`; and
- a base `ExchangeImportExportI.csv` template.

It writes a year-specific `ExchangeImportExportI.csv`. These exchange size terms can affect retail and trade accessibility, exchange choices, commodity utilities, and activity composite utility.

### 7.3 `techscaling.py`

When enabled by the relevant properties, `techscaling.py` uses activity totals, make-use relationships, and technology options to update files such as:

- `TechnologyOptionsW.csv`; and
- `ActivityTotalsW.csv`.

Model users must confirm that the required combination of technology-scaling and import/export properties is active.

### 7.4 AA Preprocessor

Observed settings controlling the Oregon-specific preprocessing path include:

- `pprocessor.class`;
- `aa.NEDandALDInputs`;
- `aa.updateActivityAndTechnology`; and
- `aa.readActivityDollarDataForPI`.

These properties must be documented alongside their default values and their effects on current-year inputs.

## 8. Java Launch and Runtime Architecture

The principal invocation path is:

```text
ModelEntry
  -> AAModel
    -> configured AA command class
      -> Oregon-specific AA control/preprocessing
        -> PIPProcessor
          -> AggregateActivity
            -> LogitModel of zone alternatives
              -> ActivitySummary.csv
```

The utility implementation below `AggregateActivity` depends on activity configuration:

```text
AggregateActivity
  -> ActivityInLocationWithLogitTechnologyChoice
       -> LogitTechnologyChoice
         -> TechnologyOption
  or
  -> AggregateDistribution
       -> production utility
       -> consumption utility
```

## 9. PECAS Methodology Needed to Understand Feedback

AA can be understood as three nested utility layers.

### 9.1 Commodity Exchange Accessibility

For each commodity and zone, AA evaluates exchange locations using terms that represent exchange size, price, and transportation disutility. Buying and selling alternatives are collapsed into commodity composite utilities.

Conceptually:

$$
CU_{c,z}
=
\operatorname{logsum}_{k \in K}
\left(
\operatorname{ExchangeSize}_{c,k}
+
\operatorname{Price}_{c,k}
+
\operatorname{TransportUtility}_{c,z,k}
\right)
$$

**Where:**

- $CU_{c,z}$ = composite accessibility measure for commodity $c$ from zone $z$.
- $c$ = commodity being bought or sold.
- $z$ = production or consumption zone for which commodity accessibility is evaluated.
- $k$ = candidate exchange location.
- $K$ = set of eligible exchange locations.
- $\operatorname{ExchangeSize}_{c,k}$ = size or attractiveness term for commodity $c$ at exchange $k$.
- $\operatorname{Price}_{c,k}$ = price of commodity $c$ at exchange $k$.
- $\operatorname{TransportUtility}_{c,z,k}$ = transport utility or disutility between zone $z$ and exchange $k$ for commodity $c$.
- $\operatorname{logsum}_{k \in K}(\cdot)$ = composite utility taken over the eligible exchange alternatives.

Useful diagnostics include `CommodityZUtilities.csv`, `ExchangeResults.csv`, and buying/selling flow matrices.

### 9.2 Technology Choice Within a Zone

For each activity-zone pair, AA evaluates technology or make-use alternatives. An option can differ in commodity inputs, outputs, labor, internal services, and floorspace requirements.

$$
U^{\mathrm{tech}}_{p,a,z}
=
\operatorname{OptionConstant}_{p,a}
+
\operatorname{OptionSizeContribution}_{p,a,z}
+
U^{\mathrm{sell}}_{p,a,z}
+
U^{\mathrm{buy}}_{p,a,z}
$$

**Where:**

- $U^{\mathrm{tech}}_{p,a,z}$ = utility of technology option $p$ for activity $a$ in zone $z$.
- $p$ = technology option or make-use recipe.
- $a$ = activity.
- $z$ = zone in which the technology option is evaluated.
- $\operatorname{OptionConstant}_{p,a}$ = option-specific constant or prior-weight contribution.
- $\operatorname{OptionSizeContribution}_{p,a,z}$ = option-specific size or floorspace contribution in zone $z$.
- $U^{\mathrm{sell}}_{p,a,z}$ = utility contribution from commodities produced or sold by the option.
- $U^{\mathrm{buy}}_{p,a,z}$ = utility contribution from commodities consumed or bought by the option.

The resulting zone-level technology logsum is exposed through `TechnologyChoice.csv` and `ActivityLocations.csv`.

### 9.3 Activity Allocation Across Zones

AA combines the technology or production-consumption utility with size and location-specific terms and allocates the activity total among eligible zones.

For an activity using technology choice:

$$
U_{a,z}
=
U^{\mathrm{techlogsum}}_{a,z}
+
U^{\mathrm{size}}_{a,z}
+
U^{\mathrm{loc}}_{a,z}
$$

**Where:**

- $U_{a,z}$ = total utility of locating activity $a$ in zone $z$.
- $a$ = activity.
- $z$ = candidate activity-location zone.
- $U^{\mathrm{techlogsum}}_{a,z}$ = composite utility of the technology options available to activity $a$ in zone $z$.
- $U^{\mathrm{size}}_{a,z}$ = utility contribution from the allocation size term.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility, including the applicable zone constant and taxes.

The activity-level composite utility is the logsum over eligible zones:

$$
CU_a
=
\frac{1}{\lambda_a}
\ln\left(
\sum_{z \in Z_a}
\exp\left(\lambda_a U_{a,z}\right)
\right)
+
C_a
$$

**Where:**

- $CU_a$ = activity-level composite utility written to `ActivitySummary.csv` for activity $a$.
- $a$ = activity.
- $z$ = candidate zone alternative.
- $Z_a$ = set of eligible zone alternatives for activity $a$.
- $U_{a,z}$ = utility of locating activity $a$ in zone $z$.
- $\lambda_a$ = location-choice dispersion parameter for activity $a$.
- $C_a$ = constant utility attached to the activity-level zone-choice logit model.

This is the value written to `ActivitySummary.csv` and used by NED.

## 10. Exact Construction of `ActivitySummary.csv`

`PIPProcessor.writeActivitySummary()` writes:

```text
Activity,CompositeUtility,Size
```

For each production activity:

- `Activity` is the activity object's name;
- `CompositeUtility` is `AggregateActivity.getUtility()`; and
- `Size` is `AggregateActivity.getTotalAmount()`.

`AggregateActivity.getUtility()` returns the utility of the activity's zone-choice logit model. `ActivitySummary.csv` is therefore written directly from the solved in-memory activity objects. It is not created by externally aggregating `ActivityLocations.csv`.

`ActivityLocations.csv` remains the correct detailed companion because it exposes the zone alternatives and utility components feeding the activity-level logsum.

## 11. Meaning of Composite Utility and Size

### 11.1 Composite Utility

`CompositeUtility` is the activity-level accessibility or attractiveness of the complete eligible zone set. It incorporates every competitive zone and, where applicable, nested technology and commodity accessibility.

It is not a quantity, a price, a single zone's utility, or a simple average. Comparisons should normally be made for the same activity across years or scenarios. Raw magnitudes should not be compared uncritically across unrelated activity classes because utility scales and dispersion parameters differ.

### 11.2 Size

`Size` is the activity object's stored total amount, which AA distributes across zones. It is not calculated by summing a reporting table when the summary is written, although zonal quantity should generally reconcile to it within the accepted numerical tolerance and model rules.

NED uses `Size` in the household weighted-utility calculation. It does not use `Size` in the basic utility ratio for standard activity, trade, construction, or government feedback.


## 12. Verified Logsum and Utility Equations

### 12.1 Evidence Status and Interpretation Boundary

The equations in this section are drawn from two complementary sources:

- the deCAS imjava plementation, which establishes the runtime writer, call path, and final utility assembly; and
- Chapter 6 of the SWIM Model Development Report, asich supplies the conceptual AA equations and parameter notation.

The distinction matters. The outer activity logsum, the two runtime zone-utility forms, and the technology-option calculation are directly supported by the reviewed code. The fuller activity-location equation containing prior-share inertia and additional zonal attributes is the conceptual Chapter 6 specification. Some of those conceptual terms appear to be assembled upstream into runtime inputs such as `SizeTerm` and `ZoneConstant`, rather than appearing as separately named addends in the final reviewed utility methods.

### 12.2 Exact Runtime Path to `ActivitySummary.CompositeUtility`

The verified call path is:

```text
PIPProcessor.writeActivitySummary()
  -> AggregateActivity.getUtility()
    -> logitModelOfZonePossibilities.getUtility(1.0)
      -> LogitModel.getUtility(higherLevelDispersionParameter)
```

`PIPProcessor.writeActivitySummary()` writes one row per `AggregateActivity` using:

```text
Activity         = activity.name
CompositeUtility = activity.getUtility()
Size             = activity.getTotalAmount()
```

`AggregateActivity.getUtility()` calls the zone-choice `LogitModel` with a higher-level dispersion argument of `1.0`. The `LogitModel` then evaluates every zone alternative using the activity's own location dispersion parameter.

### 12.3 Exact Activity-Level Logsum

The reviewed `LogitModel.getUtility(...)` implementation corresponds to:

$$
CU_a = \frac{1}{\lambda_a}
       \ln\left(
         \sum_{z \in Z_a}
         \exp\left(\lambda_a U_{a,z}\right)
       \right)
       + C_a
$$

**Where:**

- $CU_a$ = activity-level composite utility returned by `AggregateActivity.getUtility()`.
- $a$ = activity.
- $z$ = candidate zone alternative.
- $Z_a$ = set of eligible zones for activity $a$.
- $U_{a,z}$ = utility returned by the zone-alternative object for activity $a$ in zone $z$.
- $\lambda_a$ = dispersion parameter of the activity's zone-choice logit model.
- $C_a$ = `LogitModel.constantUtility`, if a constant is assigned.

In source-level terms, the implementation performs:

```text
sum = Σ exp(dispersionParameter * alternative.getUtility(dispersionParameter))
CompositeUtility = ln(sum) / dispersionParameter + constantUtility
```

This equation is the direct implementation basis for `ActivitySummary.CompositeUtility`, not a conceptual approximation.

### 12.4 What the Outer Logsum Represents

The outer logsum summarizes the attractiveness of the complete zone menu for one activity. It reflects both:

- the utility of the strongest zone alternatives; and
- the presence of multiple competitive zone alternatives.

For positive dispersion, as `lambda_a` increases, the logsum approaches the utility of the best alternative. As `lambda_a` becomes smaller, the scaled contribution from having multiple alternatives becomes larger. This is why very small household location-dispersion parameters can produce composite-utility magnitudes that are much larger than those of industry activities.

Utility magnitudes should therefore be interpreted principally for the same activity across scenarios or years. They should not be treated as directly comparable cardinal measures across activities with materially different dispersion parameters and utility scales.

### 12.5 Logit Allocation of the Activity Total

Chapter 6 expresses the allocation of the total activity amount across zones as:

$$
W_{a,z} = TW_a
\frac{\exp\left(\lambda_{l,a} LU_{a,z}\right)}
     {\sum_{z' \in Z_a}
      \exp\left(\lambda_{l,a} LU_{a,z'}\right)}
$$

**Where:**

- $W_{a,z}$ = amount of activity $a$ allocated to zone $z$.
- $TW_a$ = model-wide total amount of activity $a$.
- $a$ = activity.
- $z$ = zone receiving the allocation.
- $z'$ = an alternative competing zone in the denominator.
- $Z_a$ = set of eligible zones for activity $a$.
- $LU_{a,z}$ = location utility of activity $a$ in zone $z$.
- $\lambda_{l,a}$ = location-choice dispersion parameter for activity $a$.

In the implementation, `AggregateActivity.totalAmount` supplies the total allocated through the zone-choice model. The same stored total is written as `ActivitySummary.Size`.

### 12.6 Runtime Zone Utility Without Technology Choice

For the `AggregateDistribution` path, the reviewed code supports:

$$
U_{a,z} = U^{prod}_{a,z}
        + U^{cons}_{a,z}
        + U^{loc}_{a,z}
        + U^{size}_{a,z}
$$

**Where:**

- $U_{a,z}$ = total utility of activity $a$ in zone $z$ for the non-technology-choice path.
- $U^{\mathrm{prod}}_{a,z}$ = production-function utility for the activity-zone pair.
- $U^{\mathrm{cons}}_{a,z}$ = consumption-function utility for the activity-zone pair.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility including taxes.
- $U^{\mathrm{size}}_{a,z}$ = utility contributed by the allocation size term.
- $a$ = activity; $z$ = candidate zone.

with the size contribution:

$$
U^{size}_{a,z} =
\frac{1}{\lambda_{upper}}
\beta_{size,a}
\ln\left(AllocationSizeTerm_{a,z}\right)
$$

**Where:**

- $U^{\mathrm{size}}_{a,z}$ = size-term utility for activity $a$ in zone $z$.
- $a$ = activity; $z$ = candidate zone.
- $\lambda_{\mathrm{upper}}$ = higher-level dispersion parameter passed to the zone alternative; in the outer location model this is the activity location dispersion.
- $\beta_{\mathrm{size},a}$ = `SizeTermCoefficient` for activity $a$.
- $\operatorname{AllocationSizeTerm}_{a,z}$ = allocation size term for activity $a$ in zone $z$, which must be positive when its logarithm is evaluated.

For the outer activity location model, that higher-level argument is the activity's location dispersion parameter because `LogitModel` evaluates each alternative with `alternative.getUtility(this.dispersionParameter)`.

The logarithm requires a valid positive allocation size term for an available alternative. A zero or negative size term can therefore cause an invalid utility unless the alternative is intentionally treated as unavailable elsewhere in the workflow.

### 12.7 Runtime Zone Utility With Technology Choice

For `ActivityInLocationWithLogitTechnologyChoice`, the reviewed code supports:

$$
U_{a,z} = U^{techlogsum}_{a,z}
        + U^{loc}_{a,z}
        + U^{size}_{a,z}
$$

**Where:**

- $U_{a,z}$ = total utility of activity $a$ in zone $z$ for the technology-choice path.
- $U^{\mathrm{techlogsum}}_{a,z}$ = technology-choice composite utility for the activity-zone pair.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility including taxes.
- $U^{\mathrm{size}}_{a,z}$ = allocation size-term utility.
- $a$ = activity; $z$ = candidate zone.

The implementation first loads the zone's buying and selling commodity utilities into the technology-choice object, obtains `tchoice.getUtility(1.0)`, and then adds the location-specific and size terms.

This creates a nested structure:

```text
commodity exchange utilities
  -> technology-option utilities
    -> technology-choice logsum by activity and zone
      -> zone location utility
        -> activity-level zone-choice logsum
          -> ActivitySummary.CompositeUtility
```

### 12.8 Technology-Choice Composite Utility

Chapter 6 defines the technology-choice composite utility as:

$$
CUTech_{a,z} =
\frac{1}{\lambda_{p,a}}
\ln\left(
  \sum_{p \in P_a}
  \exp\left(\lambda_{p,a} UTech_{p,a,z}\right)
\right)
$$

**Where:**

- $CUTech_{a,z}$ = technology-choice composite utility for activity $a$ in zone $z$.
- $a$ = activity; $z$ = zone.
- $p$ = technology option.
- $P_a$ = set of technology options available to activity $a$.
- $UTech_{p,a,z}$ = utility of technology option $p$ for activity $a$ in zone $z$.
- $\lambda_{p,a}$ = technology-choice dispersion parameter for activity $a$.

The Chapter 6 option-utility specification is:

$$
UTech_{p,a,z} =
\frac{1}{\lambda_{p,a}}
\ln\left(OpWeight_{p,a} \cdot ftsize_{p,a,z}\right)
+ UProd_{p,a,z}
+ UCons_{p,a,z}
$$

**Where:**

- $UTech_{p,a,z}$ = utility of technology option $p$ for activity $a$ in zone $z$.
- $p$ = technology option; $a$ = activity; $z$ = zone.
- $\lambda_{p,a}$ = technology-choice dispersion parameter used in the option size term.
- $OpWeight_{p,a}$ = prior weight or option weight for option $p$ of activity $a$.
- $ftsize_{p,a,z}$ = option-specific size or feasible floorspace term in zone $z$.
- $UProd_{p,a,z}$ = weighted utility contribution from commodities produced or sold by the option.
- $UCons_{p,a,z}$ = weighted utility contribution from commodities consumed or bought by the option.

The reviewed `TechnologyOption` code implements the same structure in runtime terms by adding:

- an option constant;
- `ln(option size)` divided by the size-term dispersion parameter;
- weighted buying composite utilities for commodities used by the option; and
- weighted selling composite utilities for commodities produced by the option.

The sign processing occurs through the make-use amount: negative commodity amounts contribute through buying utilities, while positive amounts contribute through selling utilities.

### 12.9 Conceptual Chapter 6 Location-Utility Equation

Chapter 6 gives the fuller conceptual activity-location equation:

$$
LU_{a,z} =
\alpha_{size,a}
\frac{1}{\lambda_{l,a}}
\ln\left(Size_{a,z}\right)
+ \alpha_{inert,a}
\ln\left(PrevW_{a,z} + InertCons_a\right)
+ Constant_{a,z}
+ \sum_{v \in V}\alpha_{a,v}X_{v,z}
+ \alpha_{tech,a}CUTech_{a,z}
$$

**Where:**

- $LU_{a,z}$ = conceptual location utility for activity $a$ in zone $z$.
- $a$ = activity; $z$ = candidate zone.
- $\alpha_{\mathrm{size},a}$ = coefficient on the zonal size term for activity $a$.
- $\lambda_{l,a}$ = location-choice dispersion parameter for activity $a$.
- $Size_{a,z}$ = zonal size opportunity for activity $a$ in zone $z$.
- $\alpha_{\mathrm{inert},a}$ = coefficient on prior-period location inertia.
- $PrevW_{a,z}$ = prior-period amount or share of activity $a$ in zone $z$.
- $InertCons_a$ = activity-specific inertia constant added before taking the logarithm.
- $Constant_{a,z}$ = activity-zone constant.
- $v$ = zonal attribute index; $V$ = set of zonal attributes.
- $X_{v,z}$ = value of zonal attribute $v$ in zone $z$.
- $\alpha_{a,v}$ = coefficient for activity $a$ on zonal attribute $v$.
- $\alpha_{\mathrm{tech},a}$ = coefficient on technology composite utility.
- $CUTech_{a,z}$ = technology-choice composite utility for activity $a$ in zone $z$.

The mappings supported by the attached source analysis are:

| Chapter 6 term | Runtime interpretation |
|---|---|
| `lambda_l,a` | Activity location dispersion loaded into `AggregateActivity` |
| `alpha_size,a` | `SizeTermCoefficient` |
| `Size_a,z` | Zone allocation-size term on the activity-zone alternative |
| `Constant_a,z` | Closely maps to the runtime `ZoneConstant` / location-specific utility term |
| `CUTech_a,z` | Technology logsum returned through `techChoice.getUtility(1.0)` |

The prior-share inertia term and additional zonal attributes do not appear as separate addends in the narrow final utility methods reviewed. The source note therefore interprets them as conceptual components that can be assembled upstream into the zonal inputs consumed by the runtime calculation. DeModelhusers ould not assume that every Chapter 6 symbol has a separately named field in `ActivityLocations.csv`.

### 12.10 Commodity Exchange Utility

Chapter 6 defines selling exchange utility as:

$$
SU_{c,z,k} =
\delta^{s}_{size,c}
\frac{1}{\lambda^{s}_c}
\ln\left(XsSize_{c,k}\right)
+ \delta^{s}_{price,c} Price_{c,k}
+ \delta^{s}_{tran,c} Tran_{c,z,k}
$$

**Where:**

- $SU_{c,z,k}$ = selling utility for commodity $c$ from zone $z$ through exchange location $k$.
- $c$ = commodity; $z$ = producing zone; $k$ = exchange location.
- $\delta^{s}_{\mathrm{size},c}$ = selling-side coefficient on exchange size for commodity $c$.
- $\lambda^{s}_c$ = selling-side exchange-choice dispersion for commodity $c$.
- $XsSize_{c,k}$ = selling exchange-size term for commodity $c$ at exchange $k$.
- $\delta^{s}_{\mathrm{price},c}$ = selling-side price coefficient.
- $Price_{c,k}$ = price of commodity $c$ at exchange $k$.
- $\delta^{s}_{\mathrm{tran},c}$ = selling-side transport coefficient.
- $Tran_{c,z,k}$ = transport utility or disutility from producing zone $z$ to exchange $k$.

and buying exchange utility as:

$$
BU_{c,z,k} =
\delta^{b}_{size,c}
\frac{1}{\lambda^{b}_c}
\ln\left(XbSize_{c,k}\right)
+ \delta^{b}_{price,c} Price_{c,k}
+ \delta^{b}_{tran,c} Tran_{c,k,z}
$$

**Where:**

- $BU_{c,z,k}$ = buying utility for commodity $c$ in zone $z$ through exchange location $k$.
- $c$ = commodity; $z$ = consuming zone; $k$ = exchange location.
- $\delta^{b}_{\mathrm{size},c}$ = buying-side coefficient on exchange size for commodity $c$.
- $\lambda^{b}_c$ = buying-side exchange-choice dispersion for commodity $c$.
- $XbSize_{c,k}$ = buying exchange-size term for commodity $c$ at exchange $k$.
- $\delta^{b}_{\mathrm{price},c}$ = buying-side price coefficient.
- $Price_{c,k}$ = price of commodity $c$ at exchange $k$.
- $\delta^{b}_{\mathrm{tran},c}$ = buying-side transport coefficient.
- $Tran_{c,k,z}$ = transport utility or disutility from exchange $k$ to consuming zone $z$.

The associated commodity composite utilities are:

$$
CUSell_{c,z} =
\frac{1}{\lambda^{s}_c}
\ln\left(
  \sum_{k \in K}
  \exp\left(\lambda^{s}_c SU_{c,z,k}\right)
\right)
$$

**Where:**

- $CUSell_{c,z}$ = selling-side composite utility for commodity $c$ in zone $z$.
- $c$ = commodity; $z$ = producing zone.
- $k$ = exchange location; $K$ = set of eligible exchanges.
- $SU_{c,z,k}$ = selling utility associated with exchange $k$.
- $\lambda^{s}_c$ = selling-side exchange-choice dispersion for commodity $c$.

$$
CUBuy_{c,z} =
\frac{1}{\lambda^{b}_c}
\ln\left(
  \sum_{k \in K}
  \exp\left(\lambda^{b}_c BU_{c,z,k}\right)
\right)
$$

**Where:**

- $CUBuy_{c,z}$ = buying-side composite utility for commodity $c$ in zone $z$.
- $c$ = commodity; $z$ = consuming zone.
- $k$ = exchange location; $K$ = set of eligible exchanges.
- $BU_{c,z,k}$ = buying utility associated with exchange $k$.
- $\lambda^{b}_c$ = buying-side exchange-choice dispersion for commodity $c$.

where exchange size, price, and transport disutility determine the attractiveness of each exchange location. Transport disutility is built from skim attributes, which is the direct conceptual path by which PT/CT times, distances, costs, and tolls enter the lower-level AA accessibility calculation.

### 12.11 End-to-End Utility Stack

```mermaid
flowchart TD
    S[PT / CT skim attributes] --> E[Buying and selling exchange utility]
    P[Exchange prices and size] --> E
    E --> CU[Commodity buy / sell composite utility]
    CU --> TO[Technology-option utility or production / consumption utility]
    TO --> TL[Technology logsum, when enabled]
    TL --> ZU[Activity-zone location utility]
    ZS[Size term, constants, constraints, and preassembled zonal effects] --> ZU
    ZU --> AL[Activity-level zone-choice logsum]
    AL --> AS[ActivitySummary.CompositeUtility]
    AS --> NF[NED scenario/reference feedback calculation]
```

This hierarchy is nested but also participates in AA's coupled equilibrium. Activity allocation changes commodity demand and supply; those changes affect exchanges, flows, and prices; and the changed market conditions feed back into commodity, technology, and location utilities during the AA solution.

### 12.12 Worked Runtime Reconciliation

For `RES_agmin_ag` in beta zone 19, the attached source note reports approximately:

```text
TechnologyLogsum = -14.1767
SizeUtility       =   0.0000
ZoneConstant      =   8.7614
LocationUtility   =  -5.4153
```

The principal runtime terms reconcile as:

```text
-14.1767 + 0.0000 + 8.7614 ≈ -5.4153
```

This illustrates the technology-choice zone-utility form. The activity-level `CompositeUtility` is then the outer logsum over all eligible activity-zone alternatives, not the sum or average of the reported `LocationUtility` column.

For `CNST_res_xxx`, the attached source note reports an activity `CompositeUtility` of approximately `5.0454358788` and `Size` of `4.57628672E9`. Illustrative zone rows show that `TechnologyLogsum + SizeUtility + ZoneConstant` reproduces `LocationUtility` within rounding. The outer logsum then collapses all eligible zone utilities to the one activity-level value written to `ActivitySummary.csv`.

### 12.13 Logsum Validation Procedure

For a selected activity:

1. Read the activity's location dispersion parameter from `ActivitiesI.csv`.
2. Select that activity's eligible zone alternatives from `ActivityLocations.csv`.
3. Exclude alternatives represented as unavailable, such as rows with `LocationUtility = -Infinity` and zero quantity.
4. Compute a numerically stable logsum:

$$
m_a
=
\max_{z \in Z_a}\left(U_{a,z}\right)
$$

**Where:**

- $m_a$ = maximum zone utility among the eligible zones for activity $a$.
- $a$ = activity.
- $z$ = candidate zone.
- $Z_a$ = set of eligible zones for activity $a$.
- $U_{a,z}$ = utility of activity $a$ in zone $z$.
- $\max$ = maximum operator used to identify the largest zone utility for numerical stabilization.

$$
CU_a
=
m_a
+
\frac{1}{\lambda_a}
\ln\left(
\sum_{z \in Z_a}
\exp\left[
\lambda_a\left(U_{a,z}-m_a\right)
\right]
\right)
+
C_a
$$

**Where:**

- $CU_a$ = numerically stabilized activity composite utility.
- $m_a$ = maximum eligible zone utility for activity $a$.
- $a$ = activity; $z$ = candidate zone; $Z_a$ = eligible-zone set.
- $U_{a,z}$ = utility of activity $a$ in zone $z$.
- $\lambda_a$ = activity location dispersion parameter.
- $C_a$ = activity-level constant utility, if assigned.
- Subtracting $m_a$ inside the exponential and adding $m_a$ outside preserves the logsum value while reducing overflow risk.

5. Add an activity-level `constantUtility` only if the runtime configuration assigns one.
6. Compare the result with `ActivitySummary.CompositeUtility` using a documented floating-point tolerance.

The stabilized equation is algebraically equivalent to the reviewed implementation but reduces overflow risk during an independent QA calculation. It is a validation technique, not a claim that the reviewed Java method itself uses this stabilization.

### 12.14 Interpretation Rules for Developers

- Compare `CompositeUtility` for the same activity across scenario and reference runs.
- Do not compare raw utility magnitudes across activity classes without accounting for different dispersion parameters and utility scales.
- Treat `ActivityLocations.csv` as the detailed explanation of zone alternatives, - Trace a utility change from the bottom up: skims and exchange conditions, commodity utilities, technology or production-consumption utility, zone utility, and outer logsum.
- Treat the Chapter 6 inertia and auxiliary zonal terms as conceptual until their exact preprocessing and runtime field mappings are established for the active configuration.
 *(wip)*- Validate unavailable alternatives and logarithmic size inputs before interpreting a reconstructed logsum.


### 12.15 Diagnostic Decomposition of `getUtility()`

This decomposition is useful when a model user needs to determine why an AA activity logsum changed and why the later NED feedback multiplier moved.

At the activity level:

$$
\operatorname{getUtility}_a
=
\frac{1}{\lambda_a}
\ln\left(
\sum_{z \in Z_a}
\exp\left(\lambda_a U_{a,z}\right)
\right)
+ C_a
$$

**Where:**

- $\operatorname{getUtility}_a$ = value returned by `AggregateActivity.getUtility()` for activity $a$.
- $a$ = activity.
- $z$ = candidate zone; $Z_a$ = set of eligible zones for activity $a$.
- $U_{a,z}$ = utility returned by the zone-alternative object.
- $\lambda_a$ = activity location dispersion parameter.
- $C_a$ = constant utility on the activity-level logit model, if assigned.

The diagnostic task is therefore to identify which zone utilities changed, which additive terms changed inside those zone utilities, and which lower-level commodity or technology effects produced those changes.

#### Path A: Zone Utility Without Technology Choice

For `AggregateDistribution`:

$$
U_{a,z}
=
U^{\mathrm{prod}}_{a,z}
+
U^{\mathrm{cons}}_{a,z}
+
U^{\mathrm{loc}}_{a,z}
+
U^{\mathrm{size}}_{a,z}
$$

**Where:**

- $U_{a,z}$ = total zone-alternative utility for activity $a$ in zone $z$ without technology choice.
- $U^{\mathrm{prod}}_{a,z}$ = production-function utility.
- $U^{\mathrm{cons}}_{a,z}$ = consumption-function utility.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility including taxes.
- $U^{\mathrm{size}}_{a,z}$ = allocation size-term utility.
- $a$ = activity; $z$ = candidate zone.

The size contribution is:

$$
U^{\mathrm{size}}_{a,z}
=
\frac{\beta_{\mathrm{size},a}}{\lambda_{\mathrm{upper}}}
\ln\left(\operatorname{AllocationSizeTerm}_{a,z}\right)
$$

**Where:**

- $U^{\mathrm{size}}_{a,z}$ = size utility for activity $a$ in zone $z$.
- $\beta_{\mathrm{size},a}$ = activity-specific `SizeTermCoefficient`.
- $\lambda_{\mathrm{upper}}$ = higher-level dispersion passed into the zone-utility calculation.
- $\operatorname{AllocationSizeTerm}_{a,z}$ = positive allocation size term for the activity-zone alternative.
- $a$ = activity; $z$ = candidate zone.

| Term | Runtime meaning | Primary diagnostic location |
|---|---|---|
| `Uprod` | Production-function overall utility | `ActivityLocations.csv` for the non-technology path and commodity-access diagnostics |
| `Ucons` | Consumption-function overall utility | `ActivityLocations.csv` for the non-technology path and commodity-access diagnostics |
| `Uloc` | Location-specific utility including taxes | `ZoneConstant` or corresponding location-specific field in `ActivityLocations.csv` |
| `Usize` | Logarithmic size contribution | `SizeUtility` in `ActivityLocations.csv`, `SizeTermCoefficient`, and the allocation size-term input |

#### Path B: Zone Utility With Technology Choice

For `ActivityInLocationWithLogitTechnologyChoice`:

$$
U_{a,z}
=
U^{\mathrm{techlogsum}}_{a,z}
+
U^{\mathrm{loc}}_{a,z}
+
U^{\mathrm{size}}_{a,z}
$$

**Where:**

- $U_{a,z}$ = total zone-alternative utility for activity $a$ in zone $z$ with technology choice.
- $U^{\mathrm{techlogsum}}_{a,z}$ = embedded technology-choice logsum.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility including taxes.
- $U^{\mathrm{size}}_{a,z}$ = allocation size-term utility.
- $a$ = activity; $z$ = candidate zone.

`Utechlogsum` is calculated after loading the zone's buying and selling commodity utilities. It is therefore already a composite accessibility measure before it enters the outer activity-zone logsum.

| Term | Runtime meaning | Primary diagnostic location |
|---|---|---|
| `Utechlogsum` | Logsum over technology options in the activity-zone pair | `TechnologyLogsum` in `ActivityLocations.csv`; `TechnologyChoice.csv` |
| `Uloc` | Location-specific utility including taxes | `ZoneConstant` or corresponding field in `ActivityLocations.csv` |
| `Usize` | Logarithmic allocation-size contribution | `SizeUtility` in `ActivityLocations.csv` and size-term inputs |

#### Technology-Option Utility

Each technology option is built from an option constant, a size contribution, and weighted buying and selling commodity utilities:

$$
U^{\mathrm{tech}}_{p,a,z}
\approx
\operatorname{Constant}_{p,a}
+
\operatorname{SizeContribution}_{p,a,z}
+
U^{\mathrm{prod}}_{p,a,z}
+
U^{\mathrm{cons}}_{p,a,z}
$$

**Where:**

- $U^{\mathrm{tech}}_{p,a,z}$ = approximate utility of technology option $p$ for activity $a$ in zone $z$.
- $p$ = technology option; $a$ = activity; $z$ = zone.
- $\operatorname{Constant}_{p,a}$ = option-specific constant or prior-weight term.
- $\operatorname{SizeContribution}_{p,a,z}$ = option-specific size contribution.
- $U^{\mathrm{prod}}_{p,a,z}$ = selling or production utility contribution.
- $U^{\mathrm{cons}}_{p,a,z}$ = buying or consumption utility contribution.
- $\approx$ indicates a diagnostic schematic rather than the literal full runtime statement.

The technology-choice model then calculates:

$$
U^{\mathrm{techlogsum}}_{a,z}
=
\frac{1}{\lambda_{\mathrm{tech},a}}
\ln\left(
\sum_{p \in P_a}
\exp\left(
\lambda_{\mathrm{tech},a}
U^{\mathrm{tech}}_{p,a,z}
\right)
\right)
$$

**Where:**

- $U^{\mathrm{techlogsum}}_{a,z}$ = composite utility of technology options for activity $a$ in zone $z$.
- $a$ = activity; $z$ = zone.
- $p$ = technology option; $P_a$ = set of technology options for activity $a$.
- $U^{\mathrm{tech}}_{p,a,z}$ = utility of option $p$ for the activity-zone pair.
- $\lambda_{\mathrm{tech},a}$ = technology-choice dispersion parameter for activity $a$.

For diagnosis, inspect the option weights, option sizes, make-use coefficients, and the commodity buying and selling utilities that feed the options.

#### Commodity Accessibility Upstream of Zone Utility

Both the production-consumption path and technology-choice path depend on commodity accessibility. Buying and selling composite utilities are logsums over exchange alternatives where exchange size, price, and transport disutility enter.

The diagnostic chain is:

```mermaid
flowchart TD
    TT[Travel time, distance, toll, and cost] --> EX[Exchange-level transport utility]
    SZ[Exchange size] --> EU[Exchange utility]
    PR[Exchange price] --> EU
    EX --> EU
    EU --> CU[Commodity buying / selling composite utility]
    CU --> PC[Production / consumption utility]
    CU --> TU[Technology-option utility]
    TU --> TL[Technology logsum]
    PC --> ZU[Zone utility]
    TL --> ZU
    ZU --> ACU[Activity CompositeUtility]
    ACU --> NF[NED feedback ratio and multiplier]
```

#### Practical Interpretation

`AggregateActivity.getUtility()` should be interpreted as a fully nested activity accessibility measure, not as a raw zonal score. A change in `CompositeUtility` can originate from:

- a changed zone-alternative set;
- production or consumption accessibility;
- technology-option attractiveness;
- exchange prices or exchange sizes;
- transportation time, distance, toll, or cost;
- floorspace and allocation size terms;
- location-specific constants, taxes, or constraints; or
- activity, technology, or commodity dispersion parameters.

### 12.16 Diagnostic Sequence for a Changed NED Feedback Result

For an activity whose NED feedback multiplier changed:

1. Confirm that the scenario and reference `ActivitySummary.csv` files represent the intended prior period.
2. Recalculate the scenario/reference utility ratio and elasticity-adjusted multiplier.
3. Compare `CompositeUtility` for the same activity between scenario and reference.
4. Compare eligible `LocationUtility` values in `ActivityLocations.csv`.
5. Determine which zone-utility component changed:
   - `TechnologyLogsum`, or
   - `ProductionUtility` and `ConsumptionUtility`,
   - `SizeUtility`, or
   - `ZoneConstant` / location-specific utility.
6. If `TechnologyLogsum` changed, inspect `TechnologyChoice.csv`, option weights, option sizes, and make-use coefficients.
7. If production, consumption, or technology utility changed, inspect `CommodityZUtilities.csv`, `ExchangeResults.csv`, commodity flows, and the governing skims.
8. Confirm whether the change is consistent with same-period inputs or next-period feedback timing.
9. Record the dominant component and the linked model input in the activity-level feedback audit.

The sequence does not imply that all terms are independently identifiable in every output configuration. When a component is not emitted directly, use the closest available runtime diagnostic and clearly label any reconstructed value as a QA calculation.


## 13. NED Feedback Calculation

For non-household categories:

```text
feedback_ratio
  = scenario_prior_composite_utility
    / reference_prior_composite_utility
    - 1

feedback_multiplier
  = 1 + ned.feedback_elasticity * feedback_ratio

adjusted_forecast_ratio
  = baseline_year_to_year_ratio * feedback_multiplier
```

Feedback modifies the baseline NED trend. It does not replace the trend.

### 13.1 Household Feedback

NED forms one size-weighted household composite utility from the `HH...` rows and applies the resulting factor to the population categories. The audit output should show:

- included household activity;
- scenario and reference `CompositeUtility`;
- `Size` weight;
- weighted contribution;
- total weight;
- weighted-average utility;
- feedback ratio; and
- final multiplier.

## 14. Module Interfaces and Timing

### 14.1 AA and NED / EF

| Direction | Information | Timing | Role |
|---|---|---|---|
| NED -> AA | Production totals | Same period | Provides model-wide activity controls that AA allocates spatially |
| AA -> NED | Economic feedback adjustment | Next-period feedback | Modifies later NED forecasts when feedback is enabled |

NED is a same-period upstream source to AA. AA does not revise those same-period NED controls after the AA solve. Instead, the AA activity-logsum signal is carried through the EF feedback path and can affect a later NED period.

In the implementation documented in this guide, `ActivitySummary.csv` is the direct AA output read by the NED feedback code. `CompositeUtility` represents the activity-level logsum, and `Size` is used only to weight household activities. The conceptual architecture and implementation can therefore be aligned as:

```text
Conceptual architecture: AA activity logsums -> EF -> later NED
Current implementation:  prior-period AA ActivitySummary.csv -> NED feedback calculation
```

### 14.2 AA and SPG

| Direction | Information | Timing | Role |
|---|---|---|---|
| NED -> SPG | Employment by industry | Same period | Supplies an economic control to SPG |
| SPG -> AA | Household labor by zone | Same period | Supplies spatial household-labor information to AA |
| SPG -> PT | Synthetic population | Same period | Supplies the population used by person travel modeling |

Developers should trace `spg.input.data`, configured AA household types, mapping to `HH` activities, units, model year, household-total reconciliation, and the rows included in the NED household feedback calculation.

### 14.3 AA and ALD

| Direction | Information | Timing | Role |
|---|---|---|---|
| NED -> ALD | Construction dollar totals | Same period | Supplies construction controls directly to ALD |
| AA -> ALD | Space prices and occupied-space demand | Next-period feedback | Carries AA market and occupied-space conditions into the following ALD period |
| ALD -> AA | Space inventory | Next-period feedback | Carries the developed floorspace inventory into the following AA period |

AA and ALD therefore have a two-way **lagged land-use feedback** relationship:

```text
AA(t) space prices and occupied-space demand -> ALD(next period)
ALD(t) space inventory -> AA(next period)
```

The workflow should not describe ALD as consuming AA space prices or occupied-space demand in the same period. For development and troubleshooting, trace `ald.input.data`, `FloorspaceI.csv`, `FloorspaceW.csv`, `FloorspaceInventory.csv`, floorspace types, geography, and exchange-size calculations, while confirming the model period represented by each file.

### 14.4 AA and PT

| Direction | Information | Timing | Role |
|---|---|---|---|
| AA -> PT | Labor-dollar flows | Same period | Supplies economic interaction flows to person travel modeling |
| PT -> AA | Mode-choice logsums | Next-period feedback | Carries person-travel accessibility into the following AA period |
| VISUM -> PT | Travel time and cost | Next-period feedback | Updates person-travel impedance for the following PT period |

The AA-PT interface operates in both directions on different schedules:

```text
AA(t) labor-dollar flows -> PT(t)
PT(t) mode-choice logsums -> AA(next period)
```

### 14.5 AA and CT

| Direction | Information | Timing | Role |
|---|---|---|---|
| AA -> CT | Commodity-dollar flows | Same period | Supplies economic commodity-flow information to commercial travel modeling |
| CT -> VISUM | OD trip matrices | Same period | Supplies commercial vehicle trip matrices for assignment |
| VISUM -> CT | Travel time and cost | Next-period feedback | Updates commercial travel impedance for the following CT period |

### 14.6 Interface Documentation Rule

For every AA interface, document:

1. whether the model-flow arrow is solid or dashed;
2. whether the transfer is same-period or next-period feedback;
3. the data carried by the interface;
4. the producing and consuming modules;
5. any alpha-to-beta or beta-to-alpha geography conversion; and
6. the model year represented by the corresponding file or matrix.


## 15. Input Dependency Matrix

| Input or setting | Source | AA use | NED sensitivity | Key checks | Common failures |
|---|---|---|---|---|---|
| `aa.properties` | Scenario configuration | Paths, launch, preprocessing, interfaces | Controls all expected AA inputs | Resolve paths and compare scenario/reference | Wrong year, stale property copy, incorrect class |
| `ActivityTotalsI/W.csv` | NED, base data, preprocessor | Activity totals | High | Keys, units, totals, year | Missing activity, stale W file, unit mismatch |
| `ActivitiesI.csv` | Base parameters | Activity type and behavioral parameters | High | Unique activities, valid dispersion | Missing activity, invalid parameter |
| `ActivitiesZonalValuesI/W.csv` | Prior/base/preprocessor | Initial quantity, size term, zone constant | High | Activity-zone coverage, finite values | Missing zones, invalid size, unintended unavailable zone |
| `TechnologyOptionsI/W.csv` | Base/preprocessor | Make-use alternatives | High | Activity-option keys and coefficients | Missing option, malformed coefficient |
| `CommoditiesI.csv` | Base parameters | Commodity and exchange behavior | High | Commodity naming and parameter signs | Key mismatch, invalid dispersion |
| `FloorspaceI/W.csv` | ALD/base/current outputs | Capacity and technology inputs | High for location-sensitive activities | Zone/type coverage and units | Missing type, stale inventory |
| `ActivityConstraintsI.csv` | Scenario/base | Constrained allocation | Can dominate allocation | Constraint intent and units | Unintended binding constraint |
| `ExchangeImportExportI.csv` | Template and `retexchange.py` | Exchange size/external market | High for trade/retail | Commodity/LUZ coverage | Zero size, stale mapping |
| `ExchangeResultsI.csv` | Prior/base | Starting price and market state | High | Finite price and exchange coverage | Missing exchange, extreme start price |
| Skims | PT/CT | Transport impedance | High for accessibility | Dimensions, order, units, year | Wrong matrix/year/zone system |
| SPG controls | SPG | Household activity totals | High for HH feedback | HH keys and totals | Category mismatch |
| NED forecast files | NED | Updated totals and ratios | Direct | Keys, year, units | Missing row, zero denominator |

## 16. AA Outputs, Consumers, and Timing

| AA output or result | Content | Consumer or use | Timing |
|---|---|---|---|
| Labor-dollar flows | Labor-related economic flows | PT | Same period |
| Commodity-dollar flows | Commodity economic flows | CT | Same period |
| Activity logsums / `ActivitySummary.CompositeUtility` | Activity-level accessibility signal | EF and later NED feedback implementation | Next-period feedback |
| Space prices | Solved space-market price information | ALD | Next-period feedback |
| Occupied-space demand | Activity demand for occupied space | ALD | Next-period feedback |
| `ActivityLocations.csv` | Activity-zone quantity and utility components | Developer trace and composite-utility diagnostics | Same AA run output |
| `ActivityLocations2.csv` | Additional activity-location detail, where enabled | Supplemental diagnostics | Same AA run output |
| `ActivitySummary.csv` | Activity-level utility and size | Direct input to the implemented later-period NED feedback calculation | Next-period feedback use |
| `ActivityTotalsW.csv` | Working activity totals | Scale and preprocessing QA | Same AA run output |
| `ExchangeResults.csv` | Prices and exchange quantities | Market-clearing and price diagnostics | Same AA run output |
| Commodity-flow diagnostics | Buying and selling flows | Freight and market diagnostics | Same AA run output |
| Labor/employment diagnostics | Labor demand, supply, and employment | Socioeconomic and travel-model diagnostics | Same AA run output |
| `TechnologyChoice.csv` | Technology outcomes | Make-use and floorspace diagnostics | Same AA run output |
| `CommodityZUtilities.csv` | Buying and selling accessibility | Explain lower-level utility changes | Same AA run output |
| Logs and convergence diagnostics | Runtime and convergence state | Determine whether AA outputs are valid | Same AA run output |

The timing column distinguishes outputs consumed by another component during the current period from information intentionally carried into a later period. Diagnostic files are labeled by when they are produced; their inclusion does not imply that every downstream module reads them directly.


## 17. Reference Scenario and Utility Archive Requirements

A feedback-enabled run requires compatible scenario and reference results for the same prior model year.

Required controls include:

- prior-year scenario `ActivitySummary.csv`;
- matching prior-year reference `ActivitySummary.csv`;
- consistent activity naming;
- compatible AA parameterization and utility scale;
- documented scenario/reference paths;
- configured reference-scenario base year;
- feedback start year;
- feedback elasticity; and
- population-feedback setting.

Before feedback calculation, verify:

1. Both summaries represent the same model year.
2. Scenario and reference paths are not reversed.
3. Every required activity occurs in both files.
4. Household weighting uses the intended `HH` rows.
5. The reference utility is not zero or near zero.
6. Archived files were not overwritten.

## 18. Evaluation Findings and Official-Use Guidance

** To be inserted after NED work **

## 19. Scenario Configuration Record

Each official run should archive:

```text
ScenarioName
ReferenceScenarioName
ModelYear
FeedbackEnabled
FeedbackElasticity
FeedbackStartYear
PopulationFeedbackEnabled
BridgeRestrictionScenario
TruckTollPerRestrictedBridge
TollSkimCorrectionVersion
ScenarioActivitySummaryPath
ReferenceActivitySummaryPath
```

The archive should make it possible to reconstruct the feedback multiplier without relying on undocumented scenario knowledge.

## 20. Recommended Composite Utility Diagnostics

### 20.1 Activity-Level Feedback Audit

One row per model year, scenario, and activity:

```text
ModelYear
ScenarioName
ReferenceScenarioName
Activity
ActivityType
ScenarioCompositeUtility
ReferenceCompositeUtility
ScenarioSize
ReferenceSize
FeedbackRatio
FeedbackElasticity
FeedbackMultiplier
BaselineForecastRatio
AdjustedForecastRatio
FeedbackStartYear
PopulationFeedbackEnabled
TruckTollPerRestrictedBridge
```

### 20.2 Zone-Level Utility Audit

One row per year, scenario, activity, and zone:

```text
ModelYear
ScenarioName
Activity
ZoneNumber
Quantity
TechnologyLogsum
ProductionUtility
ConsumptionUtility
SizeUtility
ZoneConstant
LocationUtility
EligibleAlternative
ConstraintValue
```

### 20.3 Household Feedback Audit

```text
ModelYear
ScenarioName
ReferenceScenarioName
HouseholdActivity
ScenarioCompositeUtility
ReferenceCompositeUtility
ScenarioSizeWeight
ReferenceSizeWeight
ScenarioWeightedContribution
ReferenceWeightedContribution
ScenarioWeightedHouseholdUtility
ReferenceWeightedHouseholdUtility
FeedbackRatio
FeedbackMultiplier
```

Lower-level commodity and technology details should be stored in normalized companion tables linked by year, scenario, activity, zone, commodity, and technology option.

## 21. Validation Cookbook

### Validation 1: Activity Coverage

1. Extract keys from the five NED forecast files.
2. Apply the implemented trade-name normalization.
3. Compare with `ActivityTotalsW.csv`, `ActivitiesI.csv`, and `ActivitySummary.csv`.
4. Check construction and government special keys separately.
5. Report missing, duplicate, and unused keys.

### Validation 2: Activity Summary and Totals

1. Confirm AA completed and wrote `ActivitySummary.csv`.
2. Verify the header is `Activity,CompositeUtility,Size`.
3. Confirm unique activity keys and finite values.
4. Compare `Size` with `ActivityTotalsW.csv` and zonal quantity for selected activities.
5. Confirm the file is in the intended year directory.

### Validation 3: Composite Utility Reconstruction

1. Select an activity and read its location dispersion parameter.
2. Read eligible `LocationUtility` values from `ActivityLocations.csv`.
3. Exclude unavailable alternatives.
4. Apply the same logsum calculation as `LogitModel`.
5. Compare with `ActivitySummary.CompositeUtility`.
6. Investigate constants, precision, omitted alternatives, or specialized runtime behavior where differences remain.

### Validation 4: Household Weighting

1. Select all intended `HH` rows in scenario and reference summaries.
2. Multiply utility by `Size` for each row.
3. Divide summed weighted utility by total household `Size`.
4. Compare scenario and reference weighted averages.
5. Apply elasticity.
6. Confirm the factor is applied to the intended population categories.

### Validation 5: Feedback Multiplier

1. Confirm scenario and reference summaries represent the same prior year.
2. Calculate `scenario / reference - 1`.
3. Calculate `1 + elasticity * feedback_ratio`.
4. Multiply the baseline NED ratio by the feedback multiplier.
5. Compare with the NED output.
6. Archive all calculation components.

### Validation 6: Toll-Skim Propagation

1. Confirm the scenario uses the corrected Visum assignment settings.
2. Identify a restricted bridge and its assigned truck toll.
3. Confirm the assignment period reads the intended time-of-day toll.
4. Confirm the corresponding toll skim contains the intended value.
5. Confirm AA reads the corrected skim year and matrix.
6. Compare commodity and activity utility with a no-toll or lower-toll run.

### Validation 7: Reference-Scenario Stability

1. Run the reference scenario with the selected future feedback start year.
2. Confirm scenario and reference inputs are identical where intended.
3. Verify feedback ratios remain at or near identity subject to numerical tolerance.
4. Investigate cumulative divergence before using the configuration for official alternatives.

### Validation 8: Elasticity Bookends

1. Run the same scenario at `0.50`, `0.75`, and `1.00`.
2. Hold the feedback start year, toll, population setting, and reference scenario constant.
3. Compare utility ratios, multipliers, activity totals, and population totals by year.
4. Flag non-monotonic, oscillating, or unexpectedly amplified results.

## 22. Troubleshooting Decision Tree

```text
CompositeUtility changed
  |
  +-- Did activity Size change?
  |     +-- Trace NED forecast, ActivityTotalsI/W, and preprocessing.
  |
  +-- Did eligible zones or constraints change?
  |     +-- Check ActivitiesZonalValues and ActivityConstraintsI.
  |
  +-- Did SizeUtility change?
  |     +-- Check floorspace, allocation size terms, ALD, and prior allocation.
  |
  +-- Did TechnologyLogsum change?
  |     +-- Check TechnologyOptions, coefficients, option weights, and floorspace.
  |
  +-- Did commodity utilities change?
  |     +-- Check exchange size, prices, flows, and PT/CT skims.
  |
  +-- Did toll skims change as intended?
  |     +-- Check time-of-day assignment, skim generation, matrix year, and units.
  |
  +-- Did ZoneConstant change?
  |     +-- Check zonal inputs, taxes, constants, and preprocessing.
  |
  +-- Did runtime configuration change?
        +-- Check ActivitiesI, aa.properties, JARs, and classpath.
```

## 23. Change-Impact Matrix

| Change | First affected component | Likely outputs | NED feedback pathway |
|---|---|---|---|
| NED activity forecast | Activity total/preprocessing | Totals, quantities, prices, utility | Activity ratio |
| NED trade forecast | Import/export activities | Exchanges and commodity flows | Trade ratio |
| Construction forecast | Construction activities | Demand, allocation, utilities | Construction ratio |
| Government forecast | Government activities | Totals and utilities | Government ratio |
| Population/SPG control | Household activities | HH allocation, labor, consumption | Weighted HH ratio |
| PT mode-choice logsum feedback | Later-period AA accessibility context | Activity-location utility | Composite utility in the later AA period |
| VISUM travel-time/cost feedback | Later-period PT and CT impedance | Travel demand and later AA accessibility pathways | Later-period composite utility effects |
| Toll-skim correction | Transport utility seen by AA | Accessibility and composite utility | Feedback multiplier |
| ALD space inventory feedback | Later-period AA floorspace context | Size terms, technology feasibility, and location utility | Composite utility in the later AA period |
| Technology coefficient change | Make-use recipe | Demand, supply, prices, logsum | Composite utility |
| Activity constraint change | Eligible/constrained zones | Quantity and outer logsum | Composite utility |
| Feedback start year | NED feedback timing | Cumulative outer-year forecast | Compounding period |
| Elasticity | NED multiplier | Later-year forecast controls | Dampens/amplifies utility gap |
| Population feedback setting | NED population update | Population and HH controls | Demographic feedback |
