import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

import profile_stats as stats


class ProfileStatsTests(unittest.TestCase):
    today = date(2027, 1, 1)

    def test_refresh_uses_current_utc_day(self):
        with patch.object(stats, "datetime") as clock, patch.object(stats, "fetch") as fetch, \
                patch.object(stats, "render") as render:
            clock.now.return_value = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)
            stats.main()
            clock.now.assert_called_once_with(timezone.utc)
            fetch.assert_called_once_with(self.today)
            render.assert_called_once_with(fetch.return_value, self.today)

    def test_summary_includes_today_and_previous_89_days(self):
        repos = [
            dict(dates=["2026-10-03", "2026-10-04", "2026-12-31"], stargazers_count=1),
            dict(dates=["2027-01-01", "2027-01-01", "2027-01-02"], stargazers_count=2),
        ]
        self.assertEqual(stats.measure(repos, self.today),
                         dict(count=2, stars=3, commits=4, active=3))

    def test_refresh_commits_do_not_inflate_totals(self):
        repo = dict(private=False, owner={"login": stats.USER}, name=stats.USER,
                    pushed_at="2027-01-01T10:00:00Z", default_branch="main")
        commit = dict(committer={"date": repo["pushed_at"]}, message="Refresh public profile graphics")
        bot = dict(author={"login": "github-actions[bot]"}, commit=commit)
        human = dict(author={"login": stats.USER}, commit=commit)
        with patch.object(stats, "pages", side_effect=[[repo], [bot, human]]):
            self.assertEqual(stats.fetch(self.today)[0]["dates"], ["2027-01-01"])

    def test_render_writes_only_the_two_summary_layouts(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            stats.render([dict(dates=[], stargazers_count=3)], self.today, dest)
            self.assertEqual({p.name for p in dest.iterdir()}, {"summary.svg", "summary-small.svg"})
            for image in dest.iterdir():
                labels = [node.text for node in ElementTree.parse(image).findall("{*}text")]
                self.assertEqual(labels[::2], ["1", "3", "0", "0"])
