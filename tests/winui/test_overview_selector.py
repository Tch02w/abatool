from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "winui/AbaqusTools.WinUI/Pages/JobOverviewPage.xaml.cs"


def test_overview_poll_does_not_rebind_or_edit_an_open_job_selector():
    source = PAGE.read_text(encoding="utf-8")
    constructor = source.split("public JobOverviewPage()", 1)[1].split("public IWorkbenchExplorerAdapter", 1)[0]
    assert source.count("JobSelector.ItemsSource =") == 1
    assert "JobSelector.ItemsSource = _jobChoices;" in constructor
    assert "JobSelector.DropDownClosed" in constructor
    refresh = source.split("private JobOverviewEntry? RefreshJobChoices()", 1)[1].split("private void OnJobSelectionChanged", 1)[0]
    guard = refresh.index("if (JobSelector.IsDropDownOpen) return selected;")
    assert guard < refresh.index("_jobChoices.RemoveAt(")
    assert guard < refresh.index("_jobChoices.Add(")
    assert guard < refresh.index("JobSelector.SelectedItem =")


def test_unchanged_overview_still_checks_elapsed_time_and_live_output_files():
    source = PAGE.read_text(encoding="utf-8")
    assert "previousOverview: poll ? _runtime : null" in source
    assert "previousOverview: poll ? _remoteJobs : null" in source
    assert "ReferenceEquals(local, _runtime) && ReferenceEquals(remote, _remoteJobs)" in source
    assert "ReferenceEquals(_currentEntry, EntryForChoice())" in source
    live = source.split("private void RefreshLiveFields()", 1)[1].split("private void ReadSelectedLog", 1)[0]
    for required in ("SetOutputButtons(item)", "UpdateStaView()", "FormatElapsed(run)", "FormatElapsed(remote)"):
        assert required in live


def test_long_progress_has_a_single_line_and_full_tooltip():
    markup = PAGE.with_suffix("").read_text(encoding="utf-8")
    card = markup.split('x:Name="ProgressSummaryText"', 1)[1].split('/>', 1)[0]
    assert 'TextTrimming="CharacterEllipsis"' in card
    assert 'ToolTipService.ToolTip="{Binding Text, ElementName=ProgressSummaryText}"' in card
    source = PAGE.read_text(encoding="utf-8")
    assert 'TerminateButton.IsEnabled = operation is { Active: true, Phase: not "archive_cancelling" }' in source
    assert "&& !sendingCancellation" in source
    assert "CancelLocalArchiveAsync(localOperation!)" in source


def test_log_and_sta_follow_the_same_reading_policy_and_have_an_explicit_return():
    source = PAGE.read_text(encoding="utf-8")
    markup = PAGE.with_suffix("").read_text(encoding="utf-8")
    for name in ("RuntimeLogTextBox", "StaRowsTextBox"):
        assert f"AttachLogScroll({name}," in source
        assert f"ReadingLog({name}," in source
    assert 'UpdateRuntimeLog($"{entry.Key}\\n{item.AttemptId}"' in source
    assert 'x:Name="JumpToLatestButton"' in markup and 'Click="OnJumpToLatestClicked"' in markup
    assert "ApplyStaPreview(jumpToLatest: true)" in source
    assert "_runtimeLog.Flush(interacting: false)" in source
