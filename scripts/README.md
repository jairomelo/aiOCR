These scripts are intended to run independent models, not to orchestrate a OCR pipeline

## PaddleOCR

Run from the repository root. `uv` installs the script's Python 3.12 dependencies
in an isolated environment; the first run also downloads model files.

```bash
# Only the pages with ground truth, one model per invocation
uv run --python 3.12 scripts/paddle_ocr_vl.py --model v5 --ground-truth-only
uv run --python 3.12 scripts/paddle_ocr_vl.py --model vl-1.6 --ground-truth-only

uv run evaluatemodel.py batch --models PaddleOCRv5 --typeOCR txt
uv run evaluatemodel.py batch --models PaddleOCR-VL-1.6 --typeOCR md
```

By default, the script searches `images/` recursively. Use `--images` to select
a different directory or a single image. It loads the selected model once,
processes images sequentially, and skips existing transcriptions so interrupted
runs can be resumed. Use `--overwrite` to replace them. `--output-dir` changes
the parent output directory.

Mobile OCR writes plain text to `transcriptions/PaddleOCRv5/<image-stem>.txt`;
VL writes Markdown to `transcriptions/PaddleOCR-VL-1.6/<image-stem>.md`. The
evaluator compares these files as-is, so VL Markdown formatting may affect its
WER and CER. Image stems must be unique within the selected inputs.

PaddleOCR-VL 1.6 has the same 0.9B recognizer architecture as 1.8 and may still
be slow or memory-intensive on a CPU. Its first run downloads separate model
files; switching to 1.6 does not guarantee lower memory use.