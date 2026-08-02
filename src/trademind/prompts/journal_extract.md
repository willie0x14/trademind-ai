# Journal extraction prompt contract

Extract only facts supported by the source journal. Return validated JSON with:

- asset
- direction
- entry/exit timestamps and prices when explicit
- strategy
- setup_tags
- mistake_tags
- result_r when explicit or safely computable from explicit values
- thesis
- review
- evidence_spans for every inferred label

Never invent missing values. Use null and add an extraction warning when uncertain.
