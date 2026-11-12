# B024 five-repeat matched comparison

Reviewer-requested matched rerun, five repeats in each format.

| Format | Commit | Clean worktree | Answer | Tool | Overall |
|---|---|---|---:|---:|---:|
| Pre-compaction | `802b34e` | yes | 5/5 | 5/5 | 5/5 |
| Compact | `88d3976` | yes | 3/5 | 3/5 | 3/5 |

The compact result therefore shows an observed regression relative to the
pre-compaction control. This evidence does not satisfy a literal rule that no
previously passing question may regress. Final disposition requires an
explicit reviewer/team decision or a code change; it is not classified as
generic model variability.
