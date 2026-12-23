# Required Evaluation Metrics Vector

| Metric | Definition / Notes |
| :--- | :--- |
| Precision | `TP / (TP + FP)` on verified findings |
| Recall | `TP / (TP + FN)` across ground-truth vulnerabilities |
| F1-score | Harmonic mean of Precision and Recall |
| False Positive Rate (FPR) | `FP / (FP + TN)` on clean/patched controls |
| Verified Invariant Coverage | `verified_obligations / total_obligations` |
| Cross-File Identification Rate | Recall specifically on defects spanning `>= 2` files |
| Counterexample Validity | `valid_reproducible_witnesses / total_counterexamples` |
| Token Consumption | `(input_tokens, output_tokens, total_tokens)` per task & repo |
| Runtime | Wall-clock seconds per stage and end-to-end |
| Peak Memory | Max RSS (MB) across parsing, graph, and Z3 stages |
| Graph Construction Accuracy | Precision/Recall of resolved edges vs reference ground truth |
| Scalability | Runtime/memory curve across repository LOC & file count buckets |
