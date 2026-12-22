from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.service import extract_sources, text_of


def test_text_of_plain_string():
    assert text_of("hello") == "hello"


def test_text_of_blocks_and_think_removed():
    content = [{"type": "text", "text": "<think>secret</think>Answer"}]
    assert text_of(content) == "Answer"


def test_extract_sources_only_current_turn_and_deduped():
    old = ToolMessage(
        content='{"results":[{"url":"https://old.example/x","title":"Old"}]}',
        tool_call_id="1",
    )
    new = ToolMessage(
        content='{"results":[{"url":"https://www.cdc.gov/a","title":"A"},'
        '{"url":"https://www.cdc.gov/a","title":"A again"}]}',
        tool_call_id="2",
    )
    msgs = [HumanMessage("q1"), old, AIMessage("a1"), HumanMessage("q2"), new, AIMessage("a2")]
    assert extract_sources(msgs) == [{"title": "A", "url": "https://www.cdc.gov/a"}]


def test_extract_sources_ignores_bad_tool_output():
    msgs = [HumanMessage("q"), ToolMessage(content="not json", tool_call_id="1")]
    assert extract_sources(msgs) == []