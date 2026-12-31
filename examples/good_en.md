Data comes from three sources and enters the same field schema, so it is directly comparable.

Feature construction has four steps. Dedupe first, then fill gaps, encode categories, and normalize. Each step writes its output to disk with a separate timestamp, so any step can be replayed from scratch.

Evaluation runs two arms and reports three metrics for each arm; the reproduction script and the raw logs ship together with the appendix.