# Functional Specification 031: Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract in `platodoom films`

**Document ID:** `functional_specification_031`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio UI, `{Custom Clip Builder}`, Draft Clip Cards, Single-Clip Re-Roll, Ref2VA Prompt-Drafting LLM Node, Thin 6-Section Structural Assembly Wrapper, and Episode Manifest Validation / Publishing)  
**Builds On:** [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture & Input Conditioning) and FS-030 Manual Per-Image-Chip Visual Retention Controls  
**Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`  
**Authoritative Primary-Source References (Quoted Verbatim in §2):**
- `MiniMaxAI/MiniMax-H3` — `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (Full-Reference Mode Rewrite Output Format Guide: §2.4 `<Audio N>`, §5.1, §5.4 `Speakers, Audio Sources, and Dialogue`, §6 `overall_soundscape` / `non_diegetic_music`, §7 Complete Multi-Speaker Example)
- `MiniMaxAI/MiniMax-H3` — `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` (§4.4 `Speakers, Dialogue, and Singing`, §4.6 `overall_soundscape`)

---

## 1. Executive Summary, Domain Terminology & Scope Boundaries

### 1.1 Business & Operator Objective
Channels such as `knightcore` are intentionally configured with a **channel-wide default** of **Dialogue OFF (`non_verbal_only`)** so default episodes remain non-verbal physical comedy. However, operators frequently need **specific individual clips** inside a silent-by-default channel to contain real spoken dialogue—**without** changing the channel's saved default to Dialogue ON and **without** being forced to upload an `<Audio>` voice sample file.

When an operator enables dialogue for a specific clip (whether rendering a 1-clip episode or stitching together a multi-clip episode that mixes silent clips and talking clips):
1. The operator MUST be able to toggle **Dialogue ON / OFF per clip** directly inside `{Custom Clip Builder}` (and inspect/override per-clip dialogue on draft clip cards and during Single-Clip Re-Roll) while leaving the channel's saved `dialogue_mode` untouched.
2. Mixed episodes (e.g., Clip #1 silent `non_verbal_only` + Clip #2 talking `dialogue_allowed` with `0` voice references + Clip #3 talking `dialogue_allowed` with `<Audio 1>` voice reference) MUST compile, validate, publish to `{GCS Single Source of Truth}`, queue to `{FIFO Batch Notebook}`, and launch on `{Direct Studio Notebook}` cleanly—strictly enforcing zero dialogue on silent clips while permitting valid MiniMax-H3 dialogue on talking clips.
3. The Ref2VA prompt-drafting LLM node and thin 6-section structural wrapper MUST deterministically enforce **MiniMax-H3's exact official dialogue syntax** (verbatim contract in §2), eliminating silent-mime fallbacks caused by non-verbal channel guide text (such as `knightcore`'s *"with zero spoken dialogue required"*) when a clip explicitly enables dialogue.

### 1.2 Explicit Domain Vocabulary (Eliminating Ambiguity)
- **Channel Default (`dialogue_mode` on channel settings):** The saved default for a channel (`"non_verbal_only"` or `"dialogue_allowed"`, stored in `channel.json` and local channel preferences). `knightcore` remains `"non_verbal_only"` by default.
- **Clip (`clip_index: 1..24`):** One single ~2.3s–5.0s (`56`/`73`/`90`/`107`/`124` frames @ 24 fps) MiniMax-H3 video generation unit with its own prompt, visual references, optional voice references, and effective clip-level `dialogue_mode`.
- **Episode (`episode.json`):** The ordered collection of `1..24` clips stitched sequentially into one final video (which may consist of `1` clip by itself or multiple clips stitched back-to-back, including mixed silent and talking clips).

### 1.3 Empirical Root Causes Resolved by This Specification
Direct audit of the live `platodoom films` pipeline against the official MiniMax-H3 guides confirmed four root gaps:
1. **No Per-Clip Dialogue Control:** `{Custom Clip Builder}` currently derives `dialogue_mode` solely from whether a `<Voice>` audio reference is attached or from the channel-wide default; there is no per-clip Dialogue ON/OFF control for text-only spoken dialogue (zero `<Audio>` files).
2. **Episode-Level All-or-Nothing Validation Conflict:** Episode manifest validation currently checks a single episode-level `dialogue_mode` against every clip. When a channel defaults to `"non_verbal_only"`, any clip containing `<d>...</d>` dialogue without an attached `<Audio>` voice file is rejected with `SPOKEN_WORDS_EXCEEDED` (HTTP 400)—and conversely, flipping the whole episode to `"dialogue_allowed"` drops the silent-clip enforcement guard on sibling silent clips.
3. **Incomplete Official MiniMax-H3 Dialogue Rules in the Prompt Writer:** When Dialogue is enabled *without* an attached `<Audio>` voice file, the LLM receives only a single generic sentence (`Use <d>[Language] ...</d> tags cleanly when characters speak`). It omits MiniMax-H3's required official syntax for voice-reference-free speech: sequential speaker IDs `(S1)`, `(S2)` attached to `<Subject N> (Sx)`, compound IDs `(S1,S2)` for simultaneous speech, first-appearance voice descriptions (age, gender, pitch, timbre, speaking rate, accent) placed outside `<d>`, explicit off-screen voiceover phrasing (`says in an off-screen voiceover`) paired with closed-lips rules, post-speech mouth-closure cues, `<scenetrans>` / `<cutoff>` continuity markers, and clip-duration pacing.
4. **Contradictory Non-Verbal Channel Guide Conditioning:** Channels configured for silent comedy—specifically `knightcore` (`"Jump straight into active physical motion and visual comedy with zero spoken dialogue required"`)—feed that non-verbal directive straight into the LLM even when dialogue is enabled for a clip, nudging the LLM to convert spoken situations (`"discussing..."`) into silent lip-mouthing and mime.

