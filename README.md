# version-aware-git-rag

Ask a project's documentation a question and get the section that answers it, the releases it holds for, and a warning when another release says something different. It reads the history from git.

## What I found

I built 219 test questions from ten years of the Homebrew documentation: 37 releases, 1.0.0 to 7.0.22. The labels come from git diffs, and reading them later showed that 32 of the 219 are wrong. They are still counted in the table, and the last point in the list below gives the scores without them and nine unclear questions. The table shows how often the first result was the right section in the right version.

<!-- kinds:begin -->
| Setup | What is true now (27) | What was true in release X (88) | When did it change (64) | Fact that never changed (40) | All (219) | Tokens sent |
| --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 70% | 7% | 17% | 100% | 35% | 1,930 |
| All versions, no time | 37% | 20% | 23% | 95% | 37% | 2,209 |
| All versions, newer ranked higher | 37% | 20% | 23% | 95% | 37% | 2,209 |
| Simple release filter | 74% | 64% | 23% | 95% | 59% | 2,200 |
| Section history (this project) | 74% | 65% | 50% | 98% | 68% | 2,003 |
<!-- kinds:end -->

- A simple filter does most of the work. Reading the release from the question and filtering on it raised the score from 37% to 59%. It also removed every case where the right section came back with a value from the wrong time, which happened on 32% of dated questions without it.
- On ordinary questions, following each section through its history did no better than the filter. For "what is true now" and "what was true in release X" the difference was 0 and 1 points, and both intervals include zero.
- Section history did help with "when did it change". The right change came first in 50% of cases against 23%, and it sent about half as much text (1,099 tokens against 1,990). Most of the gain is on questions that name both the old and the new value. When neither is named, it found the change in the top five for 13 of 22 questions, and the filter for 12.
- Ranking newer text higher works badly. On development questions the best setting was no boost at all, so that row equals the one above it. A 10% loss per year lifts "now" questions from 37% to 59%, but it also drops facts that never changed from 95% to 55%, because old text looks stale even when it is still true.
- The small model wrote poor test questions. The coding assistant used to build this repository read all 219 questions against their sources. 41 had a wrong label or were unclear, and 40 of those were among the 81 worded by Qwen 2.5 Coder 7B. Without the 41, the filter scores 64% and section history 72%.

The percentages have wide intervals. They are in [results/RESULTS.md](results/RESULTS.md), with the top-five scores and two more retrievers.

Better retrieval did not clearly give better answers. Llama 3.2 3B answered 37 test questions from the top three sections of three setups, and the filter and section history got 20 and 21 right. The intervals all overlap, so that is no real difference.

<!-- answers:begin -->
| Setup | Right | 95% interval | Gave a value from the wrong time | changed, now | changed, past release | changed, when | never changed | Prompt tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All versions, no time | 17 of 37 | 31% to 62% | 4 | 7 of 10 | 4 of 11 | 0 of 10 | 6 of 6 | 816 |
| Simple release filter | 20 of 37 | 38% to 69% | 0 | 7 of 10 | 7 of 11 | 0 of 10 | 6 of 6 | 939 |
| Section history (this project) | 21 of 37 | 41% to 71% | 0 | 7 of 10 | 7 of 11 | 2 of 10 | 5 of 6 | 860 |
<!-- answers:end -->

- With no sense of time, the model gave a value from the wrong release four times. With the filter or section history it never did.
- "When did it change" stayed almost unsolved. Section history put the right change in front of the model for 6 of 10 questions, and the model used 2 of them. Mostly it replied that the answer was not there.
- The run is not complete. 38 questions were planned and the job reached its time limit one answer short (113 of 114). The question without all three answers is left out of the table.
- Scoring is strict text matching, and reading the answers turned up three doubtful scores. One wrong-time answer from the setup without time counted as right, and one nearly right command counted as wrong for both other setups. I left the scores as they were; correcting them would not change the conclusion.

## Quick start

