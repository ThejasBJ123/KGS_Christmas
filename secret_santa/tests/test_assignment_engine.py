from django.test import SimpleTestCase
from secret_santa.assignment_engine import (
    AssignmentPair,
    compute_partner_edit,
    generate_derangement,
    validate_assignments,
)


class AssignmentEngineTests(SimpleTestCase):
    def test_requires_at_least_two_distinct_participants(self):
        with self.assertRaises(ValueError):
            generate_derangement([])
        with self.assertRaises(ValueError):
            generate_derangement([1])
        with self.assertRaises(ValueError):
            generate_derangement([1, 1])

    def test_generates_valid_derangement_and_draw_numbers(self):
        participants = [1, 2, 3, 4, 5, 6, 7]
        for _ in range(25):
            pairs, draw_nums = generate_derangement(participants)
            val = validate_assignments(participants, pairs)
            self.assertTrue(val["valid"])
            self.assertTrue(val["checks"]["noSelfAssignments"])
            self.assertTrue(val["checks"]["noDuplicateRecipients"])
            self.assertEqual(sorted(draw_nums.values()), [1, 2, 3, 4, 5, 6, 7])

    def test_rejects_invalid_assignments(self):
        participants = [1, 2, 3]
        self.assertFalse(
            validate_assignments(
                participants,
                [AssignmentPair(1, 1), AssignmentPair(2, 3), AssignmentPair(3, 2)],
            )["valid"]
        )
        self.assertFalse(
            validate_assignments(
                participants,
                [AssignmentPair(1, 2), AssignmentPair(2, 3), AssignmentPair(3, 3)],
            )["valid"]
        )

    def test_two_way_swap_and_three_way_rotation_avoid_self_assignment(self):
        initial = [
            AssignmentPair(1, 3),
            AssignmentPair(2, 5),
            AssignmentPair(3, 4),
            AssignmentPair(4, 2),
            AssignmentPair(5, 1),
        ]
        res2 = compute_partner_edit(initial, 1, 5)
        self.assertTrue(res2["ok"])
        self.assertEqual(res2["strategy"], "TWO_WAY_SWAP")
        self.assertTrue(
            validate_assignments([1, 2, 3, 4, 5], res2["updatedAssignments"])["valid"]
        )

        # README Section 8 trap: changing 1 from 3 -> 4 would make 3 -> 3 in naive swap
        res3 = compute_partner_edit(initial, 1, 4)
        self.assertTrue(res3["ok"])
        self.assertEqual(res3["strategy"], "THREE_WAY_ROTATION")
        self.assertEqual(len(res3["affectedChanges"]), 3)
        self.assertTrue(
            validate_assignments([1, 2, 3, 4, 5], res3["updatedAssignments"])["valid"]
        )

    def test_avoids_previous_year_pairings(self):
        participants = [1, 2, 3, 4, 5, 6]
        prev = [
            AssignmentPair(1, 2),
            AssignmentPair(2, 3),
            AssignmentPair(3, 4),
            AssignmentPair(4, 5),
            AssignmentPair(5, 6),
            AssignmentPair(6, 1),
        ]
        prev_set = {(p.giver_id, p.recipient_id) for p in prev}
        for _ in range(10):
            pairs, _ = generate_derangement(participants, prev)
            self.assertTrue(validate_assignments(participants, pairs)["valid"])
            self.assertFalse(
                any((p.giver_id, p.recipient_id) in prev_set for p in pairs)
            )
