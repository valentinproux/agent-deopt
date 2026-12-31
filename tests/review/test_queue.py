import pytest

from deopt.monitor import EDetector
from deopt.review import ReviewConfig, ReviewQueue
from deopt.review.draw import draw

DAY = 86_400


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def make(clock=None, path=":memory:", **settings):
    config = {"secret": "s", "rate": 1.0, "second_rate": 0.0} | settings
    return ReviewQueue(ReviewConfig(**config), path, clock or Clock())


def add(queue, *cases, action="pay"):
    for case_id in cases:
        queue.register(case_id)
        queue.record(case_id, action, {})


def test_draw_is_reproducible_and_close_to_the_rate():
    ids = [f"INV-{i}" for i in range(20_000)]
    chosen = {i for i in ids if draw("s", i) < 0.02}
    assert chosen == {i for i in reversed(ids) if draw("s", i) < 0.02}
    assert chosen != {i for i in ids if draw("other", i) < 0.02}
    assert len(chosen) == pytest.approx(400, abs=80)


def test_draw_is_written_before_the_decision_and_never_changes():
    queue = make()
    with pytest.raises(ValueError, match="no draw"):
        queue.record("a", "pay", {})
    add(queue, "a")
    with pytest.raises(ValueError, match="already drawn"):
        queue.register("a")
    with pytest.raises(ValueError, match="already decided"):
        queue.record("a", "hold", {})


def test_program_decision_stays_hidden_until_the_answer():
    queue = make()
    add(queue, "a", action="hold")
    case = queue.next_case("ana")
    assert vars(case).keys() == {"case_id", "deadline"}
    with pytest.raises(PermissionError):
        queue.reveal("a", "ana")
    reveal = queue.answer("a", "ana", "pay", "all received")
    assert (reveal.program, reveal.person, reveal.agrees) == ("hold", "pay", False)
    with pytest.raises(PermissionError):
        queue.reveal("a", "bob")


def test_undrawn_or_undecided_cases_are_not_offered():
    queue = make(rate=0.0)
    add(queue, "a")
    assert queue.next_case("ana") is None
    with pytest.raises(KeyError):
        queue.answer("a", "ana", "pay", "ok")
    queue = make()
    queue.register("b")
    assert queue.next_case("ana") is None
    with pytest.raises(ValueError, match="not decided"):
        queue.answer("b", "ana", "pay", "ok")


def test_answers_need_a_known_action_and_a_short_reason():
    queue = make()
    add(queue, "a")
    for action, reason in (("maybe", "ok"), ("pay", "  "), ("pay", "x" * 201)):
        with pytest.raises(ValueError):
            queue.answer("a", "ana", action, reason)
    assert queue.status().states == {"to_review": 1}


def test_states_follow_the_clock():
    clock = Clock()
    queue = make(clock)
    add(queue, *"abcd")
    queue.answer("a", "ana", "pay", "ok")
    queue.skip("b", "ana", "cannot tell")
    assert queue.status().states == {"to_review": 2, "reviewed": 1, "skipped": 1}
    clock.now = 5 * DAY + 1
    assert queue.status().states == {"expired": 2, "reviewed": 1, "skipped": 1}
    assert queue.next_case("ana") is None


def test_order_of_arrival_does_not_change_the_evidence():
    answers = {"a": "pay", "b": "hold", "c": "pay", "d": "manager", "e": "hold"}
    results = []
    for order in ("abcde", "edcba", "cbead"):
        queue = make()
        add(queue, *answers)
        for case_id in order:
            queue.answer(case_id, "ana", answers[case_id], "ok")
        results.append(queue.status().evidence)
    detector = EDetector(0.04, 1_000)
    for action in answers.values():
        detector.update(float(action != "pay"))
    assert results == [pytest.approx(detector.value)] * 3


def test_answers_wait_behind_an_open_case_until_it_expires():
    clock = Clock()
    queue = make(clock)
    add(queue, *"abc")
    queue.answer("b", "ana", "hold", "ok")
    queue.answer("c", "ana", "hold", "ok")
    status = queue.status()
    assert (status.reviews, status.waiting, status.evidence) == (0, 2, 0)
    clock.now = 5 * DAY + 1
    status = queue.status()
    assert (status.reviews, status.waiting, status.missing) == (2, 0, 1)
    before = status.evidence
    assert before > 0

    late = queue.answer("a", "ana", "hold", "back from holiday")
    assert not late.counted
    status = queue.status()
    assert (status.late, status.missing, status.evidence) == (1, 1, before)
    assert len(queue.readings()) == 3  # still useful to write the rule


