import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
from xml.etree import ElementTree

import profile_stats as stats


class ProfileStatsTests(unittest.TestCase):
    today = date(2027, 1, 1)

    def metrics(self, *dates):
        repo = dict(dates=list(dates), language="Python", stargazers_count=1)
        return stats.measure([repo], self.today)

    def test_refresh_uses_current_utc_day(self):
        with patch.object(stats, "datetime") as clock, patch.object(stats, "fetch") as fetch, \
                patch.object(stats, "render") as render:
            clock.now.return_value = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)
            stats.main()
            clock.now.assert_called_once_with(timezone.utc)
            fetch.assert_called_once_with(self.today)
            render.assert_called_once_with(fetch.return_value, self.today)

    def test_today_extends_streak_and_counts_once_as_active(self):
        m = self.metrics("2026-10-03", "2026-10-04", "2026-12-31", "2027-01-01", "2027-01-01")
        self.assertEqual(len(m["days"]), 90)
        self.assertEqual(m["days"][0], date(2026, 10, 4))
        self.assertEqual((m["commits"], m["active"], m["values"][-1]), (4, 3, 2))
        self.assertEqual((m["current"], m["best"]), (2, 2))

    def test_empty_today_preserves_streak_only_through_yesterday(self):
        for last_day, expected in [("2026-12-31", 2), ("2026-12-29", 0)]:
            with self.subTest(last_day=last_day):
                m = self.metrics("2026-12-30", last_day)
                self.assertEqual((m["current"], m["best"]), (expected, 2))

    def test_refresh_commits_do_not_inflate_activity(self):
        repo = dict(private=False, owner={"login": stats.USER}, name=stats.USER,
                    pushed_at="2027-01-01T10:00:00Z", default_branch="main")
        commit = dict(committer={"date": repo["pushed_at"]}, message="Refresh public profile graphics")
        bot = dict(author={"login": "github-actions[bot]"}, commit=commit)
        human = dict(author={"login": stats.USER}, commit=commit)
        with patch.object(stats, "pages", side_effect=[[repo], [bot, human]]):
            self.assertEqual(stats.fetch(self.today)[0]["dates"], ["2027-01-01"])

    def test_both_layouts_mark_the_last_day_and_show_its_count(self):
        m = self.metrics("2027-01-01")
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                svg = ElementTree.fromstring(stats.activity(m, mobile))
                cells = svg.findall("{*}g")
                self.assertEqual(len(cells), 90)
                self.assertEqual(len(svg.findall(".//{*}rect[@stroke]")), 1)
                self.assertIsNotNone(cells[-1].find("{*}rect[@stroke]"))
                labels = [node.text for node in svg.findall("{*}text")]
                self.assertEqual(labels[labels.index("Commits today") + 1], "1")
                self.assertIn("04 Oct 2026 – 01 Jan 2027 UTC", labels)
