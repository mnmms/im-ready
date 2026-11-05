// Per-frame gaze and posture features from MediaPipe Face + Pose Landmarker, and the per-answer summary (vision v2;
// the versions are listed in README 7번).
// F10-2 can lift features(), baseline() and summarize() as they are; the thresholds come from analyze.py on recorded sessions.

const DEG = 180 / Math.PI;
const EYES = ["eye_l", "eye_r", "eye_u", "eye_d"];

function blend(cats, name) {
  return cats.find(c => c.categoryName === name)?.score ?? 0;
}

/**
 * One frame's numbers. face / pose are the Landmarker results for this frame, w / h the video size in pixels.
 * Angles are degrees. Head angles come from the face transformation matrix (column-major 4x4).
 * Signs depend on MediaPipe's camera frame, so judgement only uses distances from the person's own baseline.
 */
export function features(face, pose, w, h) {
  const f = { face: false, pose: false };
  const m = face?.facialTransformationMatrixes?.[0]?.data;
  const cats = face?.faceBlendshapes?.[0]?.categories;
  if (m && cats) {
    const r = (i, j) => m[j * 4 + i];
    f.face = true;
    f.yaw = +(Math.asin(Math.max(-1, Math.min(1, -r(2, 0)))) * DEG).toFixed(2);
    f.pitch = +(Math.atan2(r(2, 1), r(2, 2)) * DEG).toFixed(2);
    f.roll = +(Math.atan2(r(1, 0), r(0, 0)) * DEG).toFixed(2);
    // eye direction scores (0~1), averaged over both eyes; names are from the subject's point of view
    f.eye_l = +((blend(cats, "eyeLookOutLeft") + blend(cats, "eyeLookInRight")) / 2).toFixed(3);
    f.eye_r = +((blend(cats, "eyeLookInLeft") + blend(cats, "eyeLookOutRight")) / 2).toFixed(3);
    f.eye_u = +((blend(cats, "eyeLookUpLeft") + blend(cats, "eyeLookUpRight")) / 2).toFixed(3);
    f.eye_d = +((blend(cats, "eyeLookDownLeft") + blend(cats, "eyeLookDownRight")) / 2).toFixed(3);
    // a closing eyelid also raises eyeLookDown, so blinks are skipped in the eye judgement
    f.blink = +((blend(cats, "eyeBlinkLeft") + blend(cats, "eyeBlinkRight")) / 2).toFixed(3);
  }
  const lm = pose?.landmarks?.[0];
  if (lm && lm[11] && lm[12] && Math.min(lm[11].visibility ?? 1, lm[12].visibility ?? 1) > 0.5) {
    const ls = { x: lm[11].x * w, y: lm[11].y * h }, rs = { x: lm[12].x * w, y: lm[12].y * h };
    if (Math.hypot(ls.x - rs.x, ls.y - rs.y) > 1) {
      f.pose = true;
      // shoulder line angle against horizontal, folded to [-90, 90]
      let tilt = Math.atan2(ls.y - rs.y, ls.x - rs.x) * DEG;
      if (tilt > 90) tilt -= 180;
      if (tilt < -90) tilt += 180;
      f.tilt = +tilt.toFixed(2);
    }
  }
  return f;
}

function median(xs) {
  if (!xs.length) return 0;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}

/**
 * The person's own "facing the screen" values: medians over frames taken while they look at the screen
 * (the calibration segment here, the face-guide step before the interview in the service).
 * Cameras sit at different heights and eye scores lean to one side per person, so judgement is relative to this.
 */
export function baseline(frames) {
  const faced = frames.filter(f => f.face);
  const b = { yaw: median(faced.map(f => f.yaw)), pitch: median(faced.map(f => f.pitch)), roll: median(faced.map(f => f.roll)) };
  for (const k of EYES) b[k] = median(faced.map(f => f[k]));
  return b;
}

/**
 * Whether a frame counts as looking away. A frame is away when the face is missing or any one of
 * head yaw, head pitch, or the eye score moved past its threshold from the baseline.
 * t = { yaw, pitch (degrees), eye (score above baseline), blink (skip eye judgement above this) }.
 */
export function isAway(f, t, b) {
  if (!f.face) return true;   // face out of frame counts as away
  if (Math.abs(f.yaw - b.yaw) > t.yaw || Math.abs(f.pitch - b.pitch) > t.pitch) return true;
  if ((f.blink ?? 0) > t.blink) return false;
  return Math.max(...EYES.map(k => f[k] - b[k])) > t.eye;
}

/**
 * v2: whether a frame's posture is off: shoulder line past t.shoulder degrees, or the head tilted to a shoulder
 * (head roll, 머리 기울기) past t.head_frame degrees. Only frames where the shoulders are seen.
 * The head tilt is from level (0°), not from the baseline: a baseline taken with the head on one side made
 * sitting straight look like facing (11.04). Sitting straight held the head at 0.5~1.3° in the recordings.
 */
export function isTilted(f, t, b) {
  if (Math.abs(f.tilt) > t.shoulder) return true;
  return !!(f.face && Math.abs(f.roll) > t.head_frame);
}

/**
 * Summary of one answer from its frames [{t (ms), ...features}], thresholds t (isAway() and isTilted() plus
 * away_min_ms) and the person's baseline b. away_count counts away runs that last at least away_min_ms.
 * Returns null when the camera saw nothing.
 */
export function summarize(frames, t, b) {
  if (!frames.length) return null;
  const faced = frames.filter(f => f.face);
  let away = 0, runStart = null;
  for (const f of frames) {
    if (isAway(f, t, b)) { if (runStart === null) runStart = f.t; }
    else {
      if (runStart !== null && f.t - runStart >= t.away_min_ms) away++;
      runStart = null;
    }
  }
  const last = frames[frames.length - 1];
  if (runStart !== null && last.t - runStart >= t.away_min_ms) away++;
  const front = frames.filter(f => !isAway(f, t, b)).length;
  const posed = frames.filter(f => f.pose);
  const heads = posed.filter(f => f.face).map(f => Math.abs(f.roll));
  // upper-body sway was measured too (shoulder midpoint spread) but talking and swaying overlapped, so it was dropped
  // v2: the medians alone missed a lean held for part of an answer, so the share of tilted frames is added
  return {
    gaze: { front_ratio: +(front / frames.length).toFixed(2), away_count: away },
    posture: posed.length ? {
      shoulder_tilt_deg: +median(posed.map(f => Math.abs(f.tilt))).toFixed(1),
      head_tilt_deg: heads.length ? +median(heads).toFixed(1) : null,
      tilted_ratio: +(posed.filter(f => isTilted(f, t, b)).length / posed.length).toFixed(2),
    } : null,
    face_ratio: +(faced.length / frames.length).toFixed(2),
    seconds: +((last.t - frames[0].t) / 1000).toFixed(1),
    module: "v2",   // version of our judgement rules and thresholds, not of the MediaPipe models
  };
}
