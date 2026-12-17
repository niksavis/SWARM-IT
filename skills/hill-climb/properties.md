# Property sets

Pick 3 to 7 lines for the artifact type, or write your own in the same form: `name: what a 10 means`. Names are lowercase letters, digits and hyphens. Copy the chosen lines into the properties file for `start`.

## code

- correctness: Every input, including empty, zero and the largest, gives the right result.
- safety: No input can cause data loss, a path escape or a command built from untrusted text.
- tests: Each behaviour has a test that fails when the behaviour breaks.
- simplicity: Nothing could be removed without losing a behaviour someone asked for.
- readability: A new reader can say what each function does after one read.
- errors: Every failure names its cause and the next step, and leaves no half-written state.

## plan

- coverage: Every goal of the request maps to at least one step.
- order: Each step has its inputs ready from earlier steps.
- done-states: Each step has a check that says it is finished.
- recovery: Each risky step has an undo or a backup made before it.
- risk: Each step that can fail names how it fails and what happens then.
- size: Each step fits in one working session.

## document

- facts: Every number, version, path and claim is true and has a source or a command.
- coverage: The reader finds an answer to every question the intent names.
- wording: One term for one thing, and every instruction can be read only one way.
- actionable: The reader knows the next action after each section.

## skill

- trigger: It starts on the requests it is for and on no other request.
- clear-steps: Each step says what to run or write, and what counts as done.
- misuse: A wrong argument or a missing input is refused by name before any damage.
- brevity: No line repeats another, and no line could be cut without losing a rule.
- facts: Every command, path and flag in it exists and works as written.

## design

- fit: It meets each need in the intent and nothing more.
- simplicity: It has the fewest parts that meet the need.
- failure: Each part that can fail has a defined behaviour when it fails.
- testability: Each part can be tested without the others running.
- change: The next likely change touches one part.
