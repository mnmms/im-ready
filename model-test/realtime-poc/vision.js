// Shared webcam analysis: gaze direction + head movement via MediaPipe Face Landmarker (runs in the browser).
import { FaceLandmarker, FilesetResolver } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs";

const GAZE_THRESHOLD = 0.35;   // eyeLook* blendshape score above this counts as "looking away"
const MOVE_WINDOW_MS = 1000;   // live head-movement value is summed over this window

function score(blend, name) {
  return blend.categories.find(c => c.categoryName === name)?.score ?? 0;
}

/**
 * Starts the camera and the per-frame analysis loop.
 * onFrame(live) is called for every analysed frame with the current values for display.
 * Returns { reset(), summary() }: call reset() when an answer starts and summary() when it ends.
 */
export async function startVision(video, canvas, onFrame) {
  const ctx = canvas.getContext("2d");
  const fileset = await FilesetResolver.forVisionTasks("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm");
  const landmarker = await FaceLandmarker.createFromOptions(fileset, {
    baseOptions: {
      modelAssetPath: "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
      delegate: "GPU",
    },
    runningMode: "VIDEO",
    numFaces: 1,
    outputFaceBlendshapes: true,
  });
  // Browser Web API for the camera: getUserMedia
  video.srcObject = await navigator.mediaDevices.getUserMedia({ video: { width: 480, height: 360 } });
  await video.play();

  let lastVideoTime = -1, prevNose = null, moves = [], inferMsAvg = 0;
  // Accumulators for one answer (between reset() and summary()).
  let seg = newSegment();
  function newSegment() { return { start: performance.now(), frames: 0, faceFrames: 0, centerFrames: 0, moveTotal: 0 }; }

  function analyse(lm, blend) {
    // Blendshape names are from the subject's point of view. Looking to the subject's left =
    // left eye turns Out, right eye turns In.
    const left  = (score(blend, "eyeLookOutLeft")  + score(blend, "eyeLookInRight")) / 2;
    const right = (score(blend, "eyeLookInLeft")   + score(blend, "eyeLookOutRight")) / 2;
    const up    = (score(blend, "eyeLookUpLeft")   + score(blend, "eyeLookUpRight")) / 2;
    const down  = (score(blend, "eyeLookDownLeft") + score(blend, "eyeLookDownRight")) / 2;
    const away = [left > GAZE_THRESHOLD && "왼쪽", right > GAZE_THRESHOLD && "오른쪽",
                  up > GAZE_THRESHOLD && "위", down > GAZE_THRESHOLD && "아래"].filter(Boolean);

    // Head movement: distance the nose tip (landmark 1) moved since the previous frame (normalized units).
    const nose = lm[1], now = performance.now();
    const d = prevNose ? Math.hypot(nose.x - prevNose.x, nose.y - prevNose.y) : 0;
    prevNose = { x: nose.x, y: nose.y };
    moves.push({ t: now, d });
    moves = moves.filter(m => now - m.t < MOVE_WINDOW_MS);

    seg.faceFrames++; seg.moveTotal += d;
    if (!away.length) seg.centerFrames++;

    ctx.fillStyle = "lime";   // iris landmarks 468-477
    for (let i = 468; i < 478; i++) {
      ctx.beginPath(); ctx.arc(lm[i].x * canvas.width, lm[i].y * canvas.height, 2, 0, 6.3); ctx.fill();
    }
    return {
      face: true, away,
      scores: [left, right, up, down],
      moveSum: moves.reduce((s, m) => s + m.d, 0),
    };
  }

  function loop() {
    if (video.currentTime !== lastVideoTime) {
      lastVideoTime = video.currentTime;
      const t0 = performance.now();
      const res = landmarker.detectForVideo(video, t0);
      inferMsAvg = inferMsAvg * 0.9 + (performance.now() - t0) * 0.1;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      seg.frames++;
      const lm = res.faceLandmarks[0], blend = res.faceBlendshapes[0];
      const live = lm && blend ? analyse(lm, blend) : { face: false };
      onFrame({ ...live, inferMs: inferMsAvg });
    }
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);

  return {
    reset() { seg = newSegment(); prevNose = null; },
    summary() {
      const sec = (performance.now() - seg.start) / 1000;
      return {
        seconds: +sec.toFixed(1),
        face_detected_pct: seg.frames ? Math.round(seg.faceFrames / seg.frames * 100) : 0,
        eye_contact_pct: seg.faceFrames ? Math.round(seg.centerFrames / seg.faceFrames * 100) : 0,
        head_move_per_sec: sec > 0 ? +(seg.moveTotal / sec).toFixed(3) : 0,
      };
    },
  };
}
