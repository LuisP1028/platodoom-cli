# Functional Specification 038: Remaining Obtainable GitHub Profile Achievements for `@LuisP1028`

**Status:** Specification Only (`DO NOT CODE YET`)  
**Target Account:** `https://github.com/LuisP1028`  
**Audit Snapshot:** December 26, 2026 (live-verified exclusions: `Quickdraw` and `Pull Shark` are already unlocked on `@LuisP1028` and are omitted from this specification)  
**Scope:** Strictly outlines the **5 currently obtainable GitHub Profile Achievements** that `@LuisP1028` has **not yet unlocked** — what each achievement is, its verified tier thresholds, exact unlock mechanics, observable `{correct required outputs}`, indexing latency envelopes, and edge-case failure modes.

---

## Summary Matrix of Unlocked-Yet Obtainable Achievements

| # | Achievement | Tier Structure | Verified Thresholds (Base / `x2` Bronze / `x3` Silver / `x4` Gold) | Core Qualifying Event |
|---|---|---|---|---|
| 1 | **YOLO** | Single-tier | `1` | Merging a pull request without any submitted code review |
| 2 | **Pair Extraordinaire** | Multi-tier | `1` / `10` / `24` / `48` | Merged pull requests containing a commit co-authored by another GitHub user |
| 3 | **Galaxy Brain** | Multi-tier | `2` / `8` / `16` / `32` | Discussion replies accepted as the answer by another user in repository Q&A Discussions |
| 4 | **Public Sponsor** | Single-tier | `1` | Completing a public GitHub Sponsors payment (`$1+` USD, one-time or monthly) |
| 5 | **Starstruck** | Multi-tier | `16` / `128` / `512` / `4,096` | Distinct stars accumulated on a single original non-fork repository created by `@LuisP1028` |

---

## 1. YOLO

### What It Is
A single-tier GitHub Profile Achievement recognizing a pull request merged without a code review.
- **Official Modal Tagline:** `You want it? You merge it.`
- **Official Event Label:** `Merged without a review`
- **Tiers:** Single-tier (Base badge only; no Bronze/Silver/Gold tiers).

### How to Obtain It
- **Qualifying Trigger:** Merge a pull request on a repository where you hold merge permissions while **zero code reviews** have been submitted on that pull request.
- **Two Empirically Observed Trigger Paths:**
  1. **Personal Solo Merge:** Open a pull request on a personal repository you own and merge it yourself with zero reviewers assigned and zero submitted reviews.
  2. **Review-Requested Unreviewed Merge (Deterministic Fallback):** On a personal repository with a real collaborator, open a pull request, assign that collaborator in the **Reviewers** sidebar, and merge the pull request before any review is submitted.
- **Repository Scope:** Works on both public and private personal repositories (private-repo attribution requires private contributions to be enabled on the profile and displays as `inaccessible` to outside visitors).

### Observable `{correct required outputs}` & Timing Envelope
- **Success State:** `https://github.com/LuisP1028?tab=achievements` displays `Achievement: YOLO` and `https://github.com/users/LuisP1028/achievements/yolo/detail` records the merged PR with `Merged without a review`.
- **Indexing Latency Budget:** Typically seconds to a few minutes; asynchronous GitHub indexing queues can delay display by **24–48 hours**.

### Edge Cases & Failure Modes (`{errors}` / Non-Qualifying States)
- Any submitted review state (Approved, Changes Requested, or Comment review) prior to merge disqualifies the pull request.
- Closing a pull request without merging does not qualify.
- In 2025–2026 empirical testing, solo zero-reviewer merges succeed for some personal repositories and fail to index for others; if no badge appears after 48 hours, the collaborator review-requested path is required.

---

## 2. Pair Extraordinaire

