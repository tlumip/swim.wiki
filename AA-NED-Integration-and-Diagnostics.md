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


### 7.4 AA Preprocessor

Observed settings controlling the Oregon-specific preprocessing path include:

- `pprocessor.class`;
- `aa.NEDandALDInputs`;
- `aa.updateActivityAndTechnology`; and
- `aa.readActivityDollarDataForPI`.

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

$$CU_{c,z}=\text{logsum}_{k \in K}\left(\text{ExchangeSize}_{c,k}+\text{Price}_{c,k}+\text{TransportUtility}_{c,z,k}\right)$$

**Where:**

- $CU_{c,z}$ = composite accessibility measure for commodity $c$ from zone $z$.
- $c$ = commodity being bought or sold.
- $z$ = production or consumption zone for which commodity accessibility is evaluated.
- $k$ = candidate exchange location.
- $K$ = set of eligible exchange locations.
- $\text{ExchangeSize}_{c,k}$ = size or attractiveness term for commodity $c$ at exchange $k$.
- $\text{Price}_{c,k}$ = price of commodity $c$ at exchange $k$.
- $\text{TransportUtility}_{c,z,k}$ = transport utility or disutility between zone $z$ and exchange $k$ for commodity $c$.
- $\text{logsum}_{k \in K}(\cdot)$ = composite utility taken over the eligible exchange alternatives.

In this scenario, these utilities can be read from `CommodityZUtilities.csv`. For example, suppose commodity `SCTG01_FKP_LVSK` has buying utility values of `1.677` in zone `19` and `1.677` in zone `1044`. In this context, buying utility represents the accessibility of that commodity to activities located in the zone.

Using only these two exchange-location utilities to illustrate the logsum step:

$$
CU\approx\ln\left(e^{1.677}+e^{1.677}\right)=\ln(10.700)=2.370
$$

In the full model run, AA sums over all eligible exchange locations, not only these two, but this simplified calculation shows how multiple alternatives are combined into one accessibility signal. In the same file, `SizeComponent` represents the exchange-size contribution, `PriceComponent` represents the price contribution, and transport is represented by the sum of `TransportComponent1` through `TransportComponent4`. For zone `19`, these components are approximately `2.326`, `-0.942`, and `-0.018`, with an additional `VariationComponent` of `0.310`, and together they sum to about `1.677`.

This type of commodity accessibility value then serves as an input to the next step. In Section 9.2, values of this kind are used in the buy or consume and sell, generate, or produce terms inside technology utility, so Section 9.1 provides the upstream accessibility inputs to the Section 9.2 calculation.

### 9.2 Technology Choice Within a Zone

For each activity-zone pair, AA evaluates technology or make-use alternatives. An option can differ in commodity inputs, outputs, labor, internal services, and floorspace requirements.

$$U^{\mathrm{tech}}_{p,a,z}=\text{OptionConstant}_{p,a}+\text{OptionSizeContribution}_{p,a,z}+U^{\mathrm{sell}}_{p,a,z}+U^{\mathrm{buy}}_{p,a,z}$$

**Where:**

- $U^{\mathrm{tech}}_{p,a,z}$ = utility of technology option $p$ for activity $a$ in zone $z$.
- $p$ = technology option or make-use recipe.
- $a$ = activity.
- $z$ = zone in which the technology option is evaluated.
- $\text{OptionConstant}_{p,a}$ = option-specific constant or prior-weight contribution.
- $\text{OptionSizeContribution}_{p,a,z}$ = option-specific size or floorspace contribution in zone $z$.
- $U^{\mathrm{sell}}_{p,a,z}$ = utility contribution from commodities produced or sold by the option.
- $U^{\mathrm{buy}}_{p,a,z}$ = utility contribution from commodities consumed or bought by the option.

In this scenario, these technology options can be read from `TechnologyOptionsI.csv`. Consider a household such as `HH0to8k1to2, cluster1`. In practical terms, this option represents a lifestyle recipe: it uses a housing type (for example, single-family floorspace), buys or consumes household commodities and services, supplies labor to occupation or industry categories, and generates outputs such as waste-related commodity flows.

Suppose that in one zone `HH0to8k1to2, cluster1` buys or consumes two `SCTG` commodity flows with accessibility values `1.200` and `0.900`, weighted by make-use amounts `2.0` and `1.5`. The buy/consume part is then:

$$
U^{\mathrm{buy}}_{p,a,z}=(2.0)(1.200)+(1.5)(0.900)=3.750
$$

Suppose the same `HH0to8k1to2, cluster1` sells/generates two outputs (for example labor and waste-related flow) with accessibility values `0.700` and `0.300`, weighted by make-use amounts `0.8` and `0.4`. The sell/generate part is then:

$$
U^{\mathrm{sell}}_{p,a,z}=(0.8)(0.700)+(0.4)(0.300)=0.680
$$

If the option constant is `0.500` and the option size contribution is `0.200`, the option utility becomes:

