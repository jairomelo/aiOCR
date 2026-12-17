# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "paddleocr[doc-parser]>=3.8.0,<3.9",
#     "paddlepaddle==3.2.1",
# ]
# ///
import argparse
from pathlib import Path
from time import perf_counter


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff"}
MODELS = {
    "v5": ("PaddleOCRv5", ".txt"),
    "vl-1.6": ("PaddleOCR-VL-1.6", ".md"),
}


def find_images(path: Path, ground_truth: Path | None) -> list[Path]:
    if path.is_file():
        images = [path] if path.suffix.lower() in IMAGE_EXTENSIONS else []
    elif path.is_dir():
        images = sorted(
            image for image in path.rglob("*")
            if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
        )
    else:
        raise FileNotFoundError(f"Image path does not exist: {path}")

    if ground_truth is not None:
        if not ground_truth.is_dir():
            raise FileNotFoundError(f"Ground-truth directory does not exist: {ground_truth}")
        pages = {page.stem for page in ground_truth.glob("*.txt")}
        if not pages:
            raise ValueError(f"No ground-truth .txt files found in {ground_truth}")
        images = [image for image in images if image.stem in pages]

    seen: dict[str, Path] = {}
    for image in images:
        if image.stem in seen:
            raise ValueError(
                f"Images have the same output name: {seen[image.stem]} and {image}"
            )
        seen[image.stem] = image
    if not images:
        raise ValueError(f"No matching images found in {path}")
    return images


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcribe images with one local PaddleOCR model at a time."
    )
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument(
        "--images", type=Path, default=Path("images"),
        help="Image file or directory to search recursively (default: images/).",
    )
    parser.add_argument(
        "--ground-truth-only", action="store_true",
        help="Only process images with a matching transcriptions/groundtruth/*.txt file.",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("transcriptions"),
        help="Parent directory for model outputs (default: transcriptions/).",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Replace existing transcriptions instead of skipping them.",
    )
    args = parser.parse_args()

    ground_truth = Path("transcriptions/groundtruth") if args.ground_truth_only else None
    try:
        images = find_images(args.images, ground_truth)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))

    model_name, extension = MODELS[args.model]
    output_dir = args.output_dir / model_name
    pending = []
    for image in images:
        output = output_dir / f"{image.stem}{extension}"
        if output.exists() and not args.overwrite:
            print(f"[SKIP] {image}: {output} already exists", flush=True)
        else:
            pending.append((image, output))
    if not pending:
        print("No images to transcribe.")
        return

    print(f"Loading {model_name}; {len(pending)} image(s) to process.", flush=True)
    if args.model == "v5":
        from paddleocr import PaddleOCR

        pipeline = PaddleOCR(
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_recognition_model_name="PP-OCRv5_mobile_rec",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            device="cpu",
        )
    else:
        from paddleocr import PaddleOCRVL

        pipeline = PaddleOCRVL(pipeline_version="v1.6", device="cpu")

    output_dir.mkdir(parents=True, exist_ok=True)
    for index, (image, output) in enumerate(pending, start=1):
        print(f"[{index}/{len(pending)}] {image}", flush=True)
        start = perf_counter()
        results = pipeline.predict(str(image))
        if len(results) != 1:
            raise RuntimeError(f"Expected one result for {image}, got {len(results)}")
        result = results[0]
        if args.model == "v5":
            text = "".join(f"{line}\n" for line in result["rec_texts"])
        else:
            text = result.markdown["markdown_texts"]
        output.write_text(text, encoding="utf-8")
        print(f"[SAVED] {output} ({perf_counter() - start:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