### 1.4 Strict Scope Boundaries & Prohibitions (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This specification strictly defines desired `{functionality}`, exact verbatim external model syntax contracts, state transitions, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal function/class designs, regex recipes, and step-by-step coding diffs.
- **Single-Stage LLM Compilation Preserved:** Strictly `1` LLM call per single-clip compile, episode compile, or single-clip re-roll. Zero added writer/critic hops.
- **Zero Colab Notebook Changes Required (Empirically Verified):** Audit of `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, and `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` confirms zero `dialogue_mode` branching in notebook code—all three notebooks forward each clip's compiled 6-section `prompt` directly into MiniMax-H3. Preserve all notebooks untouched unless an empirical regression proves otherwise.
- **Preserved Subsystems (Zero Regression):** Channel-default `"non_verbal_only"` behavior on `knightcore`, attached `<Audio 1..3>` voice-cloning rules (`<= 15.0s` total duration cap), FS-028 visual style presets / Base Zero-LoRA routing / `Styles` references, FS-030 manual per-image retention mode controls, Verbatim mode (`<= 10 ms/clip`), Character Swap, `{Public TikTok-Style Website}`, `{GCS Single Source of Truth}`, and all 3 compiler backends (`agy-local`, warm `qwen3.8-27b`, `gemini`).

---

## 2. Authoritative Verbatim MiniMax-H3 Official Dialogue Specification

> **IMPORTANT:** The excerpts below are copied **VERBATIM** from `MiniMaxAI/MiniMax-H3`'s official primary-source documentation (`docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` and `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`). The prompt-drafting LLM system/user instructions, structural wrapper normalization, and technical validators MUST conform strictly to these verbatim specifications.

### 2.1 Verbatim Excerpt — `MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`

#### Top-Level Language Rule
> Write all six rewrite sections in English. Preserve the original language only for dialogue and lyrics inside `<d>` and for text visibly present in the scene.

#### Section 2.4 — `<Audio N>` Speaker-ID Correspondence
> When an `<Audio N>` explicitly corresponds to a target speaker, reuse that speaker's global ID in the definition: write `<Subject N> (Sx)` when the speaker maps to a defined subject, or use a stable voice description followed by `(Sx)` otherwise. The ID comes from the target video's global speaker order and is not independently assigned or renumbered in the audio definition. See Section 5.4 for the speaker-numbering rules:
>
> ```text
> <Audio 1> is the voice-timbre reference for <Subject 1> (S1).
> ```

#### Section 5.1 — Core Shot & Dialogue Markers
> - Give vocal sources stable `(S1)`, `(S2)`, and subsequent IDs. Write dialogue and lyrics as `<d>[Language] ...</d>`.
> - Use `<scenetrans>`, `<cutoff>`, and the corresponding continuity descriptions for dialogue crossing a cut, speech truncated by the video ending, and continuous audio across shots.

#### Section 5.4 — `Speakers, Audio Sources, and Dialogue` (Complete Verbatim)
> The basic speaker-ID and `<d>` formats follow T2VA. When a referenced subject physically speaks, retain both the visual reference label and the speaker ID:
>
> ```text
> <Subject 2> (S1) turns toward the woman and says, <d>[English] Last summer, I went to my grandfather's house. He talked about you.</d>
> ```
>
> `<Subject N>` identifies the referenced subject, while `(Sx)` identifies the actual speaker. When the subject speaks, write `<Subject N> (Sx)`. If the same subject speaks off-screen, keep the same form and mark it as `off-screen`. When the speaker does not correspond to a defined subject, use a stable voice description followed by `(Sx)`.
>
> When verbal content is only a cue within a directly reused BGM or complete soundtrack, and no person, character, narrator, or other independent vocal source physically produces it, use `<Audio N>` as the audible source and do not invent an additional `(Sx)`. If a concrete person, character, narrator, or other independent vocal source produces the voice, assign and reuse `(Sx)` for that source:
>
> ```text
> When <Audio 1> reaches the phrase <d>[English] I'm lonely lonely lonely lonely lonely I'm lonely</d>, <Subject 1> performs the corresponding hand gesture without becoming a separate speaker source.
> ```
>
> When dialogue, narration, or lyrics from reference audio are directly reused, or when the input prompt explicitly requests their reperformance, preserve the exact source words and original language inside `<d>`. Write `[unclear]` for unintelligible spans instead of guessing or paraphrasing them. Standardize punctuation to the basic written marks needed to express the sentence, such as `,`, `.`, `?`, and `!`; remove repeated tildes, emoji, bullets, and repeated or decorative punctuation. End complete statements, questions, and exclamations with `.`, `?`, or `!` respectively before `</d>`.
>
> When only timbre, rhythm, emotion, or delivery is referenced, do not carry the original dialogue from the reference audio into the target video.
>
> Assign `(Sx)` once according to the order of actual vocal events in the target video. Reuse the corresponding ID at every actual vocal event in `detailed_description`; an `<Audio N>` definition bound to a target speaker in `subject_definitions` also reuses the same `(Sx)` but never assigns a new one independently. Do not write `(Sx)` in `retention_analysis`. Verbal cues that exist only within a directly reused BGM or complete soundtrack use `<Audio N>`; voices physically produced by a concrete person, character, narrator, or other independent vocal source use `(Sx)`.

#### Section 6 — `overall_soundscape` Dialogue Separation Rule (Verbatim)
> `overall_soundscape` summarizes ambience and physical sounds across the full video. Dialogue, singing, and sound events synchronized to a particular shot remain in `detailed_description`:
> ...
> Write complete dialogue and lyrics only inside `<d>` in `detailed_description`; do not repeat them in these two sections.

#### Section 7 — Official Complete Ref2VA Example (Showing Both `<Audio 1>` Speaker `S1` AND Voice-Reference-Free Speaker `S2` Verbatim)
> ```text
> subject_definitions:
> <Subject 1> is the coffee-shop environment in <Picture 1>, featuring an exposed brick wall, an orange tufted sofa with patterned pillows, a neon sign, and a wooden coffee table.
> <Subject 2> is the fluffy white Samoyed in <Picture 2>, <Picture 3>, and <Picture 4>, with thick white fur, pointed ears, a dark nose, and a curved tail.
> <Subject 3> is the young blonde woman in <Video 1>, with long blonde hair and a light-pink button-down shirt with rolled-up sleeves.
> <Subject 4> is the young man in <Video 2>, with short wavy brown hair and a dark-grey hoodie with drawstrings.
> <Audio 1> is the voice-timbre reference for <Subject 3> (S1), containing a spoken English vocal layer.
>
> summary:
> [reference generation + audio reference] The target video shows <Subject 3> eating a cookie in <Subject 1>. <Subject 4> enters with <Subject 2>, which lunges toward the cookie. The three-shot exchange uses <Audio 1> as the voice-timbre reference for <Subject 3> and ends with a canned audience laugh.
>
> retention_analysis:
> <Subject 1> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table are retained.
> <Subject 2> (appears in [Shot 1], [Shot 2]): fully_preserved - the Samoyed's thick white fur, pointed ears, dark nose, and curved tail are retained.
> <Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the blonde woman's identity, long hair, and light-pink shirt are retained.
> <Subject 4> (appears in [Shot 1], [Shot 2]): fully_preserved - the young man's short wavy brown hair and dark-grey hoodie are retained.
> <Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 3> without copying the original signal.
>
> detailed_description:
> The target video uses a realistic multi-camera sitcom style with warm indoor lighting.
> [Shot 1] A medium shot establishes <Subject 1>, the coffee shop with its exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table. <Subject 3> (S1), the young woman with long blonde hair and a light-pink button-down shirt with rolled-up sleeves, sits on the sofa holding a chocolate-chip cookie. From the left, <Subject 4>, the young man with short wavy brown hair and a dark-grey hoodie with drawstrings, enters holding the leash of <Subject 2>, the thick-furred white Samoyed with pointed ears, a dark nose, and a curved tail. The dog lunges toward the cookie and pulls the leash taut. <Subject 3> (S1) jerks her hand back and, using the clear youthful voice timbre referenced from <Audio 1>, exclaims with light annoyance, <d>[English] Hey! Watch your dog!</d> She closes her lips and guards the cookie while <Subject 4> pulls the dog back.
> [Shot 2] At 00:03.000, the shot cuts to a close-up of <Subject 4> (S2), the young man in the dark-grey hoodie from Shot 1, sitting beside <Subject 3> on the sofa and holding <Subject 2> securely in his arms. <Subject 4> (S2) says in a casual young male voice with a playful tone and an easy conversational pace, <d>[English] He just likes cookies more than me.</d> He closes his mouth into an apologetic smile and strokes the dog's thick white fur.
> [Shot 3] At 00:05.000, the shot cuts to a close-up of <Subject 3> (S1), the blonde woman in the light-pink shirt from Shot 1. Her annoyance softens as she looks toward the Samoyed. <Subject 3> (S1) replies in the same clear youthful voice referenced from <Audio 1> with an amused cadence, <d>[English] Well, he has good taste at least.</d> She smiles and raises the cookie in a small toast-like gesture. A classic canned audience laugh begins immediately after the line and continues through the final frame.
>
> overall_soundscape:
> Soft indoor coffee-shop room tone continues throughout the scene.
>
> non_diegetic_music:
> N/A
> ```

### 2.2 Verbatim Excerpt — `MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`

#### Section 4.4 — `Speakers, Dialogue, and Singing` (Complete Verbatim)
> Subjects who speak, sing, or produce an off-screen human voice use stable IDs such as `(S1)` and `(S2)`. When multiple already-numbered speakers speak or sing together, use a compound ID such as `(S1,S2)`. A speaker keeps the same ID across shots; characters who never vocalize receive no speaker ID.
>
> When a speaker first appears, provide enough information from the visual and audio context to establish a stable identity, such as character type, age, gender, whether the person is on-screen, pitch, timbre, speaking rate, or accent. Place the speaker's identifying phrase, ID, action, and delivery outside `<d>`. Inside `<d>`, include only the language tag and the actual user-provided spoken content. Preserve every original word and punctuation mark verbatim; do not translate or rewrite them.
>
> ```text
> The young woman with a quiet, breathy voice (S1) says: <d>[English] I get off at the next station.</d>
> The two children (S1,S2) shout together, <d>[English] Wait for us!</d>
> ```
>
> For voiceover, use the exact phrase `says in an off-screen voiceover`. Immediately after every voiceover `<d>` block, state that the corresponding on-screen character's lips remain closed:
>
> ```text
> The man (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> while his lips remain completely closed.
> ```
>
> When the same line of dialogue or lyrics crosses a cut, use `<scenetrans>` at the connecting points in both parts and explicitly state that the audio continues across the cut. Use `<cutoff>` when speech is truncated by the end of the video. Continuity may be expressed with `continues seamlessly across the cut`, `continues uninterrupted into the next shot`, `carries over from the previous shot`, or `remains audible across the transition`.

#### Section 4.6 — `overall_soundscape` (Complete Verbatim)
> Use 1–4 English sentences in one continuous paragraph to summarize the ambient sound, physical action sounds, and non-verbal human sounds across the full video, such as wind, rain, traffic, footsteps, fabric movement, impacts, breathing, laughter, or panting. Dialogue, singing, and diegetic music already belong in the multimodal description and should not be repeated here. Use `N/A` only when the user explicitly requests complete silence throughout the video.

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Per-Clip Dialogue Mode Precedence & State Model
Every Ref2VA clip resolves a single deterministic effective `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`) according to the following strict precedence:
1. **Attached `<Audio 1..3>` Voice References (Highest Precedence — Automatic ON):** If a clip has `>= 1` attached voice reference, its effective `dialogue_mode` is unconditionally `"dialogue_allowed"` (auto-enabled without overwriting the channel's saved default).
2. **Explicit Per-Clip Override:** If the operator explicitly enabled or disabled dialogue for that individual clip (`clip.dialogue_mode` set to `"dialogue_allowed"` or `"non_verbal_only"`), honor that clip's explicit choice regardless of the channel's saved default.
3. **Episode / Channel Default Inheritance (Fallback):** When neither voice references nor a per-clip override is specified, inherit the episode's `dialogue_mode` (or the active channel's saved `dialogue_mode` default—`"non_verbal_only"` on `knightcore`).

### 3.2 `{Custom Clip Builder}` Per-Clip Dialogue UX
1. **Per-Clip Dialogue Control:**
   - Inside `{Custom Clip Builder}` (alongside Frames, Camera, and Verbatim controls), expose a clear, compact **Dialogue** toggle (e.g., `Dialogue ON` checkbox/switch) governing **only the clip currently being authored**.
   - **Default State:** Initializes cleanly to the active channel's saved `dialogue_mode` (OFF on `knightcore`; ON on channels whose saved default is `dialogue_allowed`).
   - **Auto-Enable on Voice Attachment:** Attaching `>= 1` `<Voice>` reference to the pending clip visually indicates Dialogue is automatically ON (`Auto via Voice`) and prevents disabling dialogue while a voice clip remains attached; removing all `<Voice>` references restores the operator's toggle state cleanly.
   - **Zero Cross-Clip Carry-Over:** After **Compile & Add Clip** succeeds and resets the composer for the next independent clip, the per-clip Dialogue toggle resets cleanly back to the active channel's saved default (so enabling Dialogue on Clip #2 does NOT silently force Clip #3 to be a talking clip unless the operator checks it again).
   - **Channel Default Preserved:** Toggling per-clip Dialogue MUST NEVER mutate the channel's saved `dialogue_mode` in `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json`.
   - **Zero Reset on Channel Refreshes:** Uploading a Set/Asset/Voice or switching tabs before compiling Clip #1 MUST NOT wipe an operator-toggled per-clip Dialogue setting.

### 3.3 Draft Clip Cards, Technical Guards & Single-Clip Re-Roll Parity
1. **Per-Clip Persistence in `episode.json`:**
   - Every compiled clip object persists its resolved `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`), alongside `spoken_dialogue`, `spoken_word_count`, and `voice_references`.
   - Legacy pre-FS-031 clips lacking a `dialogue_mode` field remain 100% valid and inherit `dialogue_allowed` if they have `voice_references`, otherwise the parent episode's `dialogue_mode`.
2. **Draft Clip Card Visibility & Re-Roll Override:**
   - Each compiled clip card in the episode draft visibly displays its clip-level dialogue state (e.g., `Dialogue ON`, `Dialogue ON (Voice)`, or `Dialogue OFF`) and lets the operator toggle that clip's `dialogue_mode` prior to clicking **Re-Roll Clip** (locked ON while the clip has attached `<Audio>` voice references).
   - **Re-Roll Continuity:** Re-rolling a single clip transmits and honors that clip's own `dialogue_mode` (defaulting to the clip's persisted `dialogue_mode`, or the operator's updated toggle on that clip card), while preserving every sibling clip byte-for-byte untouched.
   - **Per-Clip Technical Guard Evaluation:** Each clip card's guard chips evaluate dialogue compliance strictly against **that clip's** effective `dialogue_mode` (so a talking Clip #2 on `knightcore` shows green/healthy when its clip `dialogue_mode` is `"dialogue_allowed"`, while a silent Clip #1 still flags red if `<d>` tags are manually typed into it while its clip `dialogue_mode` is `"non_verbal_only"`).
3. **Mixed-Clip Episode Validation & Publishing:**
   - Episode manifest validation (`validate_episode_manifest`) MUST validate each clip against **that clip's own effective `dialogue_mode`** (`"dialogue_allowed"` if clip has voice refs or `clip.dialogue_mode == "dialogue_allowed"`, else `"non_verbal_only"` if `clip.dialogue_mode == "non_verbal_only"`, else episode `dialogue_mode`).
   - An episode containing Clip #1 (`non_verbal_only`, `0` spoken words) and Clip #2 (`dialogue_allowed`, valid `<d>[English] ...</d>` lines, `0` voice refs) MUST pass validation, publish to GCS, enqueue to the FIFO Batch Queue, and launch on `{Direct Studio Notebook}` with zero `SPOKEN_WORDS_EXCEEDED` errors.
   - Episode-level `dialogue_mode` in `episode.json` MUST accurately summarize whether the episode contains any dialogue-enabled clips (`"dialogue_allowed"` if any clip has `dialogue_allowed` or voice refs, else `"non_verbal_only"`), while each individual clip retains its own `dialogue_mode` so silent clips remain strictly protected against stray `<d>` tags.
   - The Approve / Publish summary bar MUST reflect mixed episodes truthfully (e.g., `Dialogue: Mixed (1/2 clips ON)` when some clips talk and others are silent, rather than misleadingly claiming `Dialogue OFF`).

### 3.4 Deterministic Prompt-Writer Conditioning & Official MiniMax-H3 Dialogue Authoring
Across **all 3 compiler entrypoints** (`{Custom Clip Builder}` single-clip compile, Episode/Montage compile, and Single-Clip Re-Roll) and **all 3 LLM backends** (`agy-local`, warm `qwen3.8-27b`, `gemini`):

1. **Contradiction-Free Channel Aesthetics Conditioning (Source-Level Fix):**
   - When a clip's effective `dialogue_mode` is `"dialogue_allowed"` (whether via per-clip toggle, channel default, or attached voice references), the input conditioning layer MUST neutralize or supersede non-verbal / zero-dialogue clauses inside channel `aesthetics.md` / `aesthetic_vibe` (such as `knightcore`'s *"with zero spoken dialogue required"*) with an explicit active dialogue directive—without altering non-dialogue motion, vibe, or sound DNA and without mutating the channel's saved `aesthetics.md` on disk/GCS.
   - When a clip's effective `dialogue_mode` is `"non_verbal_only"`, `aesthetics.md` dialogue guidance passes through untouched.
2. **Complete Official MiniMax-H3 Dialogue Instructions for the LLM Prompt Writer:**
   - Whenever a clip has `dialogue_mode == "dialogue_allowed"` (with **or** without attached `<Audio 1..M>` voice references), the prompt-drafting LLM MUST be instructed with MiniMax-H3's exact official dialogue contract from §2:
     - **Speaker IDs:** Assign sequential global speaker IDs `(S1)`, `(S2)`, `(S3)` strictly in order of actual vocal events, only to characters/voices that actually speak (never assign `(Sx)` to non-speaking characters; never write `(Sx)` inside `retention_analysis:`). Use compound `(S1,S2)` when numbered speakers speak simultaneously.
     - **Referenced Subject Format:** When a referenced visual subject speaks, always keep both labels: `<Subject N> (Sx)` (and mark `off-screen` if that subject speaks off-screen).
     - **Voice-Reference-Free Speech (`0` `<Audio>` clips, OR a secondary speaking character without an `<Audio>` clip in a voice-attached scene):** On that speaker's first vocal appearance, describe their vocal identity right outside `<d>` (character type/age/gender, pitch/timbre, tone, speaking rate, or accent—matching Official Section 7 `[Shot 2]` and Base Section 4.4).
     - **Voice-Reference-Bound Speech (`>= 1` `<Audio j>` clip):** Bind `<Audio j>` to `<Subject N> (Sx)` (or narrator `(Sx)`) in `subject_definitions:` using the target video's global speaker order; include `+ audio reference` in `summary:`; mark `<Audio j>: reference - ...` in `retention_analysis:`; cite `<Audio j>` in `detailed_description:` when that bound speaker talks.
     - **`<d>[Language] ...</d>` Content Hygiene:** Inside `<d>...</d>`, place **only** the language bracket (e.g., `[English]`) and the exact spoken words ending in `.`, `?`, or `!` before `</d>` (preserve explicit user-supplied lines verbatim; standardize decorative punctuation/emoji/repeated tildes; place speaker ID, delivery, and physical actions strictly outside `<d>`).
     - **Lip-Sync & Voiceover Hygiene:** After on-screen speech finishes, include a brief natural closure cue (e.g., closing lips/mouth before silent beats) where helpful; for off-screen voiceovers, use the exact official phrase `says in an off-screen voiceover:` followed immediately after `</d>` by stating that the on-screen character's lips remain closed.
     - **Shot-Cut & Duration Pacing:** Use `<scenetrans>` + continuity phrasing only if a line crosses a cut, `<cutoff>` if speech is cut off by the clip ending, and pace total spoken words realistically for the clip's frame duration (roughly `<= 12–18` words / 1–2 crisp lines for `124f` `5.0s`, proportionally tighter for `56f`–`90f`, while never rejecting valid creative length via brittle word-count blacklists).
     - **Section Isolation:** Write spoken dialogue exclusively inside `<d>...</d>` in `detailed_description:`; NEVER duplicate spoken lines or `<d>` tags inside `overall_soundscape:` or `non_diegetic_music:`.
3. **Deterministic Thin Structural Assembly & Technical Validation:**
   - **For `dialogue_allowed` clips:**
     - Deterministically ensure every `<d>...</d>` block has clean terminal punctuation (`.`, `?`, `!`, or `…`) immediately before `</d>` and strips stray decorative whitespace.
     - Deterministically strip any stray `(Sx)` tokens from `retention_analysis:` and strip any accidental `<d>...</d>` tags leaked into `overall_soundscape:`.
     - Deterministically populate `spoken_dialogue` (extracted verbatim from `<d>...</d>` blocks) and accurate `spoken_word_count`.
     - Validate strict technical invariants (fail fast with actionable `{errors}` — never silent corruption):
       - Zero unclosed/mismatched `<d>` or `</d>` tags,
       - Every `<d>...</d>` block begins with a valid bracketed language tag (`[English]`, `[Spanish]`, etc.),
       - Zero `<d>` tags in `overall_soundscape:` or `non_diegetic_music:`,
       - Zero `(Sx)` speaker IDs in `retention_analysis:`,
       - Zero out-of-range `<Audio N>` references (when `0` voice references are attached, `<Audio N>` tokens MUST be absent and `summary:` MUST use `[reference generation]`, NOT `[reference generation + audio reference]`).
     - **Zero Creative-Prose Rejection Hacks:** Do NOT reject valid dialogue clips with arbitrary word-count limits or content blacklists; technical checks cover syntax/tag integrity only.
   - **For `non_verbal_only` clips (`0` voice refs):**
     - Deterministically reject or strip forbidden `<d>...</d>` tags and enforce `spoken_word_count == 0`, preserving 100% parity with existing silent-clip guards.
   - **Verbatim Mode (`verbatim=True`, `0` LLM calls):**
     - When Verbatim mode is combined with per-clip `dialogue_mode == "dialogue_allowed"`, preserve the operator's literal `<Subject N> (S1) ... <d>[English] ...</d>` text cleanly inside `[Shot 1]`, normalize terminal punctuation inside `<d>...</d>`, extract `spoken_dialogue` / `spoken_word_count`, and pass validation cleanly in `<= 10 ms`.
     - When Verbatim mode is combined with `dialogue_mode == "non_verbal_only"` and `0` voice refs, if the operator's verbatim text contains `<d>...</d>`, fail fast clearly (HTTP 400 `SPOKEN_WORDS_EXCEEDED` instructing the operator to check Dialogue ON for the clip) rather than silently deleting the user's handwritten dialogue!

---

## 4. Operational & Performance Budgets

| Budget Dimension | Mandatory Operational Constraint |
|---|---|
| **Cold Boot & Hot Startup Overhead** | `<= 500 ms` CLI/server cold boot; zero added heavy dependencies or eager imports. |
| **LLM Compilation Call Count** | Strictly **`1`** LLM call per single-clip compile, episode compile, or single-clip re-roll (zero extra dialogue-rewrite or critic LLM hops). |
| **Verbatim Assembly Latency** | **`<= 10 ms/clip`** (`0` LLM calls, `0` network calls) for both `dialogue_allowed` and `non_verbal_only` clips. |
| **GCS Network Overhead** | **`0`** additional GCS RPCs on channel load, clip compile, or episode publish (`dialogue_mode` persists inline inside existing clip entries of `episode.json`). |
| **Channel Default Isolation** | **`0`** mutations to `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json` when toggling per-clip dialogue. |
| **Legacy Manifest Compatibility** | **`100%`** backward compatibility with all existing pre-FS-031 `episode.json` files lacking per-clip `dialogue_mode`. |
| **Colab Rendering Compatibility** | **`0`** regressions across `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`) and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`). |
| **Studio Frontend JS Integrity** | **`0`** JavaScript syntax errors (`node --check`) and **`0`** uncaught browser page errors during full E2E flows. |

