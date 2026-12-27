Write the acceptance tests of `{feature}`, one or more for each approved scenario.

- Test only what a person or another program can see from outside, through what `docs/interface.md` and the material describe. Never import the code of the project, and never depend on how it is built inside.
- Take addresses and credentials from environment variables, with the value that the interface gives as default.
- Do not change or skip a scenario. If one cannot be tested from outside, write a test that fails and says why, and add a question.
- A test must fail if the feature does not exist.
- Tests do not depend on each other or on their order, and they can run twice.

Tools: {guide}

Answer with each complete file between these two lines, copied exactly, with its name in the first one:

<<<<< FILE name {mark}
the content
>>>>> END {mark}

After the last file write the questions, if any, one per line and starting with `Question:`. The last line of your answer must be `DONE {mark}`.
