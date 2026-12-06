"""CLI runner for benchmarking FaceClock presence & attention on recorded clips."""

from __future__ import annotations

import argparse
from pathlib import Path

from faceclock.detectors.benchmark import benchmark_video_file
from faceclock.detectors.presence import DEFAULT_MODEL_PATH, FacePresenceDetector


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark FaceClock detector on recorded study clips.")
    parser.add_argument("clips", nargs="+", type=Path, help="Video files (.mp4/.avi) to evaluate.")
    parser.add_argument(
        "--expect-away",
        action="store_true",
        help="Treat clips as away/distracted instead of active studying.",
    )
    parser.add_argument(
        "--mode",
        choices=["landmarker", "presence_only"],
        default="landmarker",
        help="Detection mode to benchmark.",
    )
    args = parser.parse_args()

    detector = FacePresenceDetector(model_path=DEFAULT_MODEL_PATH, detection_mode=args.mode)
    try:
        for clip in args.clips:
            res = benchmark_video_file(clip, detector, expected_studying=not args.expect_away)
            print(
                f"{res.clip_name}: frames={res.total_frames}, "
                f"false_pause_rate={res.false_pause_rate:.1%}, "
                f"avg_infer={res.avg_inference_ms:.1f}ms ({res.effective_fps:.1f} fps)"
            )
    finally:
        detector.close()


if __name__ == "__main__":
    main()
