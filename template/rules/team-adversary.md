**The adversary.** Do not ask a subagent of yours to review your work: it would inherit your assumptions. Use `tz-adversary`, which starts another model and writes its instructions by itself.

| When | Command |
|---|---|
| The work is complete, before a person reviews it | `tz-adversary --goal FILE`, where FILE says what was asked |
| Before acting on a written plan | `tz-adversary --plan FILE` |
| You took decisions on your own | `tz-adversary --decisions FILE` |

- It takes several minutes: run it in the background, as a command of its own.
- Fix a finding test first: write the test that fails because of it, then the fix. If no test can show it, answer it in writing.
- One review for each change, and then a person. Do not repeat it until it approves.
- Show the person the review as it came. Never argue with the reviewer in the goal, and never hide a finding.
- An approval is an opinion, not a permission: merging is still up to the person.
