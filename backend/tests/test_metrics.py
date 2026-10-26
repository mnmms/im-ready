from app.metrics import METRICS_VERSION, compute_metrics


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


def test_audio_based_metrics_are_left_empty_and_version_is_set():
    m = compute_metrics([w("네", 0.0, 0.5)])
    assert m["volume"] is None and m["tone"] is None and m["tremor"] is None
    assert METRICS_VERSION == "metrics-v1"
