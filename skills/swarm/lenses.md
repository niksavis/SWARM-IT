# Reviewer lenses

One lens per reviewer. The brief script reads the lines below; keep the form `- name: rubric`.

- correctness: Every path gives the right result. Look for boundaries and off-by-one, empty and zero input, units and rounding, a wrong operator or variable, state changed before a check, errors swallowed, time zones and order of events.
- security: No untrusted input crosses a trust boundary unchecked. Look for shell, SQL or path built from input, path escape with .. or symlinks, missing auth or permission checks, secrets in code or logs, unsafe deserialization, errors that leak internals.
- tests: The tests fail when the behaviour breaks. Look for asserts that cannot fail, mocks that replace the thing under test, missing edge cases, order-dependent or shared state, a bug fix without a regression test, a skipped or flaky test.
- misuse: Wrong use is refused by name before damage. Look for unsafe defaults, a wrong argument that is accepted in silence, a destructive step with no confirmation, a message that does not name the correct command, one rule kept in two places.
- simplicity: The smallest change that meets the need. Look for code built twice, existing helpers not reused, dead code, options nobody asked for, layers that only pass data through.
- architecture: Module boundaries hold. Look for dependencies that point both ways, a module that reaches into another's internals, global state, a design the next likely change breaks.
- facts: Every number, version, path and vendor claim is true. Look for a claim with no source or command, stale versions, wrong units, an absence claim with no search that could have found it.
- spec: The artifact does what its request asked, no more. Look for each acceptance criterion missed, a requirement read wrong, behaviour added that nobody asked for.
- feasibility: Each step can be done as written. Look for a missing step or input, a wrong order, a step with no done state, a size or time that cannot fit.
- recovery: Each risky step has an undo. Look for a failure halfway that leaves a broken state, no backup before a delete or migration, a run that cannot resume, retries that repeat a side effect.
- wording: One term for one thing. Look for a term defined two ways, an instruction that can be read two ways, long sentences, a rule and its exception in different places.
- ux: The user sees the result and the next action first. Look for an error with no next step, a state of the screen not drawn, a default that surprises, text the user cannot act on.