---

## 5. Edge Cases & Failure Modes

1. **Silent Channel + Single Talking Clip (Primary Operator Case — `knightcore`, 0 Voice Refs):**
   - Channel default stays `non_verbal_only`. Operator checks per-clip `Dialogue ON`, compiles Clip #1 (`"discussing how to up their protein intake..."`), and publishes the 1-clip episode.
   - Outcome: LLM outputs `<Subject 1> (S1)` and `<Subject 2> (S2)` with voice descriptions outside `<d>` and `<d>[English] ...</d>` lines inside `detailed_description:`, zero `<Audio N>` tokens, `[reference generation]` (no `+ audio reference`) on `summary:`, zero `<d>` in `overall_soundscape:`, zero `(Sx)` in `retention_analysis:`, and episode publishes cleanly (HTTP 200).
2. **Mixed Multi-Clip Episode (Clip #1 Silent + Clip #2 Talking Without Voice File + Clip #3 Talking With `<Audio 1>`):**
   - Clip #1 (`non_verbal_only`) enforces `0` `<d>` tags; Clip #2 (`dialogue_allowed`, `0` voices) validates valid text-only `<d>` dialogue with zero `<Audio N>`; Clip #3 (`dialogue_allowed`, `<Audio 1>`) validates `<Audio 1>` bijection + `[reference generation + audio reference]` + `<Audio 1>: reference - ...`.
   - Publishing, batch queueing, and Colab launch succeed cleanly; reordering or deleting clips preserves each clip's `dialogue_mode` intact.
3. **Mixed Dialogue Speakers Inside One Clip (1 Speaker With `<Audio 1>` + 1 Speaker Without Voice File):**
   - Matches Official Section 7 (`[Shot 1]`–`[Shot 3]`): `<Subject 1> (S1)` cites `<Audio 1>`, while `<Subject 2> (S2)` speaks using a text voice description without inventing `<Audio 2>`. Validator accepts both speakers cleanly.
4. **Silent Clip Accidentally Containing `<d>` Tags Inside a Mixed Episode:**
   - Even though Clip #2 in the same episode has `dialogue_allowed`, if Clip #1 has `clip.dialogue_mode == "non_verbal_only"` and `0` voice refs and someone manually edits `<d>[English] Hi.</d>` into Clip #1's prompt, validation MUST reject Clip #1 specifically (`HTTP 400 SPOKEN_WORDS_EXCEEDED`, identifying Clip #1) rather than silently allowing it.
5. **Malformed `<d>` Syntax Returned by LLM or Typed in Verbatim / Draft Textarea:**
   - Unclosed `<d>` tag, empty `<d></d>`, or missing `[Language]` bracket (e.g., `<d>Hello world.</d>` instead of `<d>[English] Hello world.</d>`): MUST fail fast with a concrete, actionable validation `{errors}` code/message (`INVALID_DIALOGUE_SYNTAX`) naming the offending clip and required `<d>[Language] ...</d>` format.
6. **Per-Clip Dialogue Toggle Reset After Adding Clip:**
   - On `knightcore` (`non_verbal_only` default), operator checks `Dialogue ON` for Clip #1 and clicks **Compile & Add Clip #1**. Composer resets for Clip #2 with `Dialogue` back to OFF (matching `knightcore`'s default).
7. **Voice Reference Attached Then Detached Before Compile:**
   - Attaching a `<Voice>` chip locks Dialogue ON (`Auto via Voice`). Detaching all `<Voice>` chips unlocks the toggle and restores the operator's prior checkbox state cleanly.
8. **Combining Stylized Visual Style (FS-028, e.g., `Low-Poly PS2 3D CG`) + Per-Clip Dialogue ON + Manual Retention Controls (FS-030):**
   - All three features compose cleanly on the same clip: Base Zero-LoRA (`r34l1sm` OFF), PS2 low-poly `style_opening` above `[Shot 1]`, locked per-image visual retention markers (zero `(Sx)` in `retention_analysis:`), AND official MiniMax-H3 `<Subject N> (Sx) ... <d>[English] ...</d>` dialogue inside `detailed_description:`.
9. **Invalid `dialogue_mode` Input via API:**
   - Any unrecognized per-clip or request `dialogue_mode` string (e.g., `"talk"`, `true`, `123`) MUST fail fast with HTTP 400 (`INVALID_DIALOGUE_MODE`) listing valid values (`non_verbal_only`, `dialogue_allowed`)—never silently coerced.
10. **Non-English Dialogue Language Inside `<d>`:**
    - Preserves original spoken language verbatim inside `<d>[Spanish] ... </d>`, `<d>[Japanese] ... </d>`, etc., while keeping all six section headers, descriptions, and framing in English per Official §1.

---

## 6. Measurable `{correct required outputs}` (Verification Contract)

Implementation is `{sufficient}` ONLY when all of the following are objectively verified against live runtime behavior (unit + live HTTP `FilmsLocalServer` + real headless browser E2E + JS V8 syntax):

1. **Per-Clip UI & Isolation:**
   - `{Custom Clip Builder}` displays a per-clip Dialogue control initialized to the active channel's default (`OFF` on `knightcore`, `ON` on `dialogue_allowed` channels), auto-locked `ON` when voice refs are attached, preserved across asset uploads/tab switches before compile, reset to channel default after adding a clip, and producing `0` mutations to saved channel settings.
2. **Verbatim Official MiniMax-H3 Compliance in Compiled Prompts:**
   - Compiling a `knightcore` clip with per-clip `Dialogue ON` and `0` voice refs across `agy-local`, warm `qwen3.8-27b`, and `gemini`:
     - LLM input omits/overrides `knightcore`'s silent-only nudge and includes the complete official speaker-ID, voice-description, `<d>[Language] ...</d>`, lip-closure, voiceover, and soundscape-separation rules from §2.
     - Compiled output contains `[reference generation]` (without `+ audio reference`), valid `<Subject N> (Sx)` speaker tags with voice description outside `<d>`, properly punctuated `<d>[Language] ...</d>` blocks in `detailed_description:`, `0` `<d>` tags in `overall_soundscape:` / `non_diegetic_music:`, `0` `(Sx)` tags in `retention_analysis:`, `0` invented `<Audio N>` tokens, and accurate non-zero `spoken_dialogue` / `spoken_word_count`.
3. **Mixed-Clip Episode Lifecycle:**
   - A 2- or 3-clip `knightcore` episode mixing silent (`non_verbal_only`) and talking (`dialogue_allowed`, `0` voices and/or `<Audio 1>`) clips compiles, passes `validate_episode_manifest`, displays accurate per-clip guard chips and `Mixed` Approve-bar status, supports Re-Roll with per-clip dialogue toggle preservation/override, and publishes to GCS (HTTP 200) cleanly—while still rejecting `<d>` tags injected into a `non_verbal_only` sibling clip with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
4. **Fail-Fast Validation & Verbatim Parity:**
   - Invalid `dialogue_mode` returns HTTP 400 (`INVALID_DIALOGUE_MODE`); malformed/unclosed `<d>` or missing `[Language]` returns HTTP 400 (`INVALID_DIALOGUE_SYNTAX`); Verbatim talking clip compiles in `<= 10 ms` preserving `<d>[Language] ...</d>` verbatim; Verbatim silent clip containing `<d>` fails fast with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
5. **Zero Regression & Real-Browser Verification:**
   - All existing `FS-028`, `FS-030`, and Batch UI suites pass `100%`, `node --check` passes on rendered Studio JS, and real headless browser E2E confirms creating a mixed silent + talking `knightcore` episode (combined with `Low-Poly PS2 3D CG` stylization) completes with `0` uncaught page errors.
