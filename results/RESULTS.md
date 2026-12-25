# Results

`make report` writes every table from the files beside this one.

## Retrieval with BAAI/bge-small-en-v1.5

219 frozen test questions, top 5. Percentages have 95% intervals from resampling sections.

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 39% (30% to 48%) | 35% (26% to 44%) | 25% (18% to 32%) | 1930 |
| All versions, no time | 67% (57% to 77%) | 37% (29% to 45%) | 32% (23% to 41%) | 2209 |
| All versions, newer ranked higher | 67% (57% to 77%) | 37% (29% to 45%) | 32% (23% to 41%) | 2209 |
| Simple release filter | 75% (67% to 84%) | 59% (50% to 67%) | 0% (0% to 5%) | 2200 |
| Section history (this project) | 83% (75% to 90%) | 68% (58% to 76%) | 0% (0% to 5%) | 2003 |

Right version in the top 5, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 85% (71% to 97%) | 10% (5% to 16%) | 20% (11% to 31%) | 19% (8% to 32%) | 23% (8% to 43%) | 100% (84% to 100%) | 100% (84% to 100%) |
| All versions, no time | 78% (59% to 93%) | 59% (45% to 73%) | 53% (41% to 65%) | 52% (37% to 69%) | 55% (33% to 75%) | 100% (84% to 100%) | 100% (84% to 100%) |
| All versions, newer ranked higher | 78% (59% to 93%) | 59% (45% to 73%) | 53% (41% to 65%) | 52% (37% to 69%) | 55% (33% to 75%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Simple release filter | 85% (71% to 97%) | 77% (65% to 89%) | 53% (41% to 65%) | 52% (37% to 69%) | 55% (33% to 75%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 89% (75% to 100%) | 80% (67% to 91%) | 73% (61% to 84%) | 81% (67% to 93%) | 59% (41% to 77%) | 100% (84% to 100%) | 100% (84% to 100%) |

Right version first, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 70% (54% to 86%) | 7% (2% to 12%) | 17% (8% to 28%) | 14% (5% to 26%) | 23% (8% to 43%) | 100% (84% to 100%) | 100% (84% to 100%) |
| All versions, no time | 37% (17% to 58%) | 20% (12% to 30%) | 23% (13% to 35%) | 26% (12% to 41%) | 18% (4% to 36%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, newer ranked higher | 37% (17% to 58%) | 20% (12% to 30%) | 23% (13% to 35%) | 26% (12% to 41%) | 18% (4% to 36%) | 95% (85% to 100%) | 95% (85% to 100%) |
| Simple release filter | 74% (54% to 90%) | 64% (50% to 77%) | 23% (13% to 35%) | 26% (12% to 41%) | 18% (4% to 36%) | 100% (84% to 100%) | 90% (75% to 100%) |
| Section history (this project) | 74% (54% to 90%) | 65% (51% to 78%) | 50% (38% to 62%) | 57% (41% to 73%) | 36% (18% to 55%) | 100% (84% to 100%) | 95% (85% to 100%) |

Right section in the top 5, in any version:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 85% (71% to 97%) | 55% (40% to 69%) | 53% (39% to 67%) | 50% (34% to 67%) | 59% (38% to 79%) | 100% (84% to 100%) | 100% (84% to 100%) |
| All versions, no time | 85% (70% to 97%) | 67% (53% to 81%) | 64% (51% to 76%) | 64% (49% to 80%) | 64% (43% to 83%) | 100% (84% to 100%) | 100% (84% to 100%) |
| All versions, newer ranked higher | 85% (70% to 97%) | 67% (53% to 81%) | 64% (51% to 76%) | 64% (49% to 80%) | 64% (43% to 83%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Simple release filter | 85% (71% to 97%) | 77% (65% to 89%) | 64% (51% to 76%) | 64% (49% to 80%) | 64% (43% to 83%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 89% (75% to 100%) | 80% (67% to 91%) | 80% (68% to 89%) | 86% (73% to 97%) | 68% (48% to 87%) | 100% (84% to 100%) | 100% (84% to 100%) |

First copy of the right section is from the wrong time:

| Setup | changed, now (n=27) | changed, past release (n=88) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- |
| Newest docs only | 0% (0% to 14%) | 44% (33% to 57%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, no time | 48% (27% to 69%) | 42% (31% to 55%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, newer ranked higher | 48% (27% to 69%) | 42% (31% to 55%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Simple release filter | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Section history (this project) | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |

Section history minus simple filter, in percentage points, same questions:

| Questions | Right version in top 5 | Right version first | Wrong-time copy first |
| --- | --- | --- | --- |
| all | +7.3 (+3.2 to +11.2) | +8.7 (+5.2 to +12.3) | +0.0 (+0.0 to +0.0) |
| changed, now | +3.7 (+0.0 to +12.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| changed, past release | +2.3 (+0.0 to +5.9) | +1.1 (-2.4 to +5.4) | +0.0 (+0.0 to +0.0) |
| changed, when | +20.3 (+8.8 to +32.3) | +26.6 (+15.9 to +37.7) | - |
| changed, when, both values named | +28.6 (+12.5 to +44.7) | +30.9 (+17.5 to +47.2) | - |
| changed, when, no value named | +4.5 (-8.7 to +19.1) | +18.2 (+4.5 to +34.8) | - |
| never changed | +0.0 (+0.0 to +0.0) | +2.5 (+0.0 to +7.5) | +0.0 (+0.0 to +0.0) |
| never changed, now | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| never changed, past release | +0.0 (+0.0 to +0.0) | +5.0 (+0.0 to +15.0) | +0.0 (+0.0 to +0.0) |

Right version first when newer wording is ranked higher. For information only: the decay in the tables above was chosen on development questions.

| Score lost per year of age | What is true now | What was true in release X | When did it change | Fact that never changed |
| --- | --- | --- | --- | --- |
| 0% | 37% | 20% | 23% | 95% |
| 1% | 56% | 16% | 23% | 95% |
| 2% | 63% | 15% | 17% | 90% |
| 5% | 67% | 9% | 17% | 85% |
| 10% | 59% | 8% | 16% | 55% |
| 20% | 52% | 5% | 16% | 45% |
| 40% | 48% | 5% | 14% | 45% |

The same on the 178 questions the label check did not flag:

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 46% (37% to 56%) | 42% (32% to 52%) | 29% (21% to 36%) | 1964 |
| All versions, no time | 74% (62% to 84%) | 41% (32% to 51%) | 32% (23% to 42%) | 2324 |
| All versions, newer ranked higher | 74% (62% to 84%) | 41% (32% to 51%) | 32% (23% to 42%) | 2324 |
| Simple release filter | 81% (72% to 91%) | 64% (55% to 73%) | 0% (0% to 6%) | 2191 |
| Section history (this project) | 88% (80% to 95%) | 72% (62% to 82%) | 0% (0% to 6%) | 2117 |

## Retrieval with hashing-512

219 frozen test questions, top 5. Percentages have 95% intervals from resampling sections.

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 40% (31% to 49%) | 31% (22% to 39%) | 28% (21% to 35%) | 1868 |
| All versions, no time | 64% (55% to 73%) | 32% (24% to 40%) | 35% (26% to 45%) | 2497 |
| All versions, newer ranked higher | 64% (55% to 73%) | 32% (24% to 40%) | 35% (26% to 45%) | 2497 |
| Simple release filter | 80% (73% to 86%) | 50% (42% to 58%) | 0% (0% to 5%) | 2147 |
| Section history (this project) | 90% (84% to 94%) | 65% (56% to 74%) | 0% (0% to 5%) | 1863 |

Right version in the top 5, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 93% (81% to 100%) | 12% (7% to 19%) | 20% (11% to 32%) | 19% (8% to 32%) | 23% (8% to 43%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, no time | 78% (60% to 93%) | 57% (44% to 69%) | 50% (38% to 62%) | 52% (38% to 69%) | 45% (24% to 67%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, newer ranked higher | 78% (60% to 93%) | 57% (44% to 69%) | 50% (38% to 62%) | 52% (38% to 69%) | 45% (24% to 67%) | 95% (85% to 100%) | 95% (85% to 100%) |
| Simple release filter | 93% (81% to 100%) | 89% (81% to 95%) | 50% (38% to 62%) | 52% (38% to 69%) | 45% (24% to 67%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 100% (86% to 100%) | 91% (83% to 98%) | 77% (64% to 87%) | 83% (71% to 95%) | 64% (43% to 82%) | 100% (84% to 100%) | 100% (84% to 100%) |

Right version first, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 70% (54% to 86%) | 8% (3% to 14%) | 14% (6% to 24%) | 14% (5% to 26%) | 14% (0% to 29%) | 80% (60% to 95%) | 80% (60% to 95%) |
| All versions, no time | 37% (18% to 58%) | 20% (12% to 29%) | 11% (3% to 20%) | 10% (0% to 22%) | 14% (0% to 29%) | 85% (65% to 100%) | 85% (65% to 100%) |
| All versions, newer ranked higher | 37% (18% to 58%) | 20% (12% to 29%) | 11% (3% to 20%) | 10% (0% to 22%) | 14% (0% to 29%) | 85% (65% to 100%) | 85% (65% to 100%) |
| Simple release filter | 74% (56% to 90%) | 58% (45% to 71%) | 11% (3% to 20%) | 10% (0% to 22%) | 14% (0% to 29%) | 80% (60% to 95%) | 80% (60% to 95%) |
| Section history (this project) | 78% (60% to 93%) | 61% (47% to 75%) | 53% (40% to 65%) | 67% (51% to 81%) | 27% (10% to 45%) | 80% (60% to 95%) | 90% (75% to 100%) |

Right section in the top 5, in any version:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 93% (81% to 100%) | 61% (47% to 75%) | 52% (38% to 65%) | 50% (34% to 67%) | 55% (33% to 76%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, no time | 93% (81% to 100%) | 75% (61% to 88%) | 67% (54% to 80%) | 69% (54% to 84%) | 64% (43% to 83%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, newer ranked higher | 93% (81% to 100%) | 75% (61% to 88%) | 67% (54% to 80%) | 69% (54% to 84%) | 64% (43% to 83%) | 95% (85% to 100%) | 95% (85% to 100%) |
| Simple release filter | 93% (81% to 100%) | 89% (81% to 95%) | 67% (54% to 80%) | 69% (54% to 84%) | 64% (43% to 83%) | 100% (84% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 100% (86% to 100%) | 91% (83% to 98%) | 80% (68% to 90%) | 86% (73% to 96%) | 68% (48% to 87%) | 100% (84% to 100%) | 100% (84% to 100%) |

First copy of the right section is from the wrong time:

| Setup | changed, now (n=27) | changed, past release (n=88) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- |
| Newest docs only | 0% (0% to 14%) | 49% (38% to 60%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, no time | 52% (31% to 72%) | 47% (35% to 59%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, newer ranked higher | 52% (31% to 72%) | 47% (35% to 59%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Simple release filter | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Section history (this project) | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |

Section history minus simple filter, in percentage points, same questions:

| Questions | Right version in top 5 | Right version first | Wrong-time copy first |
| --- | --- | --- | --- |
| all | +9.6 (+5.1 to +14.7) | +15.1 (+9.6 to +20.3) | +0.0 (+0.0 to +0.0) |
| changed, now | +7.4 (+0.0 to +19.2) | +3.7 (+0.0 to +12.0) | +0.0 (+0.0 to +0.0) |
| changed, past release | +2.3 (-2.1 to +6.8) | +3.4 (-4.2 to +11.6) | +0.0 (+0.0 to +0.0) |
| changed, when | +26.6 (+13.9 to +39.3) | +42.2 (+28.1 to +55.6) | - |
| changed, when, both values named | +30.9 (+14.0 to +47.7) | +57.1 (+38.6 to +74.4) | - |
| changed, when, no value named | +18.2 (-0.1 to +38.1) | +13.6 (+0.0 to +27.3) | - |
| never changed | +0.0 (+0.0 to +0.0) | +5.0 (+0.0 to +12.5) | +0.0 (+0.0 to +0.0) |
| never changed, now | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| never changed, past release | +0.0 (+0.0 to +0.0) | +10.0 (+0.0 to +25.0) | +0.0 (+0.0 to +0.0) |

Right version first when newer wording is ranked higher. For information only: the decay in the tables above was chosen on development questions.

| Score lost per year of age | What is true now | What was true in release X | When did it change | Fact that never changed |
| --- | --- | --- | --- | --- |
| 0% | 37% | 20% | 11% | 85% |
| 1% | 59% | 15% | 12% | 80% |
| 2% | 70% | 16% | 19% | 75% |
| 5% | 63% | 12% | 16% | 60% |
| 10% | 63% | 11% | 14% | 50% |
| 20% | 56% | 9% | 16% | 45% |
| 40% | 56% | 10% | 14% | 45% |

The same on the 178 questions the label check did not flag:

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 48% (38% to 58%) | 37% (27% to 47%) | 32% (24% to 39%) | 1894 |
| All versions, no time | 69% (59% to 80%) | 36% (27% to 46%) | 36% (26% to 45%) | 2731 |
| All versions, newer ranked higher | 69% (59% to 80%) | 36% (27% to 46%) | 36% (26% to 45%) | 2731 |
| Simple release filter | 84% (78% to 90%) | 55% (45% to 65%) | 0% (0% to 6%) | 2150 |
| Section history (this project) | 93% (88% to 97%) | 69% (59% to 79%) | 0% (0% to 6%) | 1908 |

## Retrieval with BM25 only

219 frozen test questions, top 5. Percentages have 95% intervals from resampling sections.

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 41% (32% to 50%) | 30% (22% to 39%) | 27% (20% to 34%) | 1571 |
| All versions, no time | 62% (52% to 72%) | 27% (20% to 35%) | 34% (25% to 43%) | 1546 |
| All versions, newer ranked higher | 62% (52% to 72%) | 27% (20% to 35%) | 34% (25% to 43%) | 1546 |
| Simple release filter | 78% (70% to 85%) | 51% (41% to 60%) | 0% (0% to 5%) | 1667 |
| Section history (this project) | 87% (80% to 93%) | 62% (52% to 71%) | 0% (0% to 5%) | 1548 |

Right version in the top 5, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 93% (81% to 100%) | 12% (7% to 19%) | 23% (13% to 35%) | 24% (12% to 38%) | 23% (8% to 43%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, no time | 85% (71% to 97%) | 58% (45% to 71%) | 50% (38% to 63%) | 50% (36% to 66%) | 50% (32% to 70%) | 75% (55% to 90%) | 75% (55% to 90%) |
| All versions, newer ranked higher | 85% (71% to 97%) | 58% (45% to 71%) | 50% (38% to 63%) | 50% (36% to 66%) | 50% (32% to 70%) | 75% (55% to 90%) | 75% (55% to 90%) |
| Simple release filter | 93% (81% to 100%) | 85% (73% to 95%) | 50% (38% to 63%) | 50% (36% to 66%) | 50% (32% to 70%) | 95% (85% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 96% (88% to 100%) | 88% (76% to 97%) | 75% (63% to 85%) | 86% (73% to 96%) | 55% (36% to 73%) | 95% (85% to 100%) | 100% (84% to 100%) |

Right version first, by kind of question:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 70% (54% to 86%) | 8% (3% to 14%) | 16% (7% to 27%) | 14% (5% to 26%) | 18% (4% to 36%) | 75% (55% to 90%) | 75% (55% to 90%) |
| All versions, no time | 33% (15% to 54%) | 22% (13% to 31%) | 12% (5% to 21%) | 10% (2% to 20%) | 18% (4% to 36%) | 60% (40% to 80%) | 60% (40% to 80%) |
| All versions, newer ranked higher | 33% (15% to 54%) | 22% (13% to 31%) | 12% (5% to 21%) | 10% (2% to 20%) | 18% (4% to 36%) | 60% (40% to 80%) | 60% (40% to 80%) |
| Simple release filter | 78% (60% to 93%) | 60% (46% to 74%) | 12% (5% to 21%) | 10% (2% to 20%) | 18% (4% to 36%) | 75% (55% to 90%) | 70% (50% to 90%) |
| Section history (this project) | 78% (60% to 93%) | 61% (47% to 75%) | 47% (34% to 59%) | 60% (45% to 74%) | 23% (9% to 39%) | 80% (60% to 95%) | 70% (50% to 90%) |

Right section in the top 5, in any version:

| Setup | changed, now (n=27) | changed, past release (n=88) | changed, when (n=64) | changed, when, both values named (n=42) | changed, when, no value named (n=22) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Newest docs only | 93% (81% to 100%) | 60% (46% to 74%) | 53% (39% to 67%) | 52% (36% to 70%) | 55% (33% to 76%) | 95% (85% to 100%) | 95% (85% to 100%) |
| All versions, no time | 93% (81% to 100%) | 72% (58% to 84%) | 62% (49% to 75%) | 67% (52% to 82%) | 55% (33% to 76%) | 75% (55% to 90%) | 75% (55% to 90%) |
| All versions, newer ranked higher | 93% (81% to 100%) | 72% (58% to 84%) | 62% (49% to 75%) | 67% (52% to 82%) | 55% (33% to 76%) | 75% (55% to 90%) | 75% (55% to 90%) |
| Simple release filter | 93% (81% to 100%) | 85% (73% to 95%) | 62% (49% to 75%) | 67% (52% to 82%) | 55% (33% to 76%) | 95% (85% to 100%) | 100% (84% to 100%) |
| Section history (this project) | 96% (88% to 100%) | 88% (76% to 97%) | 78% (66% to 88%) | 86% (73% to 96%) | 64% (43% to 83%) | 95% (85% to 100%) | 100% (84% to 100%) |

First copy of the right section is from the wrong time:

| Setup | changed, now (n=27) | changed, past release (n=88) | never changed, now (n=20) | never changed, past release (n=20) |
| --- | --- | --- | --- | --- |
| Newest docs only | 0% (0% to 14%) | 48% (37% to 60%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, no time | 52% (31% to 73%) | 44% (33% to 56%) | 0% (0% to 16%) | 0% (0% to 16%) |
| All versions, newer ranked higher | 52% (31% to 73%) | 44% (33% to 56%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Simple release filter | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |
| Section history (this project) | 0% (0% to 14%) | 0% (0% to 7%) | 0% (0% to 16%) | 0% (0% to 16%) |

Section history minus simple filter, in percentage points, same questions:

| Questions | Right version in top 5 | Right version first | Wrong-time copy first |
| --- | --- | --- | --- |
| all | +8.7 (+4.7 to +13.0) | +11.0 (+7.1 to +14.6) | +0.0 (+0.0 to +0.0) |
| changed, now | +3.7 (+0.0 to +12.5) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| changed, past release | +2.3 (+0.0 to +6.0) | +1.1 (+0.0 to +3.7) | +0.0 (+0.0 to +0.0) |
| changed, when | +25.0 (+12.7 to +37.5) | +34.4 (+21.9 to +46.0) | - |
| changed, when, both values named | +35.7 (+20.9 to +51.1) | +50.0 (+34.9 to +65.1) | - |
| changed, when, no value named | +4.5 (-9.5 to +19.1) | +4.5 (-9.5 to +19.1) | - |
| never changed | +0.0 (+0.0 to +0.0) | +2.5 (+0.0 to +7.5) | +0.0 (+0.0 to +0.0) |
| never changed, now | +0.0 (+0.0 to +0.0) | +5.0 (+0.0 to +15.0) | +0.0 (+0.0 to +0.0) |
| never changed, past release | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |

Right version first when newer wording is ranked higher. For information only: the decay in the tables above was chosen on development questions.

| Score lost per year of age | What is true now | What was true in release X | When did it change | Fact that never changed |
| --- | --- | --- | --- | --- |
| 0% | 33% | 22% | 12% | 60% |
| 1% | 48% | 15% | 11% | 55% |
| 2% | 56% | 16% | 11% | 50% |
| 5% | 56% | 11% | 12% | 40% |
| 10% | 56% | 8% | 14% | 35% |
| 20% | 56% | 7% | 14% | 35% |
| 40% | 44% | 7% | 11% | 30% |

The same on the 178 questions the label check did not flag:

| Setup | Right version in the top 5 | Right version first | First copy of the right section is from the wrong time | Tokens sent |
| --- | --- | --- | --- | --- |
| Newest docs only | 48% (38% to 58%) | 36% (26% to 46%) | 31% (24% to 38%) | 1581 |
| All versions, no time | 67% (56% to 78%) | 31% (22% to 41%) | 35% (25% to 44%) | 1545 |
| All versions, newer ranked higher | 67% (56% to 78%) | 31% (22% to 41%) | 35% (25% to 44%) | 1545 |
| Simple release filter | 83% (75% to 91%) | 56% (46% to 67%) | 0% (0% to 6%) | 1656 |
| Section history (this project) | 90% (83% to 96%) | 65% (54% to 75%) | 0% (0% to 6%) | 1591 |

## Answers from llama3.2:latest

| Setup | Right | 95% interval | Gave a value from the wrong time | changed, now | changed, past release | changed, when | never changed | Prompt tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All versions, no time | 17 of 37 | 31% to 62% | 4 | 7 of 10 | 4 of 11 | 0 of 10 | 6 of 6 | 816 |
| Simple release filter | 20 of 37 | 38% to 69% | 0 | 7 of 10 | 7 of 11 | 0 of 10 | 6 of 6 | 939 |
| Section history (this project) | 21 of 37 | 41% to 71% | 0 | 7 of 10 | 7 of 11 | 2 of 10 | 5 of 6 | 860 |
