# Follow-up review — 11 December 2026

Starting revision: PR #10 head `ce8a403054c87650e32ac1a410f073ac9e92615c`. The user forwarded a Claude review that approved the earlier changes and identified six follow-ups. No review logs/artifacts or exact inspected SHA were supplied; PR comments contained no additional evidence. Its Python 3.13 and Chrome results remain **USER_EVIDENCE — forwarded third-party report**, separate from commands run here.

| Follow-up | Change | Verification |
| --- | --- | --- |
| Failed build caption also says exit 0 | Caption names the **inspector process exit** and explains that the backend build error was caught and reported. No backend exit code is invented. | Actual app-handler regression and HTTP wrong-root build. |
| `environment_overrides` names a complete environment | New builder commands record `environment`; reader labels the effective isolated environment. Historical override records remain readable and unchanged. | Builder environment regression; both old/new record shapes rendered. |
| Default PATH omits nonstandard compiler installations | Resolve GCC/G++ using absolute host PATH entries, quote absolute executable paths, and use only their directories plus OS defaults in child PATH. Ignore inherited CC/CFLAGS and other compiler configuration. | Actual native build with PATH containing only a temporary compiler directory with spaces; successful import and deliberate initializer-symbol failure. |
| Initial autofocus bypasses the skip link | Initial rendering leaves focus alone; later hash navigation focuses main as before. | Actual app module executed against a DOM stub: no initial focus, skip click preserves hash/view, later route change focuses main. Native browser Tab/Enter traversal remains unverified here. |
| Phone layout overflows | Allow grid children/code wrappers to shrink, wrap long text/links, use bounded mobile tracks and keep wide code/tables in local scrolling containers. | STATIC CSS inspection; HTTP and Node renders pass. Actual 390px layout measurements remain unverified. |
| Sidebar part marker overlaps title | Separate marker and title spans into max-content / shrinkable grid tracks. | Rendered markup and STATIC CSS inspection. Actual visual geometry remains unverified. |

## Execution evidence

`evidence/review-followup/verification.json` is the latest index; previous captures under `evidence/remediation/` remain unchanged. This pass uses CPython 3.12.16, pip 26.2.2, setuptools 84.2.1 and packaging 26.4 on the review workspace's Linux host.

- **ASSISTANT_RUN:** `python -m unittest discover -s tests -v` — 204 tests run, 197 passed, 7 tool-dependent skips. `npm test` — 53 passed. Logs are in this pass's evidence directory.
- **ASSISTANT_RUN:** `python experiments/toolchain_review.py --output evidence/review-followup/native-toolchain.json` — real compiler/linker output, effective environments, artifacts and expected loader failure retained. This tests nonstandard executable discovery on Linux; it does not certify macOS/Homebrew native builds.
- **ASSISTANT_RUN:** `python tools/verify_http_review.py --output evidence/review-followup/http` — 16 API routes, live edited build and target-tag checks; 683 Node-rendered states/internal destinations, 88 retained-file requests. Raw API payloads are losslessly retained as `http/api-snapshots.json.gz`, with the decoded SHA-256 in the verification index. The render verifier accepts either JSON or gzip JSON.
- **STATIC / ASSISTANT_RUN:** acceptance-report and Ubuntu source-line consistency checks; final manifest hash comparison.
- **UNVERIFIED:** new CSS geometry, responsive/light/dark appearance, real browser keyboard traversal, browser console/failed requests and assistive technology. The Chromium launcher still points to a missing binary. Claude's forwarded earlier browser pass does not verify these later edits.

The native compiler regression and environment rename preserve the original containment fix: inherited pip target/prefix/configuration and host compiler flags are not copied into child processes. This remains trusted fixed-code execution, not OS isolation. The five material partial requirements and wider scope boundaries in ACCEPTANCE_REPORT.md remain unchanged.

## Browser recheck (headless Chrome, 11 December 2026)

**CLAUDE_RUN:** Google Chrome for Testing 158 (headless, Playwright, mobile viewport) loaded 15 routes at 320, 360, 390 and 414px. Before the final CSS addendum, three spots still overflowed the viewport: the "Remove packages.find (automatic discovery)" button (global `button{white-space:nowrap}`), long `tool.setuptools.packages.find.*` field names, and the State page object graph at 320px. After `.control-row button{white-space:normal}`, `summary code{overflow-wrap:anywhere}` and a wrapping mobile `.object-graph`, document scroll width equals viewport width on all 60 route/width combinations. Sidebar part markers and titles do not overlap at any tested width. On a fresh load nothing is focused, the first Tab reaches the skip link, and Enter moves focus to `main`. The failed-build caption renders "Inspector process exit: 0. Backend wheel build failed…". No console errors or failed requests were observed. Assistive-technology output was not tested.
