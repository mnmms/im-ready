"""Answer audio (F2-4): decode the uploaded webm for the audio voice metrics (F3-3).

whisper reads the webm as it is, but Praat (volume, tone, tremor) only reads uncompressed sound, so the caller does:

    samples, rate = decode_audio(webm)
    compute_metrics(words, parselmouth.Sound(samples, sampling_frequency=rate))

PyAV bundles ffmpeg in its wheel, so no system ffmpeg is needed on the server (ARCHITECTURE 5번 "STT → 지표 모듈").
"""
import io

import av
import numpy as np

from app.errors import ApiError


def decode_audio(audio: bytes) -> tuple[np.ndarray, int]:
    """Mono float32 samples in -1..1 (the range Praat uses when it reads a WAV file) and their sample rate."""
    try:
        with av.open(io.BytesIO(audio)) as container:
            stream = container.streams.audio[0]
            resampler = av.AudioResampler(format="flt", layout="mono")   # keeps the source sample rate
            frames = [f for frame in container.decode(stream) for f in resampler.resample(frame)]
            frames += resampler.resample(None)   # flush
    except (av.error.FFmpegError, IndexError) as e:   # IndexError: a container with no audio stream
        raise ApiError(400, "INVALID_AUDIO", "녹음 파일을 읽을 수 없습니다.") from e
    if not frames:
        raise ApiError(400, "INVALID_AUDIO", "녹음 파일에 소리가 없습니다.")
    return np.concatenate([f.to_ndarray().ravel() for f in frames]), frames[0].sample_rate
