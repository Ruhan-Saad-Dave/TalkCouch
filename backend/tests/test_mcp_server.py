import json

from src.mcp.server import (
    analyze_speech_transcript,
    mcp_server,
    score_jumble,
    score_pronunciation,
)


async def test_mcp_server_registers_expected_tools_and_prompts():
    tools = await mcp_server.list_tools()
    tool_names = {t.name for t in tools}
    assert {
        "analyze_speech_transcript",
        "score_pronunciation",
        "score_jumble",
        "generate_practice_prompt",
        "evaluate_communication",
        "roleplay_next_turn",
    }.issubset(tool_names)

    prompts = await mcp_server.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert {"star_interview_drill", "debate_sparring", "workplace_roleplay"}.issubset(prompt_names)


async def test_mcp_deterministic_tools_execute_without_api_key():
    analytics = analyze_speech_transcript("Um, clear structure improves technical presentations.", 3.0)
    assert analytics["filler_count"] == 1
    assert analytics["wpm"] == 120.0

    pron = score_pronunciation("Clear speech builds trust.", "clear speech builds trust")
    assert pron["accuracy"] == "100.00%"
    assert pron["missed_words"] == []

    jumble = await score_jumble(["hello world"], ["hello world"])
    assert jumble["accuracy"] == 100.0
    assert jumble["results"][0]["is_exact"] is True


async def test_mcp_call_tool_protocol_roundtrip():
    result = await mcp_server.call_tool(
        "analyze_speech_transcript",
        {"transcript": "Clear communication helps engineering teams ship faster.", "duration_seconds": 3.5},
    )
    # FastMCP returns either (content_list, structured_dict) or a list of TextContent blocks depending on version
    content_blocks = result[0] if isinstance(result, tuple) else result
    text_payload = content_blocks[0].text
    parsed = json.loads(text_payload)
    assert parsed["word_count"] == 7
    assert parsed["filler_count"] == 0
