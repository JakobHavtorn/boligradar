# 02: Manage all keys in one place

**What to build:** A page "Keys" that shows which keys Boligradar can use, which ones the user has, when each was added and when it ends. The user adds and replaces a key there.

**Blocked by:** m8-01, and m6-03, because the open PRs of milestones 3 to 6 change the same code

**Status:** done

Today there is one key, for Datafordeler. The user makes a file for it by hand, and `KeyNotice.tsx` warns when it does not work. More keys are planned, so each one should be a row on the same page, and not a notice and an endpoint of its own.

| Key | Without it | Ends | Ticket |
|---|---|---|---|
| Datafordeler | No homes on the map, no regions to draw, no buildings, land or valuation | 2 years after it was made. The service does not tell the date | m3-01 |
| Education statistics | No figures for schools | We found no end date. The profile goes away after 12 months without use | m4-08, m4-09 |
| Rejseplanen | No trips by bus and train | Not known | m4-10 |
| Ownership register, with OAuth | Earlier sales by hand | Access lasts 2 years, unless one asks for something else | m3-10 |

Only a key that the code can use has a row. So the page starts with Datafordeler, and each of the other tickets adds its own row.

The page:

- [x] It opens from the header, beside "Model". Each row has the name, what works only with the key, what it costs, and a link to where one gets it, with the steps
- [x] Each row has one state in words: "Not set up", "Works", "Not accepted", "Ends soon" or "Could not be checked". A key that is missing is no fault, because the rest works without it
- [x] It shows when the key was added, when it last worked, and when it ends. An unknown date says "not known"
- [x] The user can add, replace and remove a key. A new key is tried at once. For Datafordeler, the page says that a new key works after about 15 minutes
- [x] Each key has a small button "Test". It sends one small question to the service, and says beside the button what came back: "Works", "Not accepted" or "The service does not answer now". So the user can tell a bad key from a site that is down
- [x] While a test runs, the button cannot be pressed again. The result and its time update the row. When a key works again, what had to wait for it is looked up, as "Check again" does today
- [x] When the service does not tell when a key ends, the page asks for the day it was made, with today as the start, and calculates the end
- [x] Replacing keeps the old key until the new one works or the user says so

Warnings:

- [x] 30 days before a key ends, and when a key is no longer accepted, the page shows one notice with a link to "Keys". `KeyNotice` becomes this notice
- [x] A key that ends when it is not used gets a warning 30 days before that too. The tool makes no request only to keep a key alive
- [x] The user can hide the notice for a key that they do not want, and "Keys" still shows it

Safety:

- [x] Each key has a file of its own in the data folder, as now. Only the user of the computer can read it. The file `datafordeler-key` of today works without a change
- [x] The dates stand in the database, and no key does
- [x] A key goes from the page to the tool and never back. The page shows at most its last 4 characters
- [x] No key stands in a log, an error, a web address of the page, an exported search or a question to a model. A test proves each one
- [x] The check for requests from other websites (`is_local_request`) covers the new endpoints

In the code:

- [x] One list describes each key: name, file, purpose, links, how to try it, and how long it lasts. A new key needs one entry and no change of the page
- [x] `KeyState` and `/api/register-key` become general, or go away
- [x] `--demo` shows the page with invented keys
- [x] The page works by keyboard. `README.md` tells about "Keys" in place of the file by hand

## Notes

- **"Ends soon" is no fault:** the key still works, so the row says "Ends soon" in place of "Works".
- **The day a key was made** can be named later, for a key from before this page.
- **Removing a key** also stops the notice about it. Adding one starts it again.
- **`--demo`** has its keys in the folder `demo-keys` and in rows of their own, so it never touches a real key.
- **Errors of the API** no longer repeat what was sent, because that can be a key.
- **For the next key:** describe it in `KEYS` in `app/keys.py`, and give what asks its service to `Services.keys`. `unused_months` is there for the education statistics.
- A backup has the dates of the keys, and no key.
