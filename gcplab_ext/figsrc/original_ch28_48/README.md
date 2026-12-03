# Recovered figure sources for original Chapters 28–48

The Matplotlib scripts that drew the figures for original Chapters 28–48, recovered from the `figures-chNN.zip` releases in the Books folder (05-release) on 1 December 2026. `MANIFEST.json` records the source ZIP, member path, SHA-256 and size of each file.

- They are **archival**. Every figure they produced is already in the book. 45 images in the older ZIPs are not byte-identical to the book's images, but each one has a near-identical counterpart there (mean squared pixel difference ≤ 0.0006 at 48×32 greyscale). They are earlier renders and were not merged.
- `common.py` writes to an absolute path (`/workspace/book/figures`). Change `savefig` in `common.py` before re-running.
- `ch40_mapping.json` and `ch47_loop.json` are the data inputs for those chapters' figures.
- The scripts use synthetic or already-published values only. They contain no credentials.
