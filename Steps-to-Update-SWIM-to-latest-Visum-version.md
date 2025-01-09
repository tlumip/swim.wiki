## Overview
A quick listing of the files that need to change when shifting to the latest version of Visum.

Note that at each version switch, other components have broken (like the shift to [Visum20](https://github.com/tlumip/tlumip/issues/123)), so this list is just the starting point, the end results should be reviewed against a reference to ensure no significant changes have occurred, and all errors that crop up will need to be resolved outside of this list.

## List of changes
  - Go to [globalTemplate.properties](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/globalTemplate.properties) and change the [visum.version](https://github.com/tlumip/tlumip/blob/master/root/scenario/inputs/globalTemplate.properties#L14) line.
  - Additionally, before you attempt to run SWIM in that version for the first time.  Ensure that you open that Visum version on the given machine once by hand to make sure the licensing is setup correctly.  Each time the Visum version is updated this one time opening needs to be done by each person using SWIM on each machine they are using SWIM on (it's user and machine specific).