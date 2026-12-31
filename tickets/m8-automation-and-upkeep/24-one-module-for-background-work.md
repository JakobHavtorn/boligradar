# 24: One module for all work in the background

**What to build:** A fault in the background never leaves a page that waits forever. One module starts and ends each thread, so no job can forget it.

**Blocked by:** None

**Status:** done

- [x] After one fault of the database, homes can be read again without a restart
- [x] After one fault of the database, a conversation takes the next question
- [x] Each fault of a background job goes to the log, and the job can start again
- [x] Only `app/work.py` starts threads in `app`
- [x] When Boligradar stops, the jobs that wake by themselves begin nothing new

Found while building:

- Ten modules had threads of their own. When SQLite said "database is locked" once at the wrong moment, the thread for readings ended, and the page said "reading" until a restart. A conversation answered that the model was busy.
- The queues stay in each job, because the order of the work differs.
- A fault while old photos are deleted no longer keeps the readers of homes and plans from starting after a collection.
- A browser test typed its question before the text field had the focus, so the question got lost. It now waits.
