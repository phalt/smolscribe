from smolscribe.model import Bookmark, Note, Pause, SpeakerMark, Utterance
from smolscribe.process.merge import Line, Paused, Timeline, merge


def utt(id: str, start: float, end: float, channel="mic", speaker=None) -> Utterance:
    return Utterance(id=id, start=start, end=end, channel=channel, text=id, raw=id, speaker=speaker)


def ids(timeline: Timeline) -> list[str]:
    return [e.utterance.id if isinstance(e, Line) else repr(e) for e in timeline.entries]


U1, U2 = utt("u1", 10.0, 20.0), utt("u2", 30.0, 40.0)


def test_an_annotation_goes_after_the_last_utterance_that_started_before_it():
    note = Note(25.0, "between")
    timeline = merge([U1, U2], [note], user_name="Paul")
    assert ids(timeline) == ["u1", repr(note), "u2"]


def test_a_note_inside_an_utterance_goes_after_that_utterance():
    note = Note(15.0, "inside")
    assert ids(merge([U1, U2], [note], user_name="Paul")) == ["u1", repr(note), "u2"]


def test_a_note_at_the_exact_start_goes_after_that_utterance():
    note = Note(30.0, "at start")
    assert ids(merge([U1, U2], [note], user_name="Paul")) == ["u1", "u2", repr(note)]


def test_a_note_before_the_transcript_starts_goes_in_before():
    note = Bookmark(2.0, "early")
    timeline = merge([U1, U2], [note], user_name="Paul")
    assert timeline.before == (note,)
    assert ids(timeline) == ["u1", "u2"]


def test_with_no_utterances_every_annotation_is_before():
    note = Note(5.0, "alone")
    assert merge([], [note], user_name="Paul") == Timeline(before=(note,), entries=())


def test_inputs_in_any_order_give_the_same_timeline():
    events = [Note(35.0, "b"), Note(12.0, "a"), Bookmark(12.0, "a2")]
    timeline = merge([U2, U1], events, user_name="Paul")
    assert ids(timeline) == ["u1", repr(events[1]), repr(events[2]), "u2", repr(events[0])]


def test_overlapping_channels_use_start_times():
    other = utt("s1", 12.0, 50.0, channel="system")
    note = Note(31.0, "x")
    assert ids(merge([U1, U2, other], [note], user_name="Paul")) == ["u1", "s1", "u2", repr(note)]


def test_pauses_pair_up_and_sit_at_their_start():
    events = [Pause(22.0, "start"), Pause(28.0, "end"), Pause(41.0, "start")]
    timeline = merge([U1, U2], events, user_name="Paul")
    assert ids(timeline) == ["u1", repr(Paused(22.0, 28.0)), "u2", repr(Paused(41.0, None))]


def test_unmatched_pause_events_change_nothing():
    events = [Pause(5.0, "end"), Pause(22.0, "start"), Pause(23.0, "start"), Pause(28.0, "end"), Pause(29.0, "end")]
    assert ids(merge([U1, U2], events, user_name="Paul")) == ["u1", repr(Paused(22.0, 28.0)), "u2"]


def test_speakers_come_from_review_then_marks_then_channel_defaults():
    utterances = [
        utt("m1", 1.0, 2.0),
        utt("s1", 3.0, 4.0, channel="system"),
        utt("s2", 6.0, 7.0, channel="system"),
        utt("s3", 8.0, 9.0, channel="system", speaker="Alex"),
        utt("s4", 10.0, 11.0, channel="system"),
    ]
    marks = [SpeakerMark(5.0, "Sam", "system"), SpeakerMark(5.5, "Bo", "mic"), SpeakerMark(9.5, "Kim", "system")]
    timeline = merge(utterances, marks, user_name="Paul")
    speakers = [e.speaker for e in timeline.entries if isinstance(e, Line)]
    assert speakers == ["Paul", "Them", "Sam", "Alex", "Kim"]
    assert timeline.before == ()


def test_a_mark_at_the_exact_start_applies_to_that_utterance():
    timeline = merge([utt("s1", 3.0, 4.0, channel="system")], [SpeakerMark(3.0, "Sam", "system")], user_name="P")
    assert timeline.entries == (Line(utt("s1", 3.0, 4.0, channel="system"), "Sam"),)