### What It Is
A multi-tier GitHub Profile Achievement recognizing collaborative commits authored by multiple GitHub accounts on merged pull requests.
- **Official Modal Tagline:** `@LuisP1028 coauthored commits on merged pull requests.`
- **Verified Tiers:**
  - **Base (Default):** `1` qualifying merged pull request
  - **Bronze (`x2`):** `10` qualifying merged pull requests
  - **Silver (`x3`):** `24` qualifying merged pull requests
  - **Gold (`x4`):** `48` qualifying merged pull requests

### How to Obtain It
- **Qualifying Trigger:** Merge a pull request containing at least one commit attributed to **two or more distinct GitHub accounts** via GitHub's multi-author commit attribution mechanism.
- **Attribution Mechanics:**
  - The commit message must end with at least one blank line followed by a valid `Co-authored-by: <Name> <<email>>` trailer whose email resolves to a verified email or GitHub noreply address (`<id>+<username>@users.noreply.github.com`) of a **different** GitHub account.
  - Accepting a reviewer's GitHub Pull Request **Suggested Change** via the *Commit suggestion* button automatically creates a qualifying commit with the reviewer's `Co-authored-by:` trailer.
  - **Both** the primary commit author and the user(s) named in `Co-authored-by:` receive achievement credit when the pull request is merged.
- **Repository Scope:** Public and private repositories both qualify (when private contributions are enabled on the profile).