$$
U^{\mathrm{tech}}_{p,a,z}=0.500+0.200+0.680+3.750=5.130
$$

This type of option utility value is then combined with other options for the same activity and zone through the option logsum, which becomes `TechnologyLogsum` in the next step. In other words, Section 9.2 takes commodity accessibility inputs from Section 9.1 and produces the technology term that is used in Section 9.3.

Other rows for the same household activity, such as `cluster10` or `cluster100`, represent different mixes of floorspace, commodity use, labor supply, and byproduct outputs, so they produce different utility values. AA then applies the option logsum across all `OptionName` values for that activity in that zone.

### 9.3 Activity Allocation Across Zones

AA combines the technology or production-consumption utility with size and location-specific terms and allocates the activity total among eligible zones.

For an activity using technology choice:

$$U_{a,z}=U^{\mathrm{techlogsum}}_{a,z}+U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}$$

**Where:**

- $U_{a,z}$ = total utility of locating activity $a$ in zone $z$.
- $a$ = activity.
- $z$ = candidate activity-location zone.
- $U^{\mathrm{techlogsum}}_{a,z}$ = composite utility of the technology options available to activity $a$ in zone $z$.
- $U^{\mathrm{size}}_{a,z}$ = utility contribution from the allocation size term.
- $U^{\mathrm{loc}}_{a,z}$ = location-specific utility, including the applicable zone constant and taxes.

In this scenario, these zone-level utilities can be read from `ActivityLocations.csv`. Consider activity `RES_agmin_ag` in two zones: `ZoneNumber = 19` and `ZoneNumber = 504`.

Each record combines three components into one final zone utility (`LocationUtility`). `TechnologyLogsum` is the technology-access term from Section 9.2. `SizeUtility` is the size-term contribution for that activity-zone pair; it reflects the activity's size response (for example `SizeTermCoefficient` in `ActivitiesI.csv`) applied to the runtime allocation size term loaded during AA setup. `ZoneConstant` is the zone-specific baseline attractiveness term for that same activity-zone pair, loaded as the location-specific constant in AA setup.

The examples form one calculation chain: Section 9.1 calculates commodity accessibility, Section 9.2 uses those values to calculate option utility and then `TechnologyLogsum`, and Section 9.3 combines that technology term with $U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}$ to produce `LocationUtility` and allocate `Quantity`.

For activity `RES_agmin_ag` in `ZoneNumber = 19`, suppose `TechnologyLogsum = -14.177`, `SizeUtility = 0.000`, `ZoneConstant = 8.761`, and `LocationUtility = -5.415`. The calculation is:

$$
U_{a,z}=U^{\mathrm{techlogsum}}_{a,z}+U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}=-14.177+0.000+8.761=-5.415
$$

For activity `RES_agmin_ag` in `ZoneNumber = 504`, suppose `TechnologyLogsum = -4.777`, `SizeUtility = 0.000`, `ZoneConstant = 2.383`, and `LocationUtility = -2.394`. The calculation is:

$$
U_{a,z}=U^{\mathrm{techlogsum}}_{a,z}+U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}=-4.777+0.000+2.383=-2.394
$$

Because `ZoneNumber = 504` has the higher (less negative) `LocationUtility`, it receives a larger `Quantity` in this year (for example `2.700e8` versus `1.068e8`).

$$
U_{a,z}=U^{\mathrm{techlogsum}}_{a,z}+U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}=-14.177+0.000+8.761=-5.415
$$

For the activity in `ZoneNumber = 504`, suppose `TechnologyLogsum = -4.777`, `SizeUtility = 0.000`, `ZoneConstant = 2.383`, and `LocationUtility = -2.394`. The calculation is:

$$
U_{a,z}=U^{\mathrm{techlogsum}}_{a,z}+U^{\mathrm{size}}_{a,z}+U^{\mathrm{loc}}_{a,z}=-4.777+0.000+2.383=-2.394
$$

Because `ZoneNumber = 504` has the higher (less negative) `LocationUtility`, it receives a larger `Quantity` in this year (for example `2.700e8` versus `1.068e8`).

The activity-level composite utility is the logsum over eligible zones:

$$CU_a=\frac{1}{\lambda_a}\ln\left(\sum_{z \in Z_a}\exp\left(\lambda_a U_{a,z}\right)\right)+C_a$$

**Where:**

- $CU_a$ = activity-level composite utility written to `ActivitySummary.csv` for activity $a$.
- $a$ = activity.
- $z$ = candidate zone alternative.
- $Z_a$ = set of eligible zone alternatives for activity $a$.
- $U_{a,z}$ = utility of locating activity $a$ in zone $z$.
- $\lambda_a$ = location-choice dispersion parameter for activity $a$.
- $C_a$ = constant utility attached to the activity-level zone-choice logit model.

