-- The sentences that the server stored before m8-18 become their key and their values, so that the page
-- writes them in the chosen language. A sentence that this migration cannot read stays as it is: the
-- plain English text that it was, which the page shows as it is.
--
-- `exchanges.problem`, `plan_files.problem` and the `problem` inside a report suggestion hold one
-- sentence. `runs.message` holds the error of a run that failed, or the warnings of a complete one,
-- as a JSON list. Two warnings were joined into one text by the code of before, and a warning whose
-- values hold a period with a space can hide that, so those texts stay as they are too.

-- Why a question of the household got no answer.
UPDATE exchanges SET body = json_set(
    body, '$.problem',
    json_object('key', 'error.question_fault',
                'values', json_array(substr(json_extract(body, '$.problem'), 48))))
WHERE json_extract(body, '$.problem') LIKE 'The question got no answer because of a fault: %';
UPDATE exchanges SET body = json_set(body, '$.problem', json_object('key', 'error.model_off'))
WHERE json_extract(body, '$.problem') = 'The model is off. Switch it on under Model.';

-- Why a local plan has no file. The errors of the site name the link, so they stay as they are.
UPDATE plan_files SET problem = json_object('key', 'error.not_a_pdf')
WHERE problem = 'This is no PDF file that we can open. It can also have a password.';
UPDATE plan_files SET problem = json_object('key', 'error.file_gone')
WHERE problem = 'The file is gone. Remove the document, and add it again.';
UPDATE plan_files SET problem = json_object('key', 'error.broken_page')
WHERE problem = 'A page of this PDF file is broken.';

-- Why page 1 of a report could not be read.
UPDATE report_files SET suggestion = json_set(
    suggestion, '$.problem', json_object('key', 'error.file_too_large'))
WHERE json_extract(suggestion, '$.problem') = 'The file is larger than 60 MB.';
UPDATE report_files SET suggestion = json_set(
    suggestion, '$.problem', json_object('key', 'error.not_a_pdf'))
WHERE json_extract(suggestion, '$.problem') = 'This is no PDF file that we can open. It can also have a password.';
UPDATE report_files SET suggestion = json_set(
    suggestion, '$.problem', json_object('key', 'error.file_gone'))
WHERE json_extract(suggestion, '$.problem') = 'The file is gone. Remove the document, and add it again.';
UPDATE report_files SET suggestion = json_set(
    suggestion, '$.problem', json_object('key', 'error.broken_page'))
WHERE json_extract(suggestion, '$.problem') = 'A page of this PDF file is broken.';

-- The runs. The guards about '. ' hold back every text that joins two warnings, and every warning
-- whose value holds a period with a space, because the sentences cannot be told apart with certainty.
UPDATE runs SET message = json_array(json_object('key', 'run.stopped'))
WHERE message = 'Boligradar stopped before this run was complete.';
UPDATE runs SET message = json_array(json_object('key', 'run.gone_unknown'))
WHERE message = 'No home is marked as gone, because we cannot tell which homes we could not read.';
UPDATE runs SET message = json_array(json_object(
    'key', 'run.could_not_read',
    'values', json_array(
        replace(replace(
            substr(message, 21, instr(message, ' that we could not read: ') - 21), ' homes', ''),
            ' home', ''),
        rtrim(substr(message, instr(message, ' that we could not read: ') + 25), '.'))))
WHERE message LIKE 'The result list has % that we could not read: %'
  AND message NOT LIKE '%. %';
UPDATE runs SET message = json_array(json_object(
    'key', 'run.no_page',
    'values', json_array(
        substr(message, 13, instr(message, ' has no page for ') - 13),
        replace(replace(
            rtrim(substr(message, instr(message, ' has no page for ') + 17), '.'), ' homes', ''),
            ' home', ''))))
WHERE message LIKE 'The site of % has no page for %'
  AND message NOT LIKE '%. %';
UPDATE runs SET message = json_array(json_object(
    'key', 'run.changed_parts',
    'values', json_array(rtrim(substr(message, 69), '.'))))
WHERE message LIKE 'Parts of listing pages look changed, so their facts can be missing: %'
  AND message NOT LIKE '%. %';
UPDATE runs SET message = json_array(json_object(
    'key', 'run.not_by_address',
    'values', json_array(
        substr(message, 55, instr(message, ': ') - 55),
        rtrim(substr(message, instr(message, ': ') + 2), '.'))))
WHERE message LIKE 'We could not look for homes by address on the site of %: %'
  AND instr(rtrim(substr(message, instr(message, ': ') + 2), '.'), '. ') = 0;
UPDATE runs SET message = json_array(json_object(
    'key', 'run.far_fewer',
    'values', json_array(
        substr(message, 1, instr(message, ' showed ') - 1),
        substr(message, instr(message, ' showed ') + 8,
               instr(message, ' homes in ') - instr(message, ' showed ') - 8),
        substr(message, instr(message, ' homes in ') + 10,
               instr(message, ', and ') - instr(message, ' homes in ') - 10),
        substr(message, instr(message, ', and ') + 6,
               instr(message, ' last time.') - instr(message, ', and ') - 6))))
WHERE message LIKE '% showed % homes in %, and % last time.%'
  AND instr(substr(message, 1, instr(message, ' showed ')), '. ') = 0
  AND length(message) = instr(message, ' last time.') + 73;
UPDATE runs SET message = json_array(json_object(
    'key', 'run.no_answer',
    'values', json_array(
        substr(message, 13, instr(message, ' gave no usable answer: ') - 13),
        substr(message, instr(message, ' gave no usable answer: ') + 24,
               instr(message, '. We could not read the ')
                   - instr(message, ' gave no usable answer: ') - 24),
        replace(replace(rtrim(substr(
            substr(message, instr(message, '. We could not read the ') + 25),
            instr(substr(message, instr(message, '. We could not read the ') + 25), ' of ') + 4),
            '.'), ' homes', ''), ' home', ''))))
WHERE message LIKE 'The site of % gave no usable answer: %. We could not read the % of %'
  AND instr(substr(message, 1, instr(message, ' gave no usable answer: ')), '. ') = 0
  AND instr(rtrim(substr(
      substr(message, instr(message, '. We could not read the ') + 25),
      instr(substr(message, instr(message, '. We could not read the ') + 25), ' of ') + 4), '.'),
      '. ') = 0;
UPDATE runs SET message = json_array(json_object(
    'key', 'run.may_lack',
    'values', json_array(
        substr(message, 1, instr(message, ' of ') - 1),
        replace(replace(
            substr(message, instr(message, ' of ') + 4,
                   instr(message, ' from ') - instr(message, ' of ') - 4), ' homes', ''),
            ' home', ''),
        substr(message, instr(message, ' from ') + 6,
               instr(message, ' may lack details') - instr(message, ' from ') - 6),
        substr(message, instr(message, 'could not be read: ') + 19,
               instr(message, '. The first error: ') - instr(message, 'could not be read: ') - 19),
        rtrim(substr(message, instr(message, '. The first error: ') + 19), '.'))))
WHERE message LIKE '% of % homes from % may lack details%could not be read: %. The first error: %'
  AND substr(message, 1, instr(message, ' of ') - 1) GLOB '[0-9]*'
  AND instr(substr(message, 1, instr(message, ' of ')), '. ') = 0
  AND instr(substr(
      message, instr(message, 'could not be read: '),
      instr(message, '. The first error: ') - instr(message, 'could not be read: ')), '. ') = 0
  AND instr(rtrim(substr(message, instr(message, '. The first error: ') + 19), '.'), '. ') = 0;
