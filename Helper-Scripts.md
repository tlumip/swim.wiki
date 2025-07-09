This page briefly lists and describes the ["helper functions"](https://github.com/tlumip/tlumip/tree/master/root/scenario/model/helper_scripts) (or scripts) that have been developed for reviewing SWIM runs and output or supporting runs and common processing.  Below is a list of the functions to-date with a brief description:

* [VolumePull.R](#volumePullr)
* [PopEmpPull.R](#PopEmpPullr)
* [EconPull.R](#EconPullr)
* [AA_Converge_Check.R](#aa_converge_checkr)
* [RunRestart.R](#runrestartr)
* [RunFuture.R](#RunFuturer)
* [t29FileCopy.R](#t29FileCopyr)
* [t19FileCopy.R](#t19FileCopyr)
* [check_SWIM_Skims.R](#check_swim_skimsr)
* [VizBuild.R](#vizbuildr)
* [zmx](#zmx)
* [run_multiprocessor.bat](#run_multiprocessor.bat)

## VolumePull.R
This script is designed to quickly pull and summarize volume information from "selectLinks.csv" files. Select Link files are used to pull trip tables and external model information from SWIM, and this function lets a user quickly evaluate the traffic conditions on those pre-identified links though time.  The script pulls, summarizes and plots:
* Total (daily) Volumes
* Auto Volumes
* Truck Volumes
* Along with pre-calculating growth rate information for each link (which can be used for quick information for informing external station growth rates, when the selectLinks.csv file is being used for an urban area's external model).

The user updates the head of the script to point to the pre-run SWIM scenario databases of interest;
* Names the scenarios, with a short easily read names,
* Picks colors for each scenario,
* And points the script to naming fields in the selectLinks.csv file.

The user needs to point the script to the following fields in selectLinks.csv:
* Route - a field of the route that the link is on (should be the same name for both directions of the link).
* Direction - a field specifying the direction of the link (NB / SB or In / Out).
* Description - (optional) an optional field that is appended to Route (blank if NA is coded).  The purpose is that if the route is common (like I-5 crosses through an area twice, the description can help add further detail (like MP, or bridge location, or cross road).  As with Route, this description should be the same for both directions.  A unique label of both Route and Direction is used to group common links for plotting the results for a cross section of the road (both directions).

After the user provides descriptions of the scenarios / databases, and the fields to use in selectLinks.csv, then the script is ready to run.  The script should run in under a minute, when complete three files will be output into the working directory:
* CompleteVolumeData.csv - a table copy of all the volume data pulled from all scenarios used in the plots,
* VolumeTrends_byDirection.pdf - a plot of the total, auto and truck volume and growth rates over time for each scenario and each link,
* VolumeTrends.pdf - a plot of the total, auto and truck volume and growth rates over time for each scenario where both directions for a given set of links have been added together (as opposed to plotted separately).

## PopEmpPull.R
This script is designed to quickly pull and summarize zonal population and employment information from a user defined file ["selectedRegions.csv"](https://github.com/tlumip/tlumip/blob/master/root/scenario/model/helper_scripts/selectedRegions.csv). The script pulls, summarizes, and plots Population and employment by scenario across time.  Additionally annual growth rates for both Population and employment are provided.

The user updates the head of the script to point to the pre-run SWIM scenario databases of interest;
* Names the scenarios, with a short easily read names, and
* Picks colors for each scenario.

In addition to editing the the header of the script, the user will also need to populate the 'selectedRegions.csv' file.  The link above provides an example of what this might look like for the Salem-Keizer area.  In that example is a case where a user might want to review SWIM population and employment growth for the model region, for the surrounding counties, and maybe a select set (list) of zones, like the zones that make up the West Salem section of the Salem-Keizer model.

There are three fields in this file:
* Region_Name - a pretty name for plotting and referencing the region of interest
* AggField - the name of what zone categorization field should be used to aggregate the data
* Identifier - the indexing field of which zones should be summarized based on the AggField

Region Name is just as simple as a user defined name; it can be any shorthand name that is meaningful to the user.  AggField is limited to the zone categories available in the SWIM database, those are:
- BZONE
- STATE
- COUNTY
- MPO
- ACT
- MPOmodeledzones

The user must be familiar enough with SWIM to know what options (categories) have been coded for any of these fields.  As an example, if a user chooses "MPOmodeledzones" as the AggField, they have to go into the SWIM version file, review that zone attribute and see that "SKATS" is a viable "Identifier" for that field.  So the AggField and the Identifier field are used together and the Identifier has to be a valid selection within the chosen AggField.  As an example "Marion" would not show up in the "MPO" field, but is available in the "COUNTY" field.

The example also has the "AggField" of "None".  If "None" is called the code will not use an aggregation field.  Instead the region named in that row will be aggregated based on a list of Alpha zones (separated by spaces) provided in the "Identifier" field.  When the three fields for all Regions of interest have been populated, the "selectedRegions.csv" is complete.

After the user provides descriptions of the scenarios / databases in the header of the script, and has populated the selectedRegions.csv file, then the script is ready to run.  The script should run in a few seconds; when complete two files will be output into the working directory:
* CompletePopEmpData.csv - a table copy of all the population and employment data pulled from all scenarios for all the regions used in the plots, and
* PopEmp_Growth.pdf - a plot of the population and employment growth over time for each scenario for each region identified in selectedRegions.csv

## EconPull.R
This script is designed to quickly pull activity location information from AA and total change in total economic activity (GDP proxy) from a user defined file ["BetaZoneAggregation.csv"](https://github.com/tlumip/tlumip/blob/master/root/scenario/model/helper_scripts/BetaZoneAggregation.csv). 

The user updates the head of the script to point to the pre-run SWIM scenario databases of interest;
* The reference scenario to compare back to,
* Names the scenarios, with a short easily read names, and
* The years to sum economic activity over (if the user codes "All" then all years with non NA data will be summed, NA's crop up if scenarios with different configurations (more years into the future) are compared).

In addition to editing the the header of the script, the user will also need to populate the 'BetaZoneAggregation.csv' file.  The link above provides an example of what this might look like. The first field in this input is "BETA", all betazone numbers that are desired to be reviewed should be included.  The example has all beta zones in the model, but the user doesn't need to include all beta zones in the file if a subset of the model is all that's desired.

The columns (fields) that come after "BETA" are fully user configurable.  The user is advised to use GIS or similar to aggerate the beta zones into the economic regions they would like to review the economic data at.  It can commonly be useful to view this data at multiple levels (ODOT regions, County...), therefore, the user can specify (create) as many aggregation fields as is helpful (1 to n).  Not all the fields in BetaZoneAggregration.csv need to be used.  In the header of the script the user can change "AggFields" to identify how many and which of the aggregation fields should be used.

It can also be common to want all the beta zones for some of the aggerate levels, and only some beta zones for others.  One way to get at this would be to run this tool multiple times, but another feature built in is to flag beta zones that are not desired at a certain level of aggregation is an "Ignore" value.  The code will allow the user to specify any "Ignore" value they would like.  In the provided example the "Ignore" value is "Ignore", but it can be anything (like, "dontUseThisValue").  In the provided example, there's a field "StAgg".  In that field, all Oregon zones are marked "Oregon" so that all of those zones get totaled up to see the impact across Oregon.  In a prior aggegration the halo states were already totalled up, so there's no reason to do it again, so all non-Oregon beta zones are marked with "Ignore" in the "StAgg" field.  

Again, the name of the fields, the tagging (values) used in each field, and the "Ignore" value is fully user configurable. 

After the user provides descriptions of the scenarios / databases in the header of the script, and has populated the BetaZoneAggregration.csv file, then the script is ready to run.  The script should run in a few seconds; when complete an output file will be output into the working directory:
* _GDPRegionalResults.csv - a summed change in ~GDP from the reference scenario for each compare scenario listed for each region identified in BetaZoneAggregration.csv (the summed value is over the year span identify by the user, or for all years with available data if the user leaves the "Yrs" input equal to "All".

## AA_Converge_Check.R 
This is a short set of lines that helps a user determine if any AA years in a given run did not converge.  For several years, SWIM was having an issue with final SWIM years not converging.  This script was developed to quickly point to an "main_event.log" file and pull out any "FATAL" errors that identified a flag from AA where it did not converge.  To operate simply drag into an open R window and point to the "main_event.log" file in the root directory of the scenario of interest.  The script will report the time stamp of any AA runs that failed to converge.  More than one time-stamp means that AA failed more than one time.  To figure out specifically which years failed, compare the time-stamp reported by R to the time-stamps in the scenarios "model_report.txt" record.  This quick manual step will allow the user to determine which AA years failed to converge.

## RunRestart.R
This script automates the manual restart process listed out here - [`Restarting failed run`](https://github.com/tlumip/tlumip/wiki/running-scenarios#restarting-a-failed-model-run). To operate, the user simply drags this helper file into an open R window and then navigates to the "model_report.txt" file in the root directory of the scenario of interest.  The help file reads that model report, determines where the model died and then generates a "run_restart.bat" file in the root directory for the scenario selected.  The "run_restart.bat" file is a file generated by completed the steps listed in the link above.  To restart the run the users simply types "run_restart.bat" into the command window instead of "build_run.bat" or "run_model.bat".  Note that running either of those two files after run as failed mid-step will typically destroy a persons ability to restart the run and to use the "RunRestart.R" script.

## RunFuture.R
Run future is intended to help the user run future years of a scenario after a base (historic) scenario is completed.  First the user runs a scenario of historic years and then builds a new scenario off of those years; copying the inputs, model, and build_run.bat content by hand and using t29FileCopy.R to populate the outputs directory (see [t29FileCopy.R](#t29FileCopyr) below for more context). 

Then in the new scenario tsteps.csv can be updated to run all years into the future (needs to include historic years as well to work properly, so past and future years are captured in tsteps.csv).  The user than runs "build_run.bat" to setup the run as if historic and the future years were all going to be run.  However, in this case the scenario already has had the historic years run, and t29FileCopy.R as been used to populate the outputs folder, so those years don't need to be re-run.  Unfortunately, the AO in SWIM is very complex and it's cheaper to trick the AO to run future years than it is to improve the design to run future years in a more straight forward way.  So the trick is that with tsteps.csv all years are requested to be run and built with build_run.bat.  But then RunFuture.R is run (which is a version of RunRestart.R) which creates a new run sequence file that assumes multiple years (historic years) have already completed and this is a restart of a failed run.  RunFuture.R builds and saves a new bat file titled "run_model_Future.bat". The folder will already have a "run_model.bat" file created by "build_run.bat".  "run_model.bat" will run all years (historic and future) as defined in tsteps.csv.  However, the newly generated "run_model_Future.bat" will start the run for the new "Future" years.  Currently the example "RunFuture.R" script is setup to start the run in t30 (2020) after an historic run through 2019.  If the user wants to change the starting future year just change the starting pointer text on line 16 of the script.

## t29FileCopy.R
SWIM has been in development for roughly 2 decades now.  The current SWIM 2.5/2.6 implementation has a base year of 2010, with land use start years of 2009 and 2008 (t19, t18).  The unintended benefit of these older base years is that SWIM runs ~10 years of historic years to compare observed data against.  Given that the years from 2008 to the present have already occurred, there's no reason to run these years for every scenario.  A one time run of these years is sufficient and then all future scenarios can build off of the run of the historic years.  The t29FileCopy.R script copies over all the output files needed to do run a scenario starting in 2020 (with a land use run in 2019, t29).  As additional years pass, this script could be updated (along with the [historic run](https://github.com/tlumip/tlumip/blob/master/root/scenario/model/config/tsteps_Historic.csv)) to have the start year continue to move into the future; 2021, 2022, 2023...

To run this file the user needs to first setup a new scenario (where the start year will be post-historic, like 2020) with the model and inputs folder (and build_run.bat).  Then this script can be used to point to a scenario where the historic years have been run (specifically where transport, PT, has been run in the year prior to the new start year, in this case that means 2019, t29).  Running the script as currently written will build the outputs folder in the new setup scenario (where 2020 is the start year) along with the t28 and t29 folders and populate those two folders with all the files needed to run SWIM where 2019 is a re-run of the land use model (AA) and 2020 is the first full year in the new scenario.  Again, these years are flexible, the user would just need to modify the year pointers in this file and ensure the historic scenario run being references was run properly.  After this file copy script is run, and the input and model folder have been properly moved to the new scenario to be run (at 2020), the new scenario can be started at 2020 using [RunFuture.R](#RunFuturer) above.  

## t19FileCopy.R
This script was written to copy over only required t19 starting matrices.  There are a variety of different occasions when t19 skims will need to be updated.  With no better information, usually t20 is the best source of information (assuming that skims in t19 - 2009 - will be close enough to equal to t20).  Examples of when t19 skims may need to be updated are when the zone system has changed or assumptions around the costs of travel have been revised.  In both cases (and in other situations) this likely change the time / cost / accessibility matrices enough, such that they should be updated.  Again, the best source of new information is t20 assuming that the skims in t19 should be almost identical to t20.  A brute force method to complete the copy, is to select the 400+ zmx (matrix) files from t20 and copy them to t19.  This method works of course, however; a) it takes longer, and b) it creates a mess.  That's because t19 [(as seen in the repo)](https://github.com/tlumip/tlumip/tree/master/root/scenario/outputs/t19) only has 86 files that need to be updated from t20.  Therefore this script was created which is easy to run and only copies over the specific files of interest.  Making it a great tool for selecting just the files that would be needed to update the repo (if the work involves updating the t19 skims in the repo).  

## check_SWIM_Skims.R
This script provide R functions and examples for how to read in swim skims and pull out skim specific data for analyzing and understanding the trends and detail inside the many SWIM skims that are produced by a given run.  This script is not a "drag and run" like the examples "helpers" above.  This script serves as an example.  The user is meant to open the script, modify based on the needs of the specific question or analysis and operate likely in a line-by-line, or command prompt type of fashion.

## VizBuild.R
In 2021 SWIM was improved such that VIZ databases now build throughout the SWIM run and the database builds no longer wait until the end step - greatly speeding up the last Viz build step.  However, the current implementation fails for any situation that trips up the SWIM run.  So if SWIM doesn't run cleanly through to the end, this script is needed to finalize the SWIM database

This script must be run in the scenario folder where the viz is desired.  Additionally, it's important to remember that a common case where this script is needed is that SWIM was run with the old tsteps file where VIZ is only marked with a "1" in the last year.  In that case, the user needs to re-run "build_run.bat" with tsteps file that has "VIZ" marked with a "1" for year 19 through the end.  Then with that new run build, this script will properly re-run just the viz elements to build the viz database.  If the user keeps SWIMr elements in the tsteps configuration file - this viz build process will finalize by running swimr visuals after the completion of the viz database build.

## zmx
This folder, [`zmx`](https://github.com/tlumip/tlumip/tree/master/root/scenario/model/helper_scripts/zmx), contains four scripts all related to reading and writing SWIM matrix files, which are in ZMX.  
  - readZMXFile.R
  - writeZMXFile.R
  - convertZMXtoOMX.R
  - omx.r  

The long term plan is to move SWIM from ZMX to OMX.  [OMX](https://github.com/osplanning/omx) is a more universal format (in the cases where the SWIM skims need to be analyzed in additional software like VISUM), and so it can be helpful to convert SWIM ZMX matrices to OMX format in some cases for additional analysis.

## run_multiprocessor.bat
The batch file automates the process of testing multiple core configurations for traffic and transit assignments. 
The core functionality, assignment execution and performance logging, is handled by the python script [test_visum_multiprocessor.py](https://github.com/tlumip/swim/blob/83d1fe6dbdb8450a2d755d1785d5e7e05f2ee9c3/root/scenario/model/code/visum/test_visum_multiprocessor.py).
The following settings within the batch script allow users to adjust core configuration before initiating diagnostic mode. 

| Parameter  | Value | Description                                                     |
|------------|-------|-----------------------------------------------------------------|
| year       | t29   | Output directory used for running traffic and transit assignment |
| min_core   | 10    | Minimum number of cores to test                                 |
| max_core   | 20    | Maximum number of cores to test                                 |
| inc_core   | 2     | Step size for incrementing core settings from minimum to maximum|

Users can run the diagnostic mode by first confirming the settings in the batch script and then launching it by double-clicking the file.