### Observable `{correct required outputs}` & Timing Envelope
- **Pre-Merge Verification:** Viewing the commit on `github.com` displays **both authors' avatars side-by-side** on the commit header.
- **Success State:** `https://github.com/LuisP1028?tab=achievements` displays `Achievement: Pair Extraordinaire` (and the highest tier badge earned per GitHub's September 2026 display rule).
- **Indexing Latency Budget:** Seconds to 72 hours after pull request merge.

### Edge Cases & Failure Modes (`{errors}` / Non-Qualifying States)
- Pushing a co-authored commit directly to `main` without going through a merged pull request does **not** count.
- Listing your own account/email in `Co-authored-by:` does **not** count.
- Unresolved or unverified co-author email addresses (identifiable when only one avatar renders on the GitHub commit page) do **not** count.
- **Squash-and-Merge Stripping:** Standard merge commits and rebase merges preserve trailers reliably; during *Squash and merge*, editing or clearing the squash commit body deletes the `Co-authored-by:` trailer and drops attribution unless preserved in the final commit message.
- Credit is counted **per merged pull request**, not per individual commit inside a single pull request.

---

## 3. Galaxy Brain

### What It Is
A multi-tier GitHub Profile Achievement recognizing accepted technical answers in GitHub Discussions.
- **Official Modal Tagline:** `@LuisP1028 answered discussions.`
- **Verified Tiers:**
  - **Base (Default):** `2` accepted answers
  - **Bronze (`x2`):** `8` accepted answers
  - **Silver (`x3`):** `16` accepted answers
  - **Gold (`x4`):** `32` accepted answers

### How to Obtain It
- **Qualifying Trigger:** Post a comment answering a question inside a repository's **Discussions** tab under a category configured with the **Q&A (Question / Answer)** format, and have **another user** (the discussion creator or a repository maintainer) click **Mark as answer** on your reply.
- **Repository Scope:** Any standard GitHub repository with Q&A Discussions enabled (public or private, with private contributions enabled if private).

### Observable `{correct required outputs}` & Timing Envelope
- **Success State:** The reply displays GitHub's green **Marked as answer** badge, and upon reaching `2` qualifying accepted answers, `https://github.com/LuisP1028?tab=achievements` displays `Achievement: Galaxy Brain`.
- **Indexing Latency Budget:** Typically minutes to 48 hours after the qualifying answer is marked.

### Edge Cases & Failure Modes (`{errors}` / Non-Qualifying States)
- **GitHub Community Exclusion:** `github.com/orgs/community/discussions` has achievements **permanently disabled** (effective February 6, 2024); accepted answers posted there do **not** count.
- **Self-Answering Excluded:** Opening a discussion yourself and marking your own reply as the answer does **not** count; another user must accept the answer.
- **Non-Q&A Categories Excluded:** Discussion categories without answer-marking (e.g., *General*, *Announcements*, *Show and tell*, *Ideas*) cannot produce accepted answers.
- Unmarking an accepted answer revokes its accepted status for ongoing tier counts.

---

## 4. Public Sponsor

### What It Is
A single-tier GitHub Profile Achievement recognizing public financial sponsorship of an open-source contributor or organization through GitHub Sponsors.
- **Official Modal Tagline:** `@LuisP1028 is sponsoring <N> organization(s) or user(s).` (updates to `has sponsored` after sponsorship ends).
- **Tiers:** Single-tier (Base badge only; no Bronze/Silver/Gold tiers).

### How to Obtain It
- **Qualifying Trigger:** Complete at least `1` sponsorship checkout through **GitHub Sponsors** for any eligible open-source maintainer or organization.
- **Amount & Frequency:** Any supported amount (as low as **$1 USD** where a recipient offers a $1 tier or custom amounts), using either a **one-time** payment or a **monthly** recurring tier.
- **Mandatory Visibility Condition:** At checkout, *"Who can see your sponsorship?"* MUST be set to **Everyone (public)**.

### Observable `{correct required outputs}` & Timing Envelope
- **Success State:** `https://github.com/LuisP1028?tab=achievements` displays `Achievement: Public Sponsor` and `https://github.com/users/LuisP1028/achievements/public-sponsor/detail` records `1st sponsorship`.
- **Persistence Behavior:** Empirically verified to remain permanently on the profile even after a one-time sponsorship completes or a recurring sponsorship is later ended.
- **Indexing Latency Budget:** Typically seconds to a few minutes after payment confirmation (up to 24 hours).

### Edge Cases & Failure Modes (`{errors}` / Non-Qualifying States)
- Selecting **Private** sponsorship visibility at checkout prevents the badge from unlocking.
- Sponsoring via external platforms (e.g., Buy Me a Coffee, Patreon, Open Collective outside GitHub Sponsors) does not trigger this GitHub achievement.

---

## 5. Starstruck

### What It Is
A multi-tier GitHub Profile Achievement recognizing a repository created by the user that reaches milestone star counts.
- **Official Modal Tagline:** `@LuisP1028 created a repository that has many stars.`
- **Verified Tiers:**
  - **Base (Default):** `16` stars on one repository
  - **Bronze (`x2`):** `128` stars on one repository
  - **Silver (`x3`):** `512` stars on one repository
  - **Gold (`x4`):** `4,096` stars on one repository

### How to Obtain It
- **Qualifying Trigger:** Reach at least `16` stars from distinct other GitHub users on **one single non-fork repository** created under `@LuisP1028`.
- **Repository Scope:** Must be an original (non-fork) repository created under your personal account (effectively public so other GitHub users can discover and star it).

### Observable `{correct required outputs}` & Timing Envelope
- **Success State:** `https://github.com/LuisP1028?tab=achievements` displays `Achievement: Starstruck`, and `https://github.com/users/LuisP1028/achievements/starstruck/detail` attributes the milestone to the qualifying repository (`⭐️ 16 stars`).
- **Indexing Latency Budget:** Typically minutes to 48 hours after reaching the `16`-star threshold.

### Edge Cases & Failure Modes (`{errors}` / Non-Qualifying States)
- **No Cross-Repository Summation:** Stars across different repositories do **not** add together (e.g., `16` repositories with `1` star each equals `0` progress toward the `16`-star threshold).
- **Forks Excluded:** Forked repositories do not qualify.
- **Self-Starring Excluded:** Starring your own repository is not counted toward the `16` distinct stargazers required.
- **Transfer / Org Attribution Risk:** Organization-owned or transferred repositories exhibit inconsistent creator attribution; the repository must originate under your personal account.
- Once an achievement tier is indexed and awarded, subsequent un-stars dropping the repository below the threshold do not normally revoke the already-earned tier.
