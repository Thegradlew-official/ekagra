import numpy as np
import pytest

from ekagra import MIN_FS_HZ, MIN_WINDOW_S, SimulatedEEG, band_powers, focus_score, relative_band_powers
from ekagra.cli import main
from ekagra.filters import bandpass, clean, notch

FS = 250.0


def sine(freq: float, seconds: float = 4.0, amp: float = 10.0) -> np.ndarray:
    t = np.arange(int(seconds * FS)) / FS
    return amp * np.sin(2 * np.pi * freq * t)


def test_alpha_sine_lands_in_alpha_band():
    p = relative_band_powers(sine(10.0), FS)
    assert max(p, key=p.get) == "alpha"
    assert p["alpha"] > 0.9


def test_beta_sine_lands_in_beta_band():
    p = band_powers(sine(20.0), FS)
    assert max(p, key=p.get) == "beta"


def test_bandpass_removes_dc_and_high_freq():
    x = sine(10.0) + 100.0 + sine(100.0)
    y = bandpass(x, FS, 1, 40)
    assert abs(np.mean(y)) < 1.0
    p = band_powers(y, FS, {"alpha": (8, 13), "high": (90, 110)})
    assert p["high"] < 0.01 * p["alpha"]


def test_bandpass_rejects_cutoff_above_nyquist():
    with pytest.raises(ValueError):
        bandpass(sine(10.0), FS, 1, 200)


@pytest.mark.parametrize(
    ("fs", "low", "high", "match"),
    [
        (FS, 0.0, 40.0, "0 < low < high"),
        (FS, -1.0, 40.0, "0 < low < high"),
        (FS, 30.0, 10.0, "0 < low < high"),
        (FS, 10.0, 10.0, "0 < low < high"),
        (0.0, 1.0, 40.0, "sampling rate must be positive"),
        (-FS, 1.0, 40.0, "sampling rate must be positive"),
    ],
)
def test_bandpass_rejects_bad_cutoffs_or_fs_with_clear_error(fs, low, high, match):
    with pytest.raises(ValueError, match=match):
        bandpass(sine(10.0), fs, low, high)


def test_bandpass_rejects_signal_too_short_for_padding():
    with pytest.raises(ValueError, match=r"needs more than 27 samples .* got 20"):
        bandpass(sine(10.0)[:20], FS, 1, 40)
    assert bandpass(sine(10.0)[:28], FS, 1, 40).shape == (28,)


@pytest.mark.parametrize("freq", [0.0, -50.0, FS / 2, 200.0])
def test_notch_rejects_frequency_outside_zero_to_nyquist(freq):
    # FS / 2 used to "succeed" and filter at Nyquist; the others raised scipy errors.
    with pytest.raises(ValueError, match="between 0 and Nyquist"):
        notch(sine(10.0), FS, freq)


def test_notch_rejects_signal_too_short_and_bad_fs():
    with pytest.raises(ValueError, match=r"50 Hz notch needs more than 9 samples"):
        notch(sine(10.0)[:5], FS)
    with pytest.raises(ValueError, match="sampling rate must be positive"):
        notch(sine(10.0), 0.0)


def test_notch_still_removes_mains_from_list_input():
    hum = list(sine(10.0) + sine(50.0, amp=20.0))
    y = notch(hum, FS, 50.0)
    p = band_powers(y, FS, {"alpha": (8, 13), "mains": (48, 52)})
    assert p["mains"] < 0.01 * p["alpha"]


def test_clean_removes_mains():
    y = clean(sine(10.0) + sine(50.0, amp=20.0), FS, mains_hz=50.0)
    p = band_powers(y, FS, {"alpha": (8, 13), "mains": (48, 52)})
    assert p["mains"] < 0.05 * p["alpha"]


def test_focused_scores_higher_than_relaxed():
    focused = focus_score(SimulatedEEG(FS, "focused", seed=1).read(4), FS)
    relaxed = focus_score(SimulatedEEG(FS, "relaxed", seed=1).read(4), FS)
    assert focused.focus > relaxed.focus
    assert relaxed.relax > focused.relax
    assert 0 <= focused.focus <= 100 and 0 <= relaxed.relax <= 100


def test_simulator_rejects_unknown_state():
    with pytest.raises(ValueError):
        SimulatedEEG(state="sleepy")


def test_cli_demo_runs(capsys):
    assert main(["demo", "--count", "2"]) == 0
    out = capsys.readouterr().out
    assert out.count("focus") == 2


