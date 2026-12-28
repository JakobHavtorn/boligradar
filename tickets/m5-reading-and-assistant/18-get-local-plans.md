# 18: Find out how to get local plans without a person

**What to build:** A written answer: is there a permitted way for the tool to get the document of a local plan by itself?

**Blocked by:** nothing

**Status:** done

The register gives the link to the document (m3-05) and some numbers of the plan (ticket 07). A person must open the link and add the PDF file, because `robots.txt` of `dokument.plandata.dk` refuses all programs (ticket 09). The rules about roofs, fences, carports and all-year living stand only in the document.

## Answer

Get the document from the link in the register, slowly, one plan for one home. Ticket 20 builds it.

On 28 December 2026 the user reported that the authorities allow a slow program. This permission is the reason for an exception to "Rules for collecting", rule 2, for this one site. The words of the answer are not in this repository yet: ticket 20 asks for them.

## What we found on 28 December 2026

- **No service for documents:** the open map service has only the link, in `doklink`. The [REST API](https://www.plandata.dk/tredjeparter/vejledning-til-rest-api/indberetning-via-rest-api) is for municipalities that report plans, and needs their MitID Erhverv. The [download function](https://www.plandata.dk/teknisk-information/upload-og-download-af-planer/vejledning-til-downloadfunktionen) is for municipalities too, and its guide names only map data.
- **Licence:** the [guide to the web services](https://www.plandata.dk/webservices) gives CC BY 4.0 for the layers. It does not say whether that covers the documents.
- **The right document:** `doklink` stands on the same entry as the status and the dates of the plan, and the layer has adopted plans only. So the link tells which plan is in force. No search by name is needed.
- **Text in the files:** municipalities must now add one PDF file with text that a program can read ([regulation 508 of 2025](https://www.retsinformation.dk/eli/lta/2025/508/pdf), § 3). Older plans can still be pictures only.
- **More data in the register:** the layer of adopted plans also has fields that we do not read: least and greatest plot size (`minuds`, `maxuds`), whether division is prohibited (`udsbefor`), preservation (`bevarbest`, `abestem2`), signs and facades (`abestem1`) and special conditions (`sforhold`). We have not counted how many plans fill them in. It has no field for roofs, fences, parking or all-year living. Ticket 20 leaves these fields out.

Not looked at, because the permission makes them unnecessary: the sites of the municipalities, and fewer steps by hand. We did not open any document, so the first real test is in ticket 20.
