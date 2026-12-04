#!/usr/bin/env python3
"""Tests for the runletd controller.

Deliberately no network and no docker: every function under test is pure, so the
suite runs in CI in milliseconds and can be trusted in a way the controller's
integration behaviour cannot.
"""
import unittest
from unittest.mock import patch

import runletd


class LabelNames(unittest.TestCase):
    def test_accepts_strings_as_returned_by_the_jobs_endpoint(self):
        job = {"labels": ["self-hosted", "Linux", "X64"]}
        self.assertEqual(runletd.label_names(job), ["self-hosted", "Linux", "X64"])

    def test_accepts_objects_as_returned_by_the_runners_endpoint(self):
        job = {"labels": [{"name": "self-hosted"}, {"name": "runlet-runner"}]}
        self.assertEqual(runletd.label_names(job), ["self-hosted", "runlet-runner"])

    def test_missing_labels_is_empty_not_an_error(self):
        self.assertEqual(runletd.label_names({}), [])
        self.assertEqual(runletd.label_names({"labels": None}), [])

    def test_empty_names_are_dropped(self):
        job = {"labels": [{"name": "ok"}, {"name": ""}, "", None]}
        self.assertEqual(runletd.label_names(job), ["ok"])


class ServedJobs(unittest.TestCase):
    def queued(self, labels, served=("runlet-runner",)):
        payload = {"jobs": [
            {"id": i, "status": "queued", "labels": names}
            for i, names in enumerate(labels, 1)
        ]}
        with patch.object(runletd, "api", side_effect=[
            {"workflow_runs": [{"id": 10}]}, payload,
        ]):
            return runletd.GitHubSource(["o/r"], "fixture", served).queued()

    def test_hosted_jobs_are_not_dispatched_by_custom_runner(self):
        jobs = self.queued([["ubuntu-latest"], ["runlet-runner"], []])
        self.assertEqual([j.job_id for j in jobs], ["2"])
        self.assertEqual(jobs[0].labels, ("runlet-runner",))

    def test_multiple_explicit_profiles_and_default_labels(self):
        jobs = self.queued([
            ["self-hosted", "Linux", "X64", "runlet-python"],
            ["runlet-runner"], ["windows-latest"],
        ], served=("runlet-runner", "runlet-python"))
        self.assertEqual([j.job_id for j in jobs], ["1", "2"])

    def test_empty_profile_inventory_does_not_claim_jobs(self):
        self.assertEqual(self.queued([["ubuntu-latest"]], served=()), [])


class ParseProfile(unittest.TestCase):
    def test_label_only_uses_the_default_image(self):
        self.assertEqual(runletd.parse_profile("runlet-runner", "default:1"),
                         ("runlet-runner", "default:1"))

    def test_label_equals_image_overrides(self):
        self.assertEqual(runletd.parse_profile("runlet-py=ghcr.io/x/py:2", "default:1"),
                         ("runlet-py", "ghcr.io/x/py:2"))

    def test_image_with_registry_and_digest_survives_parsing(self):
        spec = "runlet-py=ghcr.io/x/py@sha256:" + "a" * 64
        self.assertEqual(runletd.parse_profile(spec, "unused")[1], spec.split("=", 1)[1])

    def test_whitespace_is_trimmed(self):
        self.assertEqual(runletd.parse_profile("  runlet  =  img:1  ", "unused"),
                         ("runlet", "img:1"))


if __name__ == "__main__":
    unittest.main()
