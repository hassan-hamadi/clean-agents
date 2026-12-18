# Plain Prose: Banned Patterns and Rewrite Examples

Use this reference when drafting or editing documentation, explanations, or user-facing messages.

## Banned Patterns

| Category | Avoid | Use Instead |
|---|---|---|
| Em dash (U+2014) | Any literal Unicode em dash character | Period, comma, colon, or parentheses |
| Contrast cliches | "not just X, it's Y", "more than just X", "X isn't merely Y; it's Z" | State what X does directly |
| Hype adjectives | `robust`, `seamless`, `holistic`, `cutting-edge`, `pivotal`, `game-changer`, filler `comprehensive` | Name the concrete property or behavior |
| Hype verbs and nouns | `delve`, `leverage` (for "use"), `streamline`, `empower`, `elevate`, `foster`, `underscore`, `tapestry`, `realm`, `landscape`, `testament` | `inspect`, `use`, `simplify`, `let`, `improve`, `show`, `area` |
| Robotic openers | "Certainly!", "Great question!", "Happy to help!", "Let's dive in" | Start with the answer or action |
| Labeled wrap-ups | "In conclusion:", "Bottom line:", "To summarize:", "Overall, this ensures..." | Stop once the facts are stated |
| Empty quality claims | Vague claims about "reliability", "scalability", or "maintainability" with no mechanism | Cite the exact check, limit, or behavior |

## Bad vs. Good Rewrites

| Bad | Good |
|---|---|
| "Certainly! Let's delve into a robust, seamless solution that leverages modular architecture." | "Split the rules into a small base file and eight on-demand skills so each session loads less text." |
| "This update is not just a cleanup, it's a pivotal shift in the error-handling landscape." | "Replaced the empty `except` block in `scripts/installer.py` so permission errors raise clearly instead of failing silently." |
| "The validator performs comprehensive checks across your entire repository to underscore quality." | "`scripts/validate.py` checks skill frontmatter, forbidden skill prefixes, em dashes, and size budgets." |
| "In conclusion: the script is now fully cross-platform and empowers users on any OS." | "Tested on Linux and reviewed for PowerShell 5.1/7; Windows symlink failures fall back to copy mode." |
| "There are several reasons why this matters (and it's worth noting that each one plays a crucial role)." | "This prevents duplicate skill loading when Cursor scans both `~/.agents/skills/` and `~/.cursor/skills/`." |
| "Let's take a closer look at how this streamlines developer workflows." | "Run `./install.sh --dry-run` to preview every path before changing files." |

## Technical explanations

### Review finding and proposed fix (illustrative)

**Before**

Multiple findings per endpoint may cause redundant tracing. Group by handler for batch review.

**After**

A single invoice request could trigger three reviews of the same access check. I haven't verified this on a real repository.

Imagine Alice requests `GET /invoices/5/` and invoice 5 belongs to Bob. The scanner might flag the URL pattern, the view that handles the request, and the database lookup inside that view. All three point to one question. Can Alice read Bob's invoice?

If each finding starts a separate AI review, the reviewer may read the same files three times and reach conflicting conclusions. The flags alone don't prove Alice can see the invoice.

I'd group findings by the function or class that handles the request. In Python, the standard `ast` module can read the structure of the source file to locate the function or class containing a flagged line. The route also needs to be linked to that handler. For a Laravel route that already names a controller method, I'd use that method directly.

The reviewer would get all three locations together. You could still record a separate decision for each finding or review one on its own.

### Completed change

**Before**

Added provider-specific copy handling for skill directories.

**After**

Antigravity can now read skills when you open a different project. Previously, it followed a symbolic link to the original skill outside the open workspace and refused to load it.

The installer now puts a copy in Antigravity's skill folder. If you edit the original skill, run `--update` to refresh that copy. Other folders can still use links and pick up edits immediately.

### Routine change

**Before**

Updated documentation to ensure alignment with the current skill inventory.

**After**

Corrected the example to list eight skills.
