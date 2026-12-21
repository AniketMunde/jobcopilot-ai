# Local model support

The implementation can load BAAI/bge-small-en-v1.5 and cross-encoder/ms-marco-MiniLM-L-6-v2 on CPU from an existing Hugging Face cache. The application never downloads weights during ranking. The explicit `python -m scripts.download_models` command downloads the configured model names.

Install the optional model requirements as described in README. Those versions capture the original environment and have known advisory debt. Runtime status distinguishes disabled, missing package, load failure and loaded. TF-IDF fallback remains usable without the optional packages or weights.

Cross-encoder scoring is performed for each candidate, not an independently evaluated corpus-wide reranking pipeline. This audit verifies fallback behavior and model-loading arguments with offline tests; real transformer inference, quality and memory usage are unverified.

See [the actual weights and score limitations](SCORING.md) and [the audit evidence](audits/PHASE1_BASELINE.md). Earlier formula/accuracy claims are superseded.
