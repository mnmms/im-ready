import io

import av
import numpy as np
import pytest

from app.audio import decode_audio
from app.errors import ApiError


def webm_tone(seconds=1.0, amp=0.5, rate=48000, stereo=False):
    """A sine tone encoded as webm/opus in memory, like a browser MediaRecorder upload."""
    t = np.arange(int(seconds * rate)) / rate
    wave = (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    buf = io.BytesIO()
    with av.open(buf, "w", format="webm") as out:
        stream = out.add_stream("libopus", rate=rate, layout="stereo" if stereo else "mono")
        frame = av.AudioFrame.from_ndarray(np.tile(wave, (2, 1)) if stereo else wave[None, :],
                                           format="fltp", layout="stereo" if stereo else "mono")
        frame.sample_rate = rate
        for packet in [*stream.encode(frame), *stream.encode(None)]:
            out.mux(packet)
    return buf.getvalue()


@pytest.mark.parametrize("stereo", [False, True])
def test_decodes_webm_to_mono_float_samples_in_the_wav_range(stereo):
    samples, rate = decode_audio(webm_tone(seconds=1.0, amp=0.5, stereo=stereo))
    assert rate == 48000 and samples.ndim == 1 and samples.dtype == np.float32
    assert samples.size == pytest.approx(48000, rel=0.05)
    assert 0.4 < np.abs(samples).max() <= 1.0   # opus is lossy, so the 0.5 peak comes back only roughly


@pytest.mark.parametrize("data", [b"not audio at all", b"%PDF-1.4"])
def test_unreadable_upload_is_invalid_audio(data):
    with pytest.raises(ApiError) as e:
        decode_audio(data)
    assert (e.value.status_code, e.value.code) == (400, "INVALID_AUDIO")