In this expression, `\lambda_a` is the activity-specific location dispersion parameter, which comes from the activity definition (for example `LocationDispersionParameter` in `ActivitiesI.csv`). It controls how strongly allocation concentrates in the highest-utility zones versus spreading across many zones. `C_a` is an activity-level constant term on the zone-choice logit. It is separate from zone-specific `ZoneConstant` values in `ActivityLocations.csv`, and in many runs it is effectively zero unless a nonzero activity-level constant is specified in model setup.

In this scenario, these activity-level outputs are reported in `ActivitySummary.csv`. After AA completes the zone-level utility and allocation steps, it writes one row per `Activity` with `CompositeUtility` and `Size`.

To connect this to the earlier examples, Section 9.3 first computes zone-level `LocationUtility` values (for example `-5.415` and `-2.394` for `RES_agmin_ag`) and then allocates `Quantity` across zones based on those relative utilities. The activity-level `CompositeUtility` in `ActivitySummary.csv` is the logsum over the full eligible-zone set.

Assume, `RES_agmin_ag` has `CompositeUtility = 8.055` and `Size = 6.676e9`, while `CNST_res_xxx` has `CompositeUtility = 5.045` and `Size = 4.576e9`. This would show that `RES_agmin_ag` has the stronger overall accessibility signal across its full zone menu, while `CNST_res_xxx` has the smaller modeled activity total. As in the earlier sections, both values should be interpreted as outputs of the same three-layer chain: commodity accessibility (Section 9.1), technology choice (Section 9.2), and zone allocation (Section 9.3).

These are the activity-level accessibility signals NED uses in the feedback equations described above.

## 10. Meaning of Composite Utility and Size

### 10.1 Composite Utility

`CompositeUtility` is the activity-level accessibility or attractiveness of the complete eligible zone set. It incorporates every competitive zone and, where applicable, nested technology and commodity accessibility.

### 10.2 Size

`Size` is the activity's total amount, which AA distributes across zones.

NED uses `Size` in the household weighted-utility calculation. It does not use `Size` in the basic utility ratio for standard activity, trade, construction, or government feedback.


## 11. NED Feedback Calculation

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

Feedback modifies the baseline NED trend.

### 11.1 Household Feedback

NED forms one size-weighted household composite utility from the `HH...` rows and applies the resulting factor to the population categories. The audit output should show:

- included household activity;
- scenario and reference `CompositeUtility`;
- `Size` weight;
- weighted contribution;
- total weight;
- weighted-average utility;
- feedback ratio; and
- final multiplier.

The next sections inventory the inputs that shape this workflow and the outputs available to verify it.

## 12. Input Dependency Matrix

| Input or setting | Source | AA use | NED sensitivity | Key checks |
|---|---|---|---|---|
| `aa.properties` | Scenario configuration | Paths, launch, preprocessing, interfaces | Controls all expected AA inputs | Resolve paths and compare scenario/reference |
| `ActivityTotalsI/W.csv` | NED, base data, preprocessor | Activity totals | High | Keys, units, totals, year |
| `ActivitiesI.csv` | Base parameters | Activity type and behavioral parameters | High | Unique activities, valid dispersion |
| `ActivitiesZonalValuesI/W.csv` | Prior/base/preprocessor | Initial quantity, size term, zone constant | High | Activity-zone coverage, finite values |
| `TechnologyOptionsI/W.csv` | Base/preprocessor | Make-use alternatives | High | Activity-option keys and coefficients |
| `CommoditiesI.csv` | Base parameters | Commodity and exchange behavior | High | Commodity naming and parameter signs |
| `FloorspaceI/W.csv` | ALD/base/current outputs | Capacity and technology inputs | High for location-sensitive activities | Zone/type coverage and units |
| `ActivityConstraintsI.csv` | Scenario/base | Constrained allocation | Can dominate allocation | Constraint intent and units |
| `ExchangeImportExportI.csv` | Template and `retexchange.py` | Exchange size/external market | High for trade/retail | Commodity/LUZ coverage |
| `ExchangeResultsI.csv` | Prior/base | Starting price and market state | High | Finite price and exchange coverage |
| Skims | PT/CT | Transport impedance | High for accessibility | Dimensions, order, units, year |
| SPG controls | SPG | Household activity totals | High for HH feedback | HH keys and totals |
| NED forecast files | NED | Updated totals and ratios | Direct | Keys, year, units |

## 13. AA Outputs, Modules, and Timing

| AA output or result | Content | Module/Use | Timing |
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


## 14. Evaluation Findings and Official-Use Guidance

** To be inserted after NED work **

## 15. Scenario Configuration Record

Each scenario run should archive:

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

## 16. Recommended Composite Utility Diagnostics

### 16.1 Activity-Level Feedback Audit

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

### 16.2 Zone-Level Utility Audit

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

### 16.3 Household Feedback Audit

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

Store lower-level commodity and technology details in separate normalized tables. Link each table to the audit data using the relevant identifiers: year, scenario, activity, zone, commodity, and technology option.

## 17. Validation Cookbook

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

## 18. Troubleshooting Decision Tree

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

## 19. Change-Impact Matrix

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