def test_cli_demo_writes_csv(tmp_path):
    import csv

    from ekagra.cli import CSV_FIELDS

    out = tmp_path / "session.csv"
    assert main(["demo", "--count", "3", "--window", "2", "--csv", str(out)]) == 0
    with out.open(newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == CSV_FIELDS
        rows = list(reader)
    assert [int(r["window"]) for r in rows] == [0, 1, 2]
    assert [float(r["t_start_s"]) for r in rows] == [0.0, 2.0, 4.0]
    for r in rows:
        assert 0 <= float(r["focus"]) <= 100
        assert 0 <= float(r["relax"]) <= 100
        assert float(r["beta"]) > 0


@pytest.mark.parametrize("seconds", [0.0, 0.05, 0.5, 0.99])
def test_focus_score_rejects_windows_too_short_to_resolve_bands(seconds):
    x = SimulatedEEG(FS, seed=1).read(seconds)
    with pytest.raises(ValueError, match="at least 1 s"):
        focus_score(x, FS)


def test_focus_score_accepts_minimum_window_and_resolves_delta():
    s = focus_score(SimulatedEEG(FS, seed=1).read(MIN_WINDOW_S), FS)
    assert s.bands["delta"] > 0
    assert 0 <= s.focus <= 100


def test_focus_score_rejects_non_positive_fs():
    with pytest.raises(ValueError, match="sampling rate"):
        focus_score(sine(10.0), 0)


@pytest.mark.parametrize("fs", [4.0, 26.0, 40.0, MIN_FS_HZ - 1])
def test_focus_score_rejects_fs_too_low_for_beta(fs):
    # Below MIN_FS_HZ the beta band is cut off, so a focused signal would score
    # as relaxed (or scipy would fail with a cryptic filter error at very low fs).
    x = SimulatedEEG(fs, "focused", seed=1).read(4.0)
    with pytest.raises(ValueError, match=f"at least {MIN_FS_HZ:g} Hz"):
        focus_score(x, fs)


def test_focus_score_at_min_fs_still_reads_focused():
    assert MIN_FS_HZ == 60.0
    x = SimulatedEEG(MIN_FS_HZ, "focused", seed=1).read(4.0)
    s = focus_score(x, MIN_FS_HZ)
    assert s.focus > 70 and s.relax < 30


@pytest.mark.parametrize("args", [["--window", "0.1"], ["--window", "0"], ["--fs", "0"], ["--fs", "40"]])
def test_cli_rejects_bad_window_or_fs(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["demo", "--count", "1", *args])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--window" in err or "--fs" in err
    assert "Traceback" not in err


def test_clean_with_mains_zero_skips_notch_but_still_bandpasses():
    hum = sine(50.0)
    # With the notch, 50 Hz hum is removed; with mains_hz=0 only the 40 Hz
    # low-pass acts on it, so some hum leaks through - but no crash.
    notched = clean(hum, FS, mains_hz=50.0)
    unnotched = clean(hum, FS, mains_hz=0.0)
    assert np.std(unnotched[250:-250]) > np.std(notched[250:-250])
    # Alpha passes untouched either way.
    alpha = sine(10.0)
    np.testing.assert_allclose(clean(alpha, FS, 0.0)[250:-250], alpha[250:-250], atol=0.5)


def test_clean_rejects_negative_mains():
    with pytest.raises(ValueError, match="mains frequency"):
        clean(sine(10.0), FS, mains_hz=-50.0)


def test_cli_demo_accepts_mains_zero(capsys):
    assert main(["demo", "--count", "1", "--mains", "0"]) == 0
    assert "focus" in capsys.readouterr().out


def test_cli_rejects_negative_mains(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["demo", "--count", "1", "--mains", "-60"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--mains" in err
    assert "Traceback" not in err


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_focus_score_rejects_non_finite_samples(bad):
    x = SimulatedEEG(FS, seed=1).read(2.0)
    x[[10, 300]] = bad
    with pytest.raises(ValueError, match="2 non-finite sample"):
        focus_score(x, FS)


@pytest.mark.parametrize("shape", [(-1, 1), (1, -1)])
def test_single_channel_column_or_row_scores_like_1d(shape):
    x = SimulatedEEG(FS, state="relaxed", seed=3).read(2.0)
    flat = focus_score(x, FS)
    reshaped = focus_score(x.reshape(shape), FS)
    assert reshaped == flat
    assert band_powers(x.reshape(shape), FS) == band_powers(x, FS)


@pytest.mark.parametrize("shape", [(2, 500), (500, 2), (1, 1, 500)])
def test_multi_channel_input_is_rejected_with_clear_error(shape):
    x = np.zeros(shape)
    with pytest.raises(ValueError, match="expected one EEG channel"):
        focus_score(x, FS)
    with pytest.raises(ValueError, match="expected one EEG channel"):
        band_powers(x, FS)


@pytest.mark.parametrize("level", [0.0, 2048.0, -1.5e6])
def test_focus_score_rejects_flat_window_instead_of_scoring_zero(level):
    from ekagra import FlatSignalError

    with pytest.raises(FlatSignalError, match="flat"):
        focus_score(np.full(int(2 * FS), level), FS)


def test_focus_score_still_scores_quiet_but_real_signal():
    x = 0.5 * np.random.default_rng(0).standard_normal(int(2 * FS))  # ~0.5 uV noise
    s = focus_score(x, FS)
    assert 0 <= s.focus <= 100


def test_cli_reports_flat_window_and_keeps_going(tmp_path, capsys):
    import csv

    from ekagra.cli import _run

    sim = SimulatedEEG(FS, "focused", seed=1)

    class DropoutSource:
        def __init__(self):
            self.n = 0

        def read(self, seconds):
            self.n += 1
            x = sim.read(seconds)
            return np.full_like(x, 4095.0) if self.n == 2 else x

    out = tmp_path / "s.csv"
    with out.open("w", newline="") as f:
        _run(DropoutSource(), FS, 2.0, 3, 50.0, f)
    lines = capsys.readouterr().out.splitlines()
    assert lines[1].startswith("no signal")
    assert lines[0].startswith("focus") and lines[2].startswith("focus")
    with out.open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["t_start_s"] for r in rows] == ["0.0", "2.0", "4.0"]
    assert rows[1]["focus"] == "" and rows[1]["beta"] == ""
    assert float(rows[2]["focus"]) > 0


@pytest.mark.parametrize("fs", [0.0, -250.0, float("nan")])
def test_band_powers_rejects_non_positive_fs(fs):
    with pytest.raises(ValueError, match="sampling rate must be positive"):
        band_powers(sine(10.0), fs)


@pytest.mark.parametrize("n", [0, 1])
def test_band_powers_rejects_fewer_than_two_samples(n):
    with pytest.raises(ValueError, match="at least 2 samples"):
        band_powers(np.ones(n), FS)


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_band_powers_rejects_non_finite_samples(bad):
    x = sine(10.0)
    x[5] = bad
    with pytest.raises(ValueError, match="non-finite"):
        band_powers(x, FS)
    with pytest.raises(ValueError, match="non-finite"):
        relative_band_powers(x, FS)


def test_band_powers_rejects_window_too_short_for_delta_instead_of_reading_zero():
    # 50 samples at 250 Hz -> 5 Hz bins, so the 1-4 Hz delta band has none.
    with pytest.raises(ValueError, match="'delta'.*no frequency bins"):
        band_powers(sine(10.0)[:50], FS)


def test_band_powers_rejects_band_above_nyquist():
    with pytest.raises(ValueError, match="'ultra'.*Nyquist is 125"):
        band_powers(sine(10.0), FS, {"alpha": (8, 13), "ultra": (130, 150)})


def test_band_powers_short_window_with_enough_resolution_still_works():
    # 100 samples at 250 Hz -> 2.5 Hz bins: every classic band still gets a bin.
    p = band_powers(sine(10.0)[:100], FS)
    assert max(p, key=p.get) == "alpha"


@pytest.mark.parametrize(
    ("cmd", "args", "option"),
    [
        (["demo"], ["--window", "nan"], "--window"),
        (["demo"], ["--fs", "inf"], "--fs"),
        (["demo"], ["--fs", "nan"], "--fs"),
        (["demo"], ["--mains", "nan"], "--mains"),
        (["demo"], ["--count", "0"], "--count"),
        (["demo"], ["--count", "-1"], "--count"),
        (["demo"], ["--count", "1.5"], "--count"),
        (["live", "--port", "COM_UNUSED"], ["--max-silence", "-1"], "--max-silence"),
        (["live", "--port", "COM_UNUSED"], ["--max-silence", "nan"], "--max-silence"),
        (["live", "--port", "COM_UNUSED"], ["--baud", "0"], "--baud"),
        (["live", "--port", "COM_UNUSED"], ["--baud", "-9600"], "--baud"),
        (["calibrate", "--port", "COM_UNUSED", "--out", "x.json"], ["--baud", "fast"], "--baud"),
    ],
)
def test_cli_rejects_non_finite_or_out_of_range_numbers(cmd, args, option, capsys):
    # These used to end in a traceback (nan/inf window or fs), run with no notch
    # (nan mains), do nothing (count <= 0) or time out instantly (negative silence).
    with pytest.raises(SystemExit) as exc:
        main([*cmd, *args])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert option in err
    assert "Traceback" not in err


def test_cli_live_still_accepts_max_silence_zero(capsys):
    # 0 keeps meaning "wait forever"; it must get past validation to the port step.
    rc = main(["live", "--port", "/dev/does-not-exist-ekagra", "--max-silence", "0", "--count", "1"])
    assert rc == 1
    assert "--max-silence" not in capsys.readouterr().err


def test_cli_demo_ctrl_c_stops_quietly_and_keeps_finished_csv_rows(tmp_path, monkeypatch, capsys):
    import ekagra.cli as cli

    real_run_score = cli.focus_score
    calls = {"n": 0}

    def score_then_interrupt(*a, **k):
        calls["n"] += 1
        if calls["n"] == 3:
            raise KeyboardInterrupt
        return real_run_score(*a, **k)

    monkeypatch.setattr(cli, "focus_score", score_then_interrupt)
    out = tmp_path / "demo.csv"
    assert main(["demo", "--count", "10", "--csv", str(out)]) == 0
    assert "Traceback" not in capsys.readouterr().err
    rows = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 3  # header + the two windows scored before Ctrl+C
