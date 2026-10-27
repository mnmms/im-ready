import numpy as np
import parselmouth
import pytest

from app.metrics import METRICS_VERSION, compute_metrics, tone, tremor, volume


def w(word, start, end):
    return {"word": word, "start": start, "end": end}


def test_speech_rate_uses_first_start_to_last_end():
    words = [w("저는", 1.0, 1.4), w("팀", 1.5, 1.8), w("리더였습니다", 1.9, 2.8), w("그리고", 3.0, 4.0)]
    assert compute_metrics(words)["speech_rate_wpm"] == 80   # 4 words / 3 s


def test_pauses_count_only_gaps_over_the_threshold():
    words = [w("가", 0.0, 0.5), w("나", 0.7, 1.0), w("다", 2.0, 2.4), w("라", 3.4, 3.8)]
    assert compute_metrics(words)["pauses"] == {"count": 2, "total_sec": 2.0, "max_sec": 1.0}


def test_filler_words_are_normalized_and_counted():
    words = [w("음...", 0, 0.3), w("저는", 0.4, 0.8), w("어어", 0.9, 1.2), w("음", 1.3, 1.5), w("그", 1.6, 1.7)]
    assert compute_metrics(words)["filler_words"] == {"count": 3, "items": {"음": 2, "어": 1}}


def test_unsorted_input_is_sorted_by_start():
    words = [w("다", 2.0, 2.5), w("가", 0.0, 0.5), w("나", 1.0, 1.5)]
    assert compute_metrics(words)["pauses"]["count"] == 2


def test_empty_or_zero_length_answer_does_not_crash():
    assert compute_metrics([]) == {
        "speech_rate_wpm": None,
        "pauses": {"count": 0, "total_sec": 0, "max_sec": 0.0},
        "filler_words": {"count": 0, "items": {}},
        "volume": None, "tone": None, "tremor": None,
    }
    assert compute_metrics([w("네", 1.0, 1.0)])["speech_rate_wpm"] is None


def test_audio_metrics_are_empty_without_audio_and_version_is_set():
    m = compute_metrics([w("네", 0.0, 0.5)])
    assert m["volume"] is None and m["tone"] is None and m["tremor"] is None
    assert METRICS_VERSION == "v1"


SR = 16000


def voice(f0=150.0, sec=3.0, glide=0.0, jitter=0.0, amp=0.3, fade=0.0, seed=0):
    """Synthetic voiced sound: one random pitch per glottal cycle (jitter), optional pitch glide and fade-out."""
    rng = np.random.default_rng(seed)
    n = int(SR * sec)
    f = np.empty(n)
    i = 0
    while i < n:
        cycle = f0 * (1 + glide * i / n) * (1 + jitter * rng.standard_normal())
        size = int(SR / cycle)
        f[i:i + size] = cycle
        i += size
    phase = 2 * np.pi * np.cumsum(f) / SR
    wave = sum(np.sin(k * phase) / k for k in range(1, 6)) / 3
    gain = amp * (1 - fade * np.arange(n) / n)
    return parselmouth.Sound(gain * wave, sampling_frequency=SR)


def test_volume_is_relative_to_the_answer_and_shows_a_fading_voice():
    steady, fading = volume(voice()), volume(voice(fade=0.8))
    assert abs(steady["trend_db"]) < 1 and all(abs(x) < 1 for x in steady["segments_db"])
    assert fading["trend_db"] < -5
    assert len(fading["segments_db"]) == 5 and fading["segments_db"][0] > 0 > fading["segments_db"][-1]
    assert "mean_db" not in fading


def test_volume_does_not_depend_on_recording_level():
    quiet, loud = volume(voice(amp=0.05, fade=0.5)), volume(voice(amp=0.5, fade=0.5))
    assert quiet["trend_db"] == pytest.approx(loud["trend_db"], abs=0.5)


def test_tone_separates_monotone_from_varied_pitch_and_flags_only_huge_variation():
    assert tone(voice())["f0_std_semitone"] < 0.2
    varied = tone(voice(glide=0.4))
    assert varied["f0_std_semitone"] > 1 and varied["flag"] is None
    assert tone(voice(f0=100, glide=3.5))["flag"] == "high"   # 100 -> 450 Hz swing


def test_tremor_rises_with_cycle_to_cycle_pitch_noise_and_flags_only_large_values():
    steady, shaky = tremor(voice()), tremor(voice(jitter=0.1))
    assert shaky["jitter_pct"] > steady["jitter_pct"] + 1
    assert steady["flag"] is None and shaky["flag"] == "high"


def test_silence_gives_no_audio_metrics():
    silent = parselmouth.Sound(np.zeros(SR), sampling_frequency=SR)
    assert volume(silent) is None and tone(silent) is None


def noisy_answer(noise_amp=0.05):
    """1.5 s of voice followed by 1.5 s of background noise (the noise is loud enough to pass the no-words range rule)."""
    voiced = voice(sec=1.5).values.flatten()
    noise = np.random.default_rng(1).uniform(-noise_amp, noise_amp, voiced.size)
    return parselmouth.Sound(np.concatenate([voiced, noise]), sampling_frequency=SR)


def test_volume_with_words_ignores_noise_outside_the_spoken_part():
    snd, spoken = noisy_answer(), [w("가나다", 0.0, 1.5)]
    assert abs(volume(snd, spoken)["trend_db"]) < 1                         # only the voice counts
    assert volume(snd)["trend_db"] < -5                                      # the noise tail pulls the end down


def test_volume_is_none_for_noise_only_audio_when_no_word_was_recognized():
    noise = parselmouth.Sound(np.random.default_rng(2).uniform(-0.01, 0.01, SR * 3), sampling_frequency=SR)
    assert volume(noise, []) is None
    assert compute_metrics([], audio=noise)["volume"] is None


def test_tremor_does_not_flag_a_calm_jitter_of_about_three_percent():
    # read-aloud recordings had jitter 2.55-3.2%: ordinary speech, not a flag
    calm = tremor(voice(jitter=0.04))
    assert 3 < calm["jitter_pct"] < 3.3 and calm["flag"] is None


def test_compute_metrics_accepts_audio():
    m = compute_metrics([w("네", 0.0, 0.5)], audio=voice())
    assert set(m["volume"]) == {"segments_db", "std_db", "trend_db"}
    assert m["tone"]["f0_median_hz"] == pytest.approx(150, abs=3)
