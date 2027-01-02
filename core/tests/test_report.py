import math

import pytest

from ekagra.cli import main
from ekagra.report import format_summary, summarize_csv

HEADER = "window,t_start_s,focus,relax,engagement_index,delta,theta,alpha,beta,gamma\n"


def write(tmp_path, body: str, header: str = HEADER):
    path = tmp_path / "s.csv"
    path.write_text(header + body, encoding="utf-8")
    return path


def test_summary_counts_flat_windows_and_ignores_them_in_the_stats(tmp_path):
    path = write(
        tmp_path,
        "0,0.0,40,70,1,1,1,1,1,1\n1,2.0,,,,,,,,\n2,4.0,60,30,1,1,1,1,1,1\n3,6.0,80,20,1,1,1,1,1,1\n",
    )
    s = summarize_csv(path)
    assert (s.windows, s.scored, s.no_signal) == (4, 3, 1)
    assert s.duration_s == pytest.approx(8.0)
    assert s.focus_mean == pytest.approx(60.0)
    assert (s.focus_min, s.focus_max) == (40.0, 80.0)
    assert s.relax_mean == pytest.approx(40.0)
    assert s.focus_above == pytest.approx(2 / 3)  # 60 and 80 are >= 50
    assert s.relax_above == pytest.approx(1 / 3)


def test_summary_longest_streak_is_broken_by_low_and_flat_windows(tmp_path):
    rows = [
        "0,0.0,60,10",
        "1,2.0,70,10",
        "2,4.0,40,60",  # focus dips below 50
        "3,6.0,55,60",
        "4,8.0,65,60",
        "5,10.0,75,60",
        "6,12.0,,",  # flat window breaks both runs
        "7,14.0,80,60",
    ]
    s = summarize_csv(write(tmp_path, "".join(r + ",1,1,1,1,1,1\n" for r in rows)))
    assert (s.focus_streak, s.relax_streak) == (3, 4)
    assert s.window_s == pytest.approx(2.0)
    text = format_summary(s)
    assert "longest run 3 windows (6 s)" in text
    assert "longest run 4 windows (8 s)" in text


def test_summary_streak_zero_and_single_window(tmp_path):
    s = summarize_csv(write(tmp_path, "0,0.0,40,70,1,1,1,1,1,1\n"))
    assert (s.focus_streak, s.relax_streak) == (0, 1)
    text = format_summary(s)
    assert "longest run 0 windows" in text
    assert "longest run 1 window\n" in text + "\n"  # no seconds: one window has no measured length


def test_summary_threshold_is_configurable(tmp_path):
    path = write(tmp_path, "0,0.0,40,70,1,1,1,1,1,1\n1,2.0,60,30,1,1,1,1,1,1\n")
    assert summarize_csv(path, threshold=70).focus_above == 0.0
    assert summarize_csv(path, threshold=70).relax_above == 0.5


def test_summary_all_flat_gives_nan_stats_and_a_hint(tmp_path):
    s = summarize_csv(write(tmp_path, "0,0.0,,,,,,,,\n1,2.0,,,,,,,,\n"))
    assert s.scored == 0 and math.isnan(s.focus_mean) and math.isnan(s.focus_above)
    assert "check the electrodes" in format_summary(s)


@pytest.mark.parametrize(
    ("header", "body", "message"),
    [
        (HEADER, "", "no windows"),
        ("a,b\n", "1,2\n", "missing column"),
        (HEADER, "0,0.0,abc,50,1,1,1,1,1,1\n", "line 2"),
    ],
)
def test_summary_rejects_bad_files(tmp_path, header, body, message):
    with pytest.raises(ValueError, match=message):
        summarize_csv(write(tmp_path, body, header))


def test_cli_summary_of_a_demo_session(tmp_path, capsys):
    out = tmp_path / "demo.csv"
    assert main(["demo", "--count", "4", "--csv", str(out)]) == 0
    capsys.readouterr()
    assert main(["summary", str(out)]) == 0
    text = capsys.readouterr().out
    assert "windows   4 (4 scored, 0 no signal)" in text
    assert "duration  8 s" in text
    assert "focus     mean" in text and "relax     mean" in text


def test_cli_summary_missing_or_bad_file_exits_1(tmp_path, capsys):
    assert main(["summary", str(tmp_path / "nope.csv")]) == 1
    assert "cannot read CSV file" in capsys.readouterr().err
    bad = write(tmp_path, "", "a,b\n")
    assert main(["summary", str(bad)]) == 1
    assert "not an ekagra session CSV" in capsys.readouterr().err
