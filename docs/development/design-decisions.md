# Design decisions

These choices guide implementation and review. Track new work in the [roadmap issue](https://github.com/dataprofessor/showflow/issues/5). When a decision changes, update the relevant entry with the reason and the issue or PR.

| Decision | Why it matters | What to check |
| --- | --- | --- |
| Keep local Python use independent of LLMs and hosted accounts | A developer can run a deterministic script or let an external agent plan it. | Exercise the public API without provider keys. |
| Support native hosts and Linux cloud computers directly | A cloud agent may have a virtual display while a laptop has native application permissions. Docker is out of scope. | Detect real capabilities. Describe host requirements separately from appearance. |
| Preserve editable browser projects | Repeating actions can change external state. | Re-export from the saved project when only timing, framing or speech changes. |
| Keep narration and captions off by default | Silent exports avoid speech generation and preserve the original page. | Test silent export before opting into local or hosted speech. Keep Kokoro data separately downloadable. |
| Protect recording data | Screens, command histories and speech can contain personal information. | Use isolated profiles, inspect output, and send text to hosted services only when explicitly selected. |
| Use real software in public examples | Readers should be able to reproduce the demonstrated behavior. | Show actual controls and output. Disclose styling, framing and post-processing. Never pass a styled recording off as native capture. |
| Keep original personal assets out of the distribution | Publishing a package redistributes every included file. | Prefer generated effects and licensed assets. Review [distribution notes](https://github.com/dataprofessor/showflow/blob/master/THIRD_PARTY.md) and run [package checks](https://github.com/dataprofessor/showflow/blob/master/scripts/check_dist.py). |

For current defaults see the [Python guide](../GUIDE.md). The [release policy](../RELEASING.md) keeps versions on 0.1.x until the owner changes it.

## Independent implementation

Treat other computer-use projects as sources of high-level ideas only. Design Showflow's algorithms, interfaces and tests independently using its own requirements and official dependency documentation. Do not copy, translate or adapt their source code.
