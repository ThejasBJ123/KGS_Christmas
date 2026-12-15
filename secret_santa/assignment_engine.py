"""Cryptographically random Secret Santa matching & partner edit engine."""
from dataclasses import dataclass
import secrets
from typing import Iterable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class AssignmentPair:
    giver_id: int
    recipient_id: int


def crypto_shuffle(items: Sequence) -> List:
    """Cryptographically secure Fisher-Yates shuffle."""
    copy = list(items)
    for i in range(len(copy) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return copy


def validate_assignments(
    participant_ids: Sequence[int], assignments: Sequence[AssignmentPair]
) -> dict:
    """Validates all 1-to-1 bijection and derangement invariants."""
    expected_set = set(participant_ids)
    errors: List[str] = []

    has_minimum = len(expected_set) >= 2
    if not has_minimum:
        errors.append("At least 2 eligible participants are required.")

    giver_counts = {}
    recipient_counts = {}
    no_self = True
    all_valid = True

    for pair in assignments:
        if pair.giver_id == pair.recipient_id:
            no_self = False
        if pair.giver_id not in expected_set or pair.recipient_id not in expected_set:
            all_valid = False
        giver_counts[pair.giver_id] = giver_counts.get(pair.giver_id, 0) + 1
        recipient_counts[pair.recipient_id] = (
            recipient_counts.get(pair.recipient_id, 0) + 1
        )

    if not no_self:
        errors.append("One or more participants are assigned to themselves.")
    if not all_valid:
        errors.append("Assignments contain non-eligible or unknown participants.")

    no_dup_givers = all(c == 1 for c in giver_counts.values())
    if not no_dup_givers:
        errors.append("One or more givers appear multiple times.")

    no_dup_recipients = all(c == 1 for c in recipient_counts.values())
    if not no_dup_recipients:
        errors.append("One or more recipients are assigned to multiple givers.")

    no_missing = all(giver_counts.get(pid, 0) == 1 for pid in expected_set) and all(
        recipient_counts.get(pid, 0) == 1 for pid in expected_set
    )
    if not no_missing:
        errors.append("Not all eligible participants are included in the assignments.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "checks": {
            "hasMinimumParticipants": has_minimum,
            "noSelfAssignments": no_self,
            "noDuplicateGivers": no_dup_givers,
            "noDuplicateRecipients": no_dup_recipients,
            "noMissingParticipants": no_missing,
            "allValidParticipants": all_valid,
        },
    }


def generate_derangement(
    participant_ids: Sequence[int],
    avoid_pairings: Iterable[AssignmentPair] = (),
) -> Tuple[List[AssignmentPair], dict]:
    """Generates a single-cycle derangement + shuffled 1..N draw numbers."""
    unique_ids = list(dict.fromkeys(participant_ids))
    if len(unique_ids) < 2:
        raise ValueError(
            "At least 2 distinct eligible participants are required to generate Secret Santa assignments."
        )

    avoid_set = {(p.giver_id, p.recipient_id) for p in avoid_pairings}
    max_attempts = 40 if avoid_set else 1
    best_assignments: List[AssignmentPair] = []

    for _ in range(max_attempts):
        shuffled = crypto_shuffle(unique_ids)
        candidate = [
            AssignmentPair(
                giver_id=shuffled[i],
                recipient_id=shuffled[(i + 1) % len(shuffled)],
            )
            for i in range(len(shuffled))
        ]
        best_assignments = candidate
        if not any((p.giver_id, p.recipient_id) in avoid_set for p in candidate):
            break

    numbers = crypto_shuffle(list(range(1, len(unique_ids) + 1)))
    draw_numbers = {uid: numbers[idx] for idx, uid in enumerate(unique_ids)}

    validation = validate_assignments(unique_ids, best_assignments)
    if not validation["valid"]:
        raise RuntimeError(
            f"Generated draw failed validation: {'; '.join(validation['errors'])}"
        )

    return best_assignments, draw_numbers


def compute_partner_edit(
    current_assignments: Sequence[AssignmentPair],
    giver_id: int,
    new_recipient_id: int,
) -> dict:
    """Computes a valid 2-way swap or 3-way rotation for an admin partner edit."""
    giver_id = int(giver_id)
    new_recipient_id = int(new_recipient_id)
    participant_ids = [a.giver_id for a in current_assignments]
    initial_val = validate_assignments(participant_ids, current_assignments)
    if not initial_val["valid"]:
        return {
            "ok": False,
            "error": f"Current assignments are invalid: {'; '.join(initial_val['errors'])}",
        }

    if len(participant_ids) <= 2:
        return {
            "ok": False,
            "error": "With only 2 participants, there is only one valid pairing, so partners cannot be edited.",
        }

    if giver_id == new_recipient_id:
        return {
            "ok": False,
            "error": "An employee cannot be assigned as their own Secret Santa recipient.",
        }

    giver_to_rec = {a.giver_id: a.recipient_id for a in current_assignments}
    rec_to_giver = {a.recipient_id: a.giver_id for a in current_assignments}

    old_recipient_id: Optional[int] = giver_to_rec.get(giver_id)
    if old_recipient_id is None:
        return {"ok": False, "error": "Selected giver is not part of this draw."}
    if new_recipient_id not in giver_to_rec:
        return {"ok": False, "error": "Selected recipient is not an eligible participant."}
    if old_recipient_id == new_recipient_id:
        return {
            "ok": False,
            "error": "The selected recipient is already assigned to this giver.",
        }

    other_giver_id = rec_to_giver[new_recipient_id]

    if other_giver_id != old_recipient_id:
        affected = [
            {
                "giverId": giver_id,
                "oldRecipientId": old_recipient_id,
                "newRecipientId": new_recipient_id,
            },
            {
                "giverId": other_giver_id,
                "oldRecipientId": new_recipient_id,
                "newRecipientId": old_recipient_id,
            },
        ]
        updated_map = dict(giver_to_rec)
        updated_map[giver_id] = new_recipient_id
        updated_map[other_giver_id] = old_recipient_id
        strategy = "TWO_WAY_SWAP"
    else:
        third_edge = next(
            (
                a
                for a in current_assignments
                if a.giver_id != giver_id and a.giver_id != old_recipient_id
            ),
            None,
        )
        if third_edge is None:
            return {
                "ok": False,
                "error": "Cannot perform this reassignment without creating a self-assignment.",
            }
        g3, r3 = third_edge.giver_id, third_edge.recipient_id
        affected = [
            {
                "giverId": giver_id,
                "oldRecipientId": old_recipient_id,
                "newRecipientId": new_recipient_id,
            },
            {
                "giverId": old_recipient_id,
                "oldRecipientId": new_recipient_id,
                "newRecipientId": r3,
            },
            {
                "giverId": g3,
                "oldRecipientId": r3,
                "newRecipientId": old_recipient_id,
            },
        ]
        updated_map = dict(giver_to_rec)
        updated_map[giver_id] = new_recipient_id
        updated_map[old_recipient_id] = r3
        updated_map[g3] = old_recipient_id
        strategy = "THREE_WAY_ROTATION"

    updated_assignments = [
        AssignmentPair(giver_id=a.giver_id, recipient_id=updated_map[a.giver_id])
        for a in current_assignments
    ]
    check = validate_assignments(participant_ids, updated_assignments)
    if not check["valid"]:
        return {"ok": False, "error": "; ".join(check["errors"])}

    return {
        "ok": True,
        "strategy": strategy,
        "affectedChanges": affected,
        "updatedAssignments": updated_assignments,
    }
