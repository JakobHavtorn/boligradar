# 07: Collect from the page

**What to build:** The user presses a button, and the tool collects the regions of all searches in the background. The page shows the progress. A new region starts its own collection.

**Blocked by:** 02, 03

**Status:** done

- [x] Each region is collected once, even when several searches use it
- [x] The tool collects at start when the data is more than a day old
- [x] The page shows progress, the time of the last successful run, and errors per source
- [x] The page stays usable during collection, and new homes appear as they arrive
- [x] Only one collection runs at a time, and a restart continues or restarts it safely
- [x] A failed run changes no home to "gone"
- [x] The page names the sources behind the search
