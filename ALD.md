# Aggregate Land Development

The ALD module is an R program located in /[scenario_name]/model/code/ and consists of the following programs:
  - ALD.R
  - ALD_Inputs.R
  - ALD_Functions.R

The input files for ALD are listed in the following table.  The properties for ALD are fully listed in the last table.
  - `scenario_name\inputs\parameters\`:[`ALDAsc1.RgFn.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc1.RgFn.csv) Non Residential Alternative Specific Constants to Allocate Regional Construction Dollars to Floorspace Types Increases
  - `scenario_name\inputs\parameters\`:[`ALDAsc1.RgFr.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc1.RgFr.csv) Residential Alternative Specific Constants to Allocate Regional Construction Dollars to Floorspace Types Increases
  - `scenario_name\inputs\parameters\`:[`ALDAsc2.RgFn.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc2.RgFn.csv) Non Residential Alternative Specific Constants to Allocate Regional Construction Dollars to Floorspace Types Decreases
  - `scenario_name\inputs\parameters\`:[`ALDAsc2.RgFr.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc2.RgFr.csv) Residential Alternative Specific Constants to Allocate Regional Construction Dollars to Floorspace Types Decreases
  - `scenario_name\inputs\parameters\`:[`ALDAsc3.RgFc.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc3.RgFc.csv) ALD Allocation to Floorspace Types Alternative Specific Constants for Increases
  - `scenario_name\inputs\parameters\`:[`ALDAsc4.RgFc.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDAsc4.RgFc.csv) ALD Allocation to Floorspace Types Alternative Specific Constants for Decreases
  - `scenario_name\inputs\parameters\`:[`ALDNresCoefficients.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDNresCoefficients.csv) ALD Parameters for Allocation to Non Residential Floorspace Types
  - `scenario_name\inputs\parameters\`:[`ALDResCoefficients.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ALDResCoefficients.csv) ALD Parameters for Allocation to Residential Floorspace Types
  - `scenario_name\inputs\parameters\`:[`ConstructionCosts.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/ConstructionCosts.csv) Modelwide space construction costs by floorspace type
  - `scenario_name\inputs\parameters\`:[`LandSQFTxFLR.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/LandSQFTxFLR.csv) Land Capacity Size term values
  - `scenario_name\inputs\parameters\`:[`zoning_definitions.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/parameters/zoning_definitions.csv) A table (crosswalk) with a description of the 55 different zoning categories
  - `scenario_name\inputs\t0\`:[`far.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/t0/far.csv) Matrix of floor to area ratios by floorspace type (rows) and zoning category (cols)
  - `scenario_name\inputs\t0\`:[`zoning_compatibility.csv`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/t0/zoning_compatibility.csv) Matrix of compatibility values (0 to 1=best) by floorspace type (row) and zoning category (col)

For additional information on any of these inputs, please refer to chapter 5 of the full model documentation at: http://www.oregon.gov/ODOT/TD/TP/docs/statewide/swim2.pdf

The ModelEntry ALD instance calls the com.pb.tlumip.ald.ALDModel class, which
initiates the R program as a process, redirects its console output to the
appropriate loggers, and indicates if the module finished normally or not. The
specifics of how the process commands are formed come from the following
property file keys which are all found in the [`globalTemplate.properties`](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/globalTemplate.properties) file :

- `r.executable`:`@root.dir@/model/lib/r-3.1.2/bin/x64/r.exe` the full path to the r program executable
- `ald.alphabetacorrespondence`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@current.interval@/alpha2beta.csv` ald input from visum, used to inform ald on counties, ald regions, and other zonal groupings
- `ald.asc1.rgfn`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc1.rgfn.csv` pointer to ald input described in table above
- `ald.asc1.rgfr`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc1.rgfr.csv` pointer to ald input described in table above
- `ald.asc2.rgfn`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc2.rgfn.csv` pointer to ald input described in table above
- `ald.asc2.rgfr`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc2.rgfr.csv` pointer to ald input described in table above
- `ald.asc3.rgfc`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc3.rgfc.csv` pointer to ald input described in table above
- `ald.asc4.rgfc`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldasc4.rgfc.csv` pointer to ald input described in table above
- `ald.basepath`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@aa.last.run@/` ald base path, where ald looks for aa output files
- `ald.codepath`:`@root.dir@/@scenario.name@/model/code/` the path to the ald model code
- `ald.constructioncosts`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/constructioncosts.csv` pointer to ald input described in table above
- `ald.copytopreviousyear`:`false` only true for year t20, when the t19 aa results need to be copied to year t18 so that the t20 run has two years of history to compare (ald  -equires two years of history)
- `ald.currentactivity`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@aa.last.run@/activitylocations.csv` pointer to aa output which is read and used by ald
- `ald.exchangeresults`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@aa.last.run@/exchangeresults.csv` pointer to aa output which is read and used by ald
- `ald.filepath`:`@root.dir@/@scenario.name@/@scenario.outputs@/` the ald model outputs path
- `ald.floorarearatios`:`@root.dir@/@scenario.name@/@scenario.inputs@/t0/far.csv` pointer to ald input described in table above
- `ald.floorquantities`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@ald.last.run@/floorspaceinventory.csv` current floorspace inventory - stored in visum in the base year (t19), an ald output for all other used, used by the next iteration of ald
- `ald.floorspacedefinitions`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/floorspace_definitions.csv` pointer to ald input described in table above
- `ald.landsqft`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/landsqftxflr.csv` pointer to ald input described in table above
- `ald.nivqdata`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@ned.last.run@/construction_forecast.csv` pointer to ned output which is read and used in ald
- `ald.nrescoefficients`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldnrescoefficients.csv` pointer to ald input described in table above
- `ald.previousactivity`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@aa.prior.run@/activitylocations.csv` pointer to aa output which is read and used by ald
- `ald.property`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@current.interval@/ald.properties` the ald model properties file  created by si
- `ald.rescoefficients`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/aldrescoefficients.csv` pointer to ald input described in table above
- `ald.usingaa`:`true`|Whether ald is using aa - pretty sure ald no longer uses this property, should review code and then remove if possible.                                                    -
- `ald.zoningcompatibility`:`@root.dir@/@scenario.name@/@scenario.inputs@/t0/zoning_compatibility.csv` pointer to ald input described in table above                                                                                                                              -
- `ald.zoningdefinitions`:`@root.dir@/@scenario.name@/@scenario.inputs@/parameters/zoning_definitions.csv` pointer to ald input described in table above                                                                                                                              -
- `ald.zoningquantities`:`@root.dir@/@scenario.name@/@scenario.outputs@/t@current.interval@/landsqftxzoning.csv` pointer to ald input described in table above                                                                                                                              -
