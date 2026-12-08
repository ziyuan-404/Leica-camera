#!/usr/bin/env python3
"""Small read-only checks for the isolated Myron tuning payload."""
import unittest

from prepare_payload import verify_output


class PayloadPreparationTest(unittest.TestCase):
    def test_parsed_policy_and_nonpolicy_invariants(self):
        result = verify_output()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["tuningMembersChanged"], 14)

    def test_non_tuning_tar_members_are_untouched(self):
        result = verify_output()
        self.assertEqual(result["nonTuningMembersByteAndMetadataIdentical"], 22)


if __name__ == "__main__":
    unittest.main()