def test_alarm_rings_once_and_stays_on():
    queue = make()
    ids = [f"c{i}" for i in range(30)]
    add(queue, *ids)
    for case_id in ids[:10]:
        queue.answer(case_id, "ana", "pay", "ok")
    assert queue.status().alarm is None
    for case_id in ids[10:20]:
        queue.answer(case_id, "ana", "manager", "new rule")
    alarm = queue.status().alarm
    assert 11 < alarm.reviews < 20
    assert alarm.case_id == ids[alarm.reviews - 1]
    for case_id in ids[20:]:
        queue.answer(case_id, "ana", "pay", "ok")
    assert queue.status().alarm == alarm


def test_restart_leaves_older_cases_out():
    queue = make()
    add(queue, *"abcdef")
    for case_id in "abcde":
        queue.answer(case_id, "ana", "hold", "new rule")
    assert queue.status().alarm
    queue.restart("limit added to the program")
    queue.answer("f", "ana", "hold", "drawn before the restart")
    status = queue.status()
    assert (status.alarm, status.reviews, status.evidence) == (None, 0, 0)
    assert queue.readings() == []


def test_missing_answers_raise_a_warning_instead_of_a_silence():
    queue = make()
    ids = [f"c{i}" for i in range(40)]
    add(queue, *ids[:30])
    add(queue, *ids[30:], action="hold")
    for case_id in ids[:30]:
        queue.answer(case_id, "ana", "pay", "ok")
    assert queue.status().warnings == ()
    for case_id in ids[30:]:
        queue.skip(case_id, "ana", "hard case")
    status = queue.status()
    assert status.alarm is None
    assert status.alarm_if_missing_disagreed
    assert status.missing_rate == 0.25
    assert status.missing_by_action == {"pay": (0, 30), "hold": (10, 10), "manager": (0, 0)}
    assert len(status.warnings) == 2


def test_a_skipped_case_never_comes_back_into_the_test():
    queue = make()
    add(queue, "a")
    queue.skip("a", "ana", "cannot tell")
    assert queue.next_case("bob") is None
    with pytest.raises(ValueError):
        queue.skip("a", "bob", "me neither")
    assert not queue.answer("a", "bob", "hold", "found it").counted
    assert queue.status().missing == 1


def test_correction_is_kept_but_the_detector_reads_the_first_answer():
    queue = make()
    add(queue, "a")
    with pytest.raises(ValueError, match="nothing to correct"):
        queue.correct("a", "ana", "pay", "ok")
    queue.answer("a", "ana", "hold", "price too high")
    with pytest.raises(ValueError, match="already answered"):
        queue.answer("a", "ana", "pay", "ok")
    before = queue.status().evidence
    assert queue.correct("a", "ana", "pay", "misread the order").agrees
    status = queue.status()
    assert status.evidence == before
    assert status.disagreements == 1
    assert (status.corrections, status.corrections_towards_program) == (1, 1)
    assert len(status.warnings) == 1
    assert queue.readings()[0].person == "pay"


def test_two_reviewers_do_not_get_the_same_case():
    clock = Clock()
    queue = make(clock)
    add(queue, *"ab")
    assert queue.next_case("ana").case_id == "a"
    assert queue.next_case("bob").case_id == "b"
    assert queue.next_case("ana").case_id == "a"
    clock.now = 31 * 60
    assert queue.next_case("bob").case_id == "a"


def test_second_reading_measures_people_and_leaves_the_detector_alone():
    queue = make(second_rate=1.0)
    add(queue, "a")
    queue.answer("a", "ana", "pay", "ok")
    before = queue.status().evidence
    assert queue.next_case("ana") is None
    assert queue.next_case("bob").case_id == "a"
    assert not queue.answer("a", "bob", "hold", "missing receipt").counted
    assert queue.next_case("cleo") is None
    status = queue.status()
    assert status.evidence == before
    assert (status.second_readings, status.second_readings_differing) == (1, 1)
    assert queue.conflicts() == ["a"]
    queue.correct("a", "bob", "pay", "receipt found")
    assert queue.conflicts() == []
    assert queue.status().second_readings_differing == 1


def test_queue_survives_a_restart_of_the_process(tmp_path):
    path = tmp_path / "review.db"
    queue = make(path=path)
    add(queue, *"ab")
    queue.answer("a", "ana", "hold", "ok")
    before = queue.status()
    queue.close()
    assert make(path=path).status() == before
    with pytest.raises(ValueError, match="other detector settings"):
        make(path=path, run_length=50)
