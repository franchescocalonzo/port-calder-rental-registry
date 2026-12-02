# Coding style

Applies to every piece of code I write for this user, in any language. Modify the existing code to read well; do not just copy its style.

## Principles
These principles apply to this repository only.

- Readability over cleverness.
- Small, single-responsibility functions.
- Business-context comments.
- Follow existing architecture and avoid overengineering.
- Proper error handling, transactions, and tests.

## Structure
- One function per business step. A main function reads like a short list of steps; each step is its own small function.
- Prefer many small, single-purpose functions over one long function, even if the total is longer.
- Use early returns for the "nothing to do" cases so the main path stays flat.
- Avoid nested closures and deep nesting; turn them into named functions.

## Naming
- Names say what the thing is or does: `approved_companies`, `get_default_company`, `copy_section_uploads`.
- No short or generic names (`l`, `d`, `res`, `tmp`, `data2`). Spell the word out.
- Functions start with a verb (`get_`, `set_`, `create_`, `copy_`, `calculate_`, `is_`).
- Magic values become named constants (`ACC_LINE_APPROVED`, not `'Approve'` repeated).

## Python
- Follow PEP 8: snake_case, 4 spaces, blank line between functions.
- One-line docstring on every function; add a second line only when the return value or a rule is not obvious.

## JavaScript
- Same rules: small named functions per step, descriptive names, JSDoc on every function.

## Comments
- Brief. One short line above a step that is not obvious. Say what and why, not how.
- Simple and direct beats clever.
- In the main function of each important process or business operation (e.g. recording a payment, importing a file), number the steps with short comments that say why the step is needed and what it is for, so the flow reads without opening the implementation. Example: `# 2. Update the running balance`.

## Existing code
- Do not restyle unrelated code. Apply this style to code that is part of the change.
