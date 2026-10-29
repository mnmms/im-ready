// Per-frame gaze and posture features from MediaPipe Face + Pose Landmarker, and the per-answer summary (vision v1 draft).
// F10-2 can lift features() and summarize() as they are; the thresholds come from analyze.py on recorded sessions.

const DEG = 180 / Math.PI;

function blend(cats, name) {
  return cats.find(c => c.categoryName === name)?.score ?? 0;
}

/**
 * One frame's numbers. face / pose are the Landmarker results for this frame, w / h the video size in pixels.
 * Angles are degrees. Head angles come from the face transformation matrix (column-major 4x4).
 * Signs depend on MediaPipe's camera frame, so analysis only uses absolute values.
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
  }
  const lm = pose?.landmarks?.[0];
  if (lm && lm[11] && lm[12] && Math.min(lm[11].visibility ?? 1, lm[12].visibility ?? 1) > 0.5) {
    const ls = { x: lm[11].x * w, y: lm[11].y * h }, rs = { x: lm[12].x * w, y: lm[12].y * h };
    const sw = Math.hypot(ls.x - rs.x, ls.y - rs.y);
    if (sw > 1) {
      f.pose = true;
      // shoulder line angle against horizontal, folded to [-90, 90]
      let tilt = Math.atan2(ls.y - rs.y, ls.x - rs.x) * DEG;
      if (tilt > 90) tilt -= 180;
      if (tilt < -90) tilt += 180;
      f.tilt = +tilt.toFixed(2);
      // shoulder midpoint in shoulder widths, so distance from the camera does not change the scale
      f.mid_x = +(((ls.x + rs.x) / 2) / sw).toFixed(4);
      f.mid_y = +(((ls.y + rs.y) / 2) / sw).toFixed(4);
    }
  }
  return f;
}

/** Whether a frame counts as looking away, with thresholds t = { yaw, pitch, eye } (degrees, degrees, score). */
export function isAway(f, t) {
  if (!f.face) return true;   // face out of frame counts as away
  return Math.abs(f.yaw) > t.yaw || Math.abs(f.pitch - (t.pitch0 ?? 0)) > t.pitch ||
    Math.max(f.eye_l, f.eye_r, f.eye_u, f.eye_d) > t.eye;
}

function std(xs) {
  if (xs.length < 2) return 0;
  const mean = xs.reduce((s, x) => s + x, 0) / xs.length;
  return Math.sqrt(xs.reduce((s, x) => s + (x - mean) ** 2, 0) / xs.length);
}

/**
 * Summary of one answer from its frames [{t (ms), ...features}]. t = thresholds:
 * { yaw, pitch, pitch0, eye, away_min_ms }. away_count counts away runs that last at least away_min_ms.
 * Returns null when the camera saw nothing.
 */
export function summarize(frames, t) {
  if (!frames.length) return null;
  const faced = frames.filter(f => f.face);
  let away = 0, runStart = null;
  for (const f of frames) {
    if (isAway(f, t)) { if (runStart === null) runStart = f.t; }
    else {
      if (runStart !== null && f.t - runStart >= t.away_min_ms) away++;
      runStart = null;
    }
  }
  const last = frames[frames.length - 1];
  if (runStart !== null && last.t - runStart >= t.away_min_ms) away++;
  const front = frames.filter(f => !isAway(f, t)).length;
  const posed = frames.filter(f => f.pose);
  const tilts = posed.map(f => Math.abs(f.tilt)).sort((a, b) => a - b);
  return {
    gaze: { front_ratio: +(front / frames.length).toFixed(2), away_count: away },
    posture: posed.length ? {
      shoulder_tilt_deg: +tilts[Math.floor(tilts.length / 2)].toFixed(1),   // median
      sway: +std(posed.map(f => f.mid_x)).toFixed(3),
    } : null,
    face_ratio: +(faced.length / frames.length).toFixed(2),
    seconds: +((last.t - frames[0].t) / 1000).toFixed(1),
    module: "vision-v1",
  };
}