You need [uv](https://docs.astral.sh/uv/) and git. The demo works offline and needs no model.

```bash
make setup
make demo
```

Ask any local git repository that has Markdown in it:

```bash
uv run rtt ask --repo ../some-project "In 2.1, what is the largest upload?"
uv run rtt ask --repo ../some-project "When did the largest upload change?"
```

```text
Q: In tidepool 1.1, what is the largest upload?
The largest upload is 200 MB per file.

Source:   docs/Limits.md | Limits > Upload size
Release:  v1.1.0
This section text holds for: v1.1.0 to v2.0.0

Warning: An older release says something different (v1.0.0):
  The largest upload is 50 MB per file.

Warning: A newer release says something different (v2.1.0):
  The largest upload is 2 GB per file.
```

That output is from the demo, which uses a small invented project. The full output is in [docs/demo.txt](docs/demo.txt). A repository without release tags is read at evenly spaced commits instead.

## How it works

```mermaid
flowchart LR
    G[Git tags] --> S[Split pages into sections]
    S --> M[Match each section to the release before]
    M --> L[Section history: every wording with its first and last release]
    Q[Question] --> T{What time is it about?}
    T -->|now, a release or a date| V[Wording valid at that time]
    T -->|when did it change| C[Change records]
    L --> V
    L --> C
    V --> A[Source, releases, warnings]
    C --> A
```

Git is only read. The code allows four commands, `show`, `log`, `ls-tree` and `diff`, and refuses anything else. Files are matched by git, so renames are followed, and sections are matched by heading and then by wording. Identical text is stored once, with the releases it appeared in; changes to links, emphasis or line breaks do not count as changes. Search joins BM25 over whole sections with a small embedding model over paragraphs, and falls back to BM25 alone without the model.

## How it was tested

- Labels come from diffs. When one value in a sentence changes between two releases, the old value, the new value and the release are all known. Rules drop edits of style, spelling and word order. This found 124 changed facts and 45 facts that never changed.
- Qwen 2.5 Coder 7B turned the first 61 facts into questions, and the coding assistant wrote the other 108. Rules then dropped questions that leak the answer, mention time or point at something unnamed, which left 107 facts.
- The test set was frozen first. The questions were split by section into 57 for development and 219 for testing, and hashed before any tuning ([results/frozen_testset.json](results/frozen_testset.json)). Two settings were tuned, on development questions only ([results/tuning.json](results/tuning.json)).
- The assistant read every test question after the freeze and before scoring: 32 labels were wrong and 9 questions were unclear ([results/label_audit.json](results/label_audit.json)). None were removed from the retrieval test; the answer check leaves them out. It also read 40 of the hardest section matches, and 2 were wrong ([results/section_match_audit.json](results/section_match_audit.json)).
- A code check confirmed that all 704 section wordings labelled as right contain the value. Of 733 labelled as the wrong time, 25 mention it somewhere anyway, so a few "wrong time" results are harsh ([results/label_consistency.json](results/label_consistency.json)).
- Every setup stores identical text once and uses the same code to read the time from a question, so the baselines get the same help.

To repeat it you need a full clone of Homebrew/brew at `/opt/homebrew`. It is only read.

```bash
make check      # lint, types and tests
make results    # rebuild the corpus, tune, score
make answers    # needs Ollama with llama3.2
```

The embedding model is `Qdrant/bge-small-en-v1.5-onnx-Q` from Hugging Face (67 MB). Put its cache folder in `.data/models`. Nothing here downloads it for you, and `--retriever bm25` works without it.

## Limits and failures seen

- It covers one project with one straight line of releases. Homebrew does not maintain old branches, and a project that patches old releases would need more than a first and last release per wording.
- Releases are read coarsely: the first release of each minor line, plus the newest. A change made in 4.3.7 is reported as 4.4.0.
- The time reader scores 219 of 219 only because it was written together with the question templates. Real questions will be messier.
- "Right section" is strict. If two pages state the same fact, only one counts, which lowers every setup.
- Short sections are hard to find. "What is the minimum macOS version required for installation?" misses for early releases, because that section is a few bullet points among many pages that mention macOS.
- The embedding model did not help overall. Section history found the right version in the top five for 83% of questions with it, 87% with BM25 alone, and 90% with a word-hashing stand-in that uses no model. Many questions contain exact command names.
- The warning in `rtt ask` compares single sentences. If a page was rewritten, an older statement may not be matched, so a missing warning does not prove that nothing changed.
- The checks were not independent. The assistant worded most of the questions and also judged all of them, and no person has checked the labels.

## Credits

- [Re3 and Re2 Bench](https://aclanthology.org/2026.acl-long.1180.pdf) (Cao et al., ACL 2026) balance relevance against recency. They point out that a blanket "newer is better" rule confuses facts that expire with facts that do not, which is why this test set includes facts that never changed. They also say their method is built for questions about the present, so this project looks at questions about past releases.
- [CONFLICTS](https://arxiv.org/abs/2506.08500) (Cattan et al., 2025) sorts the ways retrieved sources can disagree. For outdated information, they ask a system to prefer the current source and optionally mention the older one. The warning in `rtt ask` follows that.
- [VersionRAG](https://arxiv.org/abs/2510.08109) (Huwiler, Stockinger and Fürst, 2025) is the closest earlier work. It builds a graph of document versions and changes, uses hard version filters, and also tests a filter-only baseline. This project is much smaller and takes its labels from git diffs.
- [TimelyRAG](https://aclanthology.org/2026.findings-emnlp.398/) (Nam et al., Findings of EMNLP 2026) covers regulations whose amendments keep most of the text.
- The documentation belongs to the [Homebrew](https://github.com/Homebrew/brew) contributors, under the BSD 2-Clause licence. Only single sentences are quoted here, in [benchmark/](benchmark/NOTICE.md).
- The BM25, tokenizer and embedding code is adapted from my own `agentic-rag-ablation-benchmark` (MIT). The embedding model is [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5).

MIT licence. The reasoning behind the design is in [DESIGN.md](DESIGN.md).
