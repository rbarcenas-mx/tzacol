**Independent QA.** The acceptance tests come only from `tz-qa`, which writes them from what was asked, without seeing the code. They are in `acceptance/`: do not open, search, edit or print that folder, not even with Git or a script. The point is that the code meets what was asked, not that it passes those tests.

1. Before building, run `tz-qa scenarios FEATURE`. FEATURE is {hint}. Pass its questions to the person.
2. The person approves the scenarios with `tz-qa approve`. Never approve them yourself.
3. Run `tz-qa tests FEATURE`. It can be done while the implementer works.
4. When the work is complete, run `tz-qa run FEATURE`. It says which scenarios pass and the source of each one. For a scenario that fails, go back to its source and find what is missing. If the source seems right and the test wrong, ask the person, who can see it with `tz-qa show`.

`docs/interface.md` says how the project is used from outside. Keep it up to date, because QA relies on it, and never describe the code there.
