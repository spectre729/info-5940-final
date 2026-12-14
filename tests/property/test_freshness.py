"""US-07 and US-09. Replay these generated inputs with seed 3259."""

from datetime import UTC, datetime, timedelta, timezone

from hypothesis import example, given, seed, settings, strategies as st

from app.discovery.sources import Posting
from app.shortlist.ranking import classify_posting, posting_time, rank_key

NOW = datetime(2026, 12, 14, 12, tzinfo=UTC)


@st.composite
def postings(draw):
    delta = draw(st.one_of(st.sampled_from([-1, 0, 259199, 259200, 259201]),
                           st.integers(min_value=-3600, max_value=3_000_000)))
    offset = draw(st.sampled_from([-8, -5, 0, 1, 5.5, 9]))
    zone = timezone(timedelta(hours=offset))
    raw = (NOW - timedelta(seconds=delta)).astimezone(zone).isoformat()
    item = Posting(source="fixture", source_id=str(draw(st.integers(1, 999))),
                   title=draw(st.sampled_from(["Data intern", "Python engineer", "分析员"])),
                   text="Synthetic Python role", posted=raw, fetched_at=NOW)
    return item, delta


@seed(3259)
@settings(max_examples=100, print_blob=True)
@given(postings())
def test_freshness_oracle_and_round_trip(sample):
    item, age = sample
    restored = Posting.model_validate_json(item.model_dump_json())
    assert restored == item
    expected = "unknown" if age < 0 else "fresh" if age <= 259200 else "older"
    assert classify_posting(posting_time(restored), NOW) == expected
    assert restored.listing_id == item.listing_id
    assert restored.content_version == item.content_version
    assert posting_time(item.model_copy(update={"conflicting_time": True})) is None


@seed(3259)
@settings(max_examples=60, print_blob=True)
@given(st.lists(postings(), min_size=1, max_size=15, unique_by=lambda x: x[0].source_id))
def test_permutation_and_freshness_priority(samples):
    def order(sample):
        item, _ = sample
        return rank_key(item, 1, item.listing_id, NOW)

    ordered = sorted(samples, key=order)
    assert ordered == sorted(reversed(samples), key=order)
    assert ordered == sorted(ordered, key=order)
    assert [age for _, age in ordered if age >= 0] == sorted(age for _, age in samples if age >= 0)
    assert [age < 0 for _, age in ordered] == sorted(age < 0 for _, age in samples)


@seed(3259)
@given(st.sampled_from(["Data", "Analytics", "Research", "C++", "Étude"]))
@example("SQL")
def test_fallback_identity_and_content_version_ignore_cosmetic_refreshes(role):
    item = Posting(source="paste", title=f"{role} Intern", employer="Test Lab", location="NY",
                   text="Use Python", fetched_at=NOW, url="https://example.test/jobs/1")
    revised = item.model_copy(update={
        "title": f"  {role.upper()}   INTERN ", "employer": " TEST  LAB ", "location": " ny ",
        "text": " use  Python ", "fetched_at": NOW + timedelta(hours=4),
        "url": "https://EXAMPLE.test/jobs/1/?utm_source=demo#details",
    })
    assert revised.listing_id == item.listing_id
    assert revised.content_version == item.content_version
    assert item.model_copy(update={"text": "Different requirement"}).content_version != item.content_version
