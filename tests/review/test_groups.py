from deopt.review import Reading, explain


def reading(i, program, person, nature, amount):
    return Reading(f"c{i}", program, person, {"nature": nature, "amount in euros": amount})


def test_a_new_limit_on_one_nature_is_found_despite_a_slip():
    natures = ("service", "goods")
    agreed = [reading(i, "pay", "pay", natures[i % 2], 300 + 230 * i) for i in range(20)]
    agreed += [reading(20 + i, "pay", "pay", "goods", 5_200 + 900 * i) for i in range(5)]
    limit = [
        reading(30 + i, "pay", "manager", "service", amount)
        for i, amount in enumerate((5_120, 6_300, 7_000, 8_450, 9_870))
    ]
    slip = [reading(40, "hold", "pay", "goods", 700)]
    (pattern,) = explain(agreed + limit + slip)
    assert pattern.sentence() == (
        "5 of 6 disagreements: service, amount in euros between 5,000 and 10,000."
        " The program pays, the person asks for a manager."
    )
    assert (pattern.fitting_agreements, pattern.agreements) == (0, 25)
    assert pattern.closest_below == 4_440  # so the limit lies between 4,440 and 5,120


def test_shortest_description_wins():
    agreed = [reading(i, "pay", "pay", "goods", 100 * i) for i in range(1, 10)]
    travel = [reading(20 + i, "pay", "manager", "travel", 90 * i) for i in range(1, 6)]
    (pattern,) = explain(agreed + travel)
    assert str(pattern.description) == "travel"
    assert pattern.closest_below is None


def test_two_changes_give_two_sentences():
    held = [reading(i, "pay", "hold", "goods", 100) for i in range(3)]
    sent = [reading(10 + i, "pay", "manager", "travel", 100) for i in range(4)]
    patterns = explain(held + sent)
    assert [(p.person, len(p.covered), p.total) for p in patterns] == [
        ("manager", 4, 7),
        ("hold", 3, 7),
    ]


def test_isolated_slips_are_not_explained():
    assert explain([]) == []
    slips = [reading(1, "pay", "hold", "goods", 10), reading(2, "hold", "pay", "goods", 10)]
    assert explain(slips) == []


def test_a_description_that_fits_the_agreements_too_is_dropped():
    agreed = [reading(i, "hold", "hold", "goods", 100 * i) for i in range(1, 30)]
    agreed += [reading(30, "pay", "pay", "goods", 90)]
    slips = [reading(40 + i, "hold", "pay", "goods", 1_010 + 700 * i) for i in range(2)]
    travel = [reading(50 + i, "pay", "manager", "travel", 90) for i in range(2)]
    assert [str(p.description) for p in explain(agreed + slips + travel)] == ["travel"]
