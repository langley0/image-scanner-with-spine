#!/usr/bin/env python3
"""CLI entry point for the character image scanner."""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Optional, Sequence, Tuple

import cv2

from scanner import (
    DetectionResult,
    ResumeGuard,
    ScanConfig,
    StateData,
    StateManager,
    UpperBodyDetector,
    append_result,
    iter_image_files,
)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan for character images with visible upper bodies.")
    parser.add_argument("target", type=Path, help="Target directory to scan")
    parser.add_argument("--output", type=Path, default=Path("scan_results.csv"), help="CSV file to append matches")
    parser.add_argument(
        "--state-file",
        type=Path,
        default=Path("scan_state.json"),
        help="Path to resume state file",
    )
    parser.add_argument("--min-width", type=int, default=ScanConfig.min_width)
    parser.add_argument("--min-height", type=int, default=ScanConfig.min_height)
    parser.add_argument("--min-face-area", type=float, default=ScanConfig.min_face_area_ratio)
    parser.add_argument("--min-shoulder-span", type=float, default=ScanConfig.min_shoulder_span_ratio)
    parser.add_argument("--min-torso-height", type=float, default=ScanConfig.min_torso_height_ratio)
    parser.add_argument("--face-confidence", type=float, default=ScanConfig.face_confidence)
    parser.add_argument("--pose-visibility", type=float, default=ScanConfig.pose_visibility)
    parser.add_argument("--reset-state", action="store_true", help="Ignore and remove any existing resume position")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser.parse_args(argv)


def build_config(args: argparse.Namespace) -> ScanConfig:
    return ScanConfig(
        min_width=args.min_width,
        min_height=args.min_height,
        min_face_area_ratio=args.min_face_area,
        min_shoulder_span_ratio=args.min_shoulder_span,
        min_torso_height_ratio=args.min_torso_height,
        face_confidence=args.face_confidence,
        pose_visibility=args.pose_visibility,
    )


def process_image(
    image_path: Path,
    rel_path: str,
    detector: UpperBodyDetector,
    config: ScanConfig,
    state_manager: StateManager,
    resume_guard: ResumeGuard,
    output_path: Path,
) -> Tuple[bool, Optional[DetectionResult]]:
    try:
        stat = image_path.stat()
    except OSError as exc:
        logging.warning("Failed to stat %s: %s", image_path, exc)
        return False, None

    if not resume_guard.should_process(rel_path, stat.st_mtime):
        return False, None

    image = cv2.imread(str(image_path))
    if image is None:
        logging.debug("Skipping non-readable image %s", image_path)
        return True, None

    height, width = image.shape[:2]
    if height < config.min_height or width < config.min_width:
        logging.debug("Image %s too small (%dx%d)", rel_path, width, height)
        state_manager.save(rel_path, stat.st_mtime)
        return True, None

    result = detector.analyze(image)
    state_manager.save(rel_path, stat.st_mtime)

    if result is None:
        return True, None

    append_result(
        output_path,
        header=(
            "relative_path",
            "image_width",
            "image_height",
            "face_score",
            "face_area_ratio",
            "shoulder_span_ratio",
            "torso_height_ratio",
        ),
        row={
            "relative_path": rel_path,
            "image_width": width,
            "image_height": height,
            "face_score": f"{result.face_score:.4f}",
            "face_area_ratio": f"{result.face_area_ratio:.4f}",
            "shoulder_span_ratio": f"{result.shoulder_span_ratio:.4f}",
            "torso_height_ratio": f"{result.torso_height_ratio:.4f}",
        },
    )
    return True, result


def load_state(state_manager: StateManager, reset: bool) -> StateData:
    if reset:
        state_manager.clear()
        return StateData(last_path=None, last_mtime=None)
    return state_manager.load()


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    target: Path = args.target
    if not target.is_dir():
        logging.error("Target directory %s does not exist or is not a directory", target)
        return 1

    config = build_config(args)
    state_manager = StateManager(args.state_file)
    state = load_state(state_manager, args.reset_state)
    resume_guard = ResumeGuard(state)

    detector = UpperBodyDetector(config)
    total_processed = 0
    total_matches = 0

    try:
        for image_path in iter_image_files(target):
            rel_path = os.path.relpath(image_path, start=target)
            processed, result = process_image(
                image_path=image_path,
                rel_path=rel_path,
                detector=detector,
                config=config,
                state_manager=state_manager,
                resume_guard=resume_guard,
                output_path=args.output,
            )
            if not processed:
                continue
            total_processed += 1
            if result is not None:
                total_matches += 1
    finally:
        detector.close()

    if total_matches:
        logging.info(
            "Completed: %d images processed, %d matches appended to %s",
            total_processed,
            total_matches,
            args.output,
        )
    else:
        logging.info("Completed: %d images processed, no matches detected", total_processed)

    state_manager.clear()
    return 0


if __name__ == "__main__":
    sys.exit(main())
