# Design notes

## The question behind the project

If a search index holds every release of the documentation, does it need a real model of time, or is a release label and a filter enough? I expected the filter to be hard to beat, so I made it as strong as I could and built the comparison around it.

## Why git history

Most temporal test sets need people, or a large model, to decide which fact is out of date. Documentation in git already knows. When one sentence changes from "Ubuntu 16.04" to "Ubuntu 22.04" in release 4.1.0, the diff gives the old value, the new value and the release. The wording of each question comes from a small local model, but no label does.

## Following a section

A section is matched to the previous release in three steps:

1. Same file and same heading path. Git's own rename detection maps renamed files first.
2. Same wording under the same heading, anywhere.
3. Best content match. Three quarters of the score is shared wording and one quarter is the shared heading. The bar is 0.45 inside a file and 0.65 across files. Very short sections must have near-identical wording, or agree on both.

Only the section's own heading counts towards a new version. An early build also counted the page title. When the manual page was retitled, all of its sections looked as if they had changed.

## What a version is

Link targets, emphasis, front matter and line wrapping are removed before comparing. Homebrew reflowed many pages to one sentence per line, and none of those edits changed a fact. A wording that comes back later gets a second span instead of a second copy.

## Finding facts

Sentences are linked between neighbouring versions. A pair becomes a fact when exactly one concrete value differs: a number, a code span or a proper name. Two other small edits are allowed if they do not touch a value. Rules then remove changes of case, spelling and word order, and cap repeats: the move from `master` to `main` appears in many sentences and is kept three times.

## The five setups

| Setup | What it may use |
| --- | --- |
| Newest docs only | Sections in the newest release |
| All versions, no time | Every distinct wording, unlabelled |
| Newer ranked higher | The same, with a decay by the date a wording was written. The decay was tuned |
| Simple release filter | Every distinct wording with its list of releases. The question's release is a filter, and the newest release is the default. "When" questions search everything and see the release lists |
| Section history | The filter, plus the link between versions of one section: credit for other wordings, and change records for "when" questions |

Choices that favour the baselines:

- **Identical text is stored once in every setup.** Storing one copy per release would fill the top five with duplicates and make the baselines look worse than they need to.
- **All setups share one reader of time.** It understands release numbers, dates and "when" questions. A better parser would otherwise look like a better index.
- **The time phrase is removed before searching** in every setup, so "4.0" is never a search term.

## Scoring

A served section counts as the right version if it was published while the wanted value was. It does not have to be the exact release. For "when" questions the evidence has to be the wording, or the change record, that begins at the change.

Several questions come from one section, so intervals resample sections and not questions. Treating the questions as independent would make the intervals too narrow.

## Things that went wrong

- **Two writers for the questions.** The plan was to have the local model word every question. The shared machine had a long queue, so it finished 61 facts and the coding assistant worded the rest. The label check then showed that this mattered: about half of the model's questions were flagged, against one of the assistant's 138. The assistant also turned down 41 of its 108 facts as not worth asking about, which the model was not free to do, so the two rates are not a fair contest.
- **A filter rule that was too eager.** Questions containing "used to" were dropped for mentioning time, including "the command used to install". The rule was corrected before the freeze, and the rules are applied again at the freeze.
- **A row that tells you nothing.** Tuning set the recency boost to zero, so that setup equals plain search. The table of other strengths in the results shows why. It is labelled as information, because it was made on test questions.
- **Zero-width intervals.** Resampling a perfect score always gives a perfect score. Shares of exactly 0% or 100% now use a Wilson interval over the number of sections.

After the first retrieval scores on the test set were seen, no setup, setting or question changed. What did change was reporting (intervals and extra breakdowns), loading the embedding model later, and one rule for the answer check: its subset skips questions the label check had flagged. That rule was added before any answer was generated.

The last queued job ran the freeze step a second time, after those scores were known. The step rebuilds the questions and stops if they differ. They did not: both hashes in `results/frozen_testset.json` are the ones from the first freeze. Tuning also ran again and chose the same settings.

The answer check planned 38 questions for three setups. It stopped at its time limit after 113 of 114 answers, so the summary covers the 37 questions that all three setups answered.

## What I would do next

- Learn the version of every section at patch level. Only the first release of each minor line is read now.
- Handle facts that moved to another page while they changed.
- Let a user say which release they run once, instead of in each question.
- Test on a second project whose documentation branches, with fixes going back to old releases.
