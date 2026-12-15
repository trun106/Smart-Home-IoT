# V2.1 assistant error analysis

V2 missed 19 of 41 supplemental prompts. All 19 were false rejections or clarifications with no dispatch. They are diagnostic cases after inspection. The original 169 cases are development regression cases.

| Diagnostic IDs | Primary cause | What the parser did | V2.1 handling |
|---|---|---|---|
| 1, 9, 10, 12 | Incorrect rejection | Rejected courteous wording, Vietnamese particles and dialogue wrappers | Normalizes courteous markers and consumes supported grammatical filler |
| 4, 5 | Unsupported synonym | Missed alternative wording for switching a known fan off | Matches finite bilingual action phrases |
| 6, 7 reference, 8, 14 | Incorrect action or parameter | Numeric-only brightness, mixed color phrases, or omitted RGB action | Matches word-number percentages, known colors and RGB capabilities. Case 7 already passed and serves as a comparison. |
| 15, 16 | Incorrect room resolution | Missed both-room scope | Expands the named device through the registry |
| 19 | Multi-intent parsing | Failed to reorder the query after an explicitly preceding control | Respects before/after and ordered connectors |
| 20, 21 | Conditional instruction | Had no safe local conditional route | Estimates no sensor values and uses a fresh measured value to evaluate a bounded one-shot comparison |
| 22, 23, 25, 26, 27 | Incorrect intent | Missed natural sensor readings and occupancy questions | Matches query phrases and returns the requested available sensor |

The V2 failures contain no observed wrong-device, wrong-room, negation or context actuation. Wrong device, wrong action, wrong parameters, context, negation and misleading read-only wording are separately covered by targeted V2.1 tests and cases. The parser keeps clauses separate and validates all of their capabilities before the first action. Unsupported requests and ambiguity ask for clarification. A failed device step can still follow a successfully acknowledged earlier step, which appears explicitly in the result.

The optional model path sends a compact scoped registry and accepts schema-validated data. An actuation additionally needs a grounded device and action. An explicit condition and RGB parameters must match the input. Available plan, validation and dispatch durations are recorded in the response trace. Semantic uncertainty can still result in clarification. No private model reasoning is requested or logged.

## Evaluation split

- Development regression set `evaluation.jsonl`, 169 cases used in V2.
- Diagnostic set `supplemental.jsonl`, 41 cases inspected in V2.1.
- Frozen candidate evaluation set `final_v21.jsonl`, 60 assistant-authored and explicitly labeled cases committed before implementation at `e5adf78`. It evaluates language categories separately. It is a separate fixed evaluation set from the same project authorship, with no external annotator or real speech recording.

The three splits contain 270 entries. Duplicate labels and case IDs are avoided within each set. The [performance report](benchmark/PERFORMANCE_REPORT.md) gives separate measurements and caveats.

## Frozen candidate failures

After the candidate was committed, the final run showed five safe clarifications. The candidate was left fixed for the published score.

| Case | Primary category | Observed outcome |
|---|---|---|
| v21-009 | Incorrect rejection | A Vietnamese volitional wrapper before a device and action was refused |
| v21-017 | Incorrect room resolution | A typo in the room alias led to clarification |
| v21-037 | Context resolution failure | A Vietnamese pronoun follow-up led to clarification |
| v21-041 | Incorrect parameter | A valid RGB level phrased with a Vietnamese filler was refused |
| v21-044 | Conditional instruction failure | A condition followed by a possessive room-device reference led to clarification |

All five caused zero actuator dispatches. The corpus scores and controlled comparison are in the [performance report](benchmark/PERFORMANCE_REPORT.md).
