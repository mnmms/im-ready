"""v2 posture check on the recordings (README 6번 "v2 자세 항목").

Per recording and segment, against the front_still baseline: medians of the shoulder line tilt, the head roll
difference (두부 측방 경사) and the shoulder midpoint shift, and the share of frames isTilted() in features.js calls
tilted (shoulder over 3 deg or head roll over HEAD_FRAME deg).

    uv run python model-labs/vision-baseline/posture_v2.py
"""
import glob
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).parent
SEGMENTS = ["front_still", "front_talk", "look_down", "look_side", "look_up", "eyes_only", "tilt", "sway"]
SHOULDER = 3
HEAD_FRAME = 8


def main() -> None:
    for path in sorted(glob.glob(str(ROOT / "recordings" / "calib-*.json"))):
        frames = json.loads(Path(path).read_text(encoding="utf-8"))["frames"]
        base = [f for f in frames if f.get("label") == "front_still"]
        b_roll = st.median(f["roll"] for f in base if f.get("face"))
        b_mid = st.median(f["mid_x"] for f in base if f.get("pose") and "mid_x" in f)
        print(Path(path).name)
        for s in SEGMENTS:
            seg = [f for f in frames if f.get("label") == s and f.get("pose")]
            if not seg:
                continue
            head = [abs(f["roll"] - b_roll) for f in seg if f.get("face")]
            shift = [abs(f["mid_x"] - b_mid) for f in seg if "mid_x" in f]
            tilted = sum(abs(f["tilt"]) > SHOULDER or (f.get("face") and abs(f["roll"] - b_roll) > HEAD_FRAME) for f in seg)
            print(f"  {s:12} shoulder {st.median(abs(f['tilt']) for f in seg):5.2f}"
                  f" | head {st.median(head) if head else float('nan'):5.2f}"
                  f" | shift {st.median(shift) if shift else float('nan'):5.2f}"
                  f" | tilted {tilted / len(seg):.2f}")


if __name__ == "__main__":
    main()
