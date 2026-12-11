"""Fields the Shared dashboard needs for display and its settings controls."""

EDITABLE = frozenset("""
    address_name tone_mode language_mode weather_location wake_word_threshold
    command_silence_seconds command_max_seconds toggle_to_talk push_to_talk_key start_with_windows auto_manage_services
    agent_mesh_enabled agent_max_active_specialists agent_max_parallel_llm resource_governor_enabled
    briefing_enabled briefing_include_israel briefing_include_idf briefing_include_champions_league
    briefing_include_f1 briefing_include_ai briefing_include_football briefing_include_world
    prefer_phone_calendar google_calendar_fallback_enabled briefing_include_weather briefing_include_calendar
""".split())
VISIBLE = EDITABLE | {
    'ai_provider', 'ai_model_name', 'mic_name', 'voice_enabled', 'wake_word_enabled',
    'camera_frame_interval_seconds', 'assistant_enabled',
}


def public_config(config):
    return {name: getattr(config, name) for name in sorted(VISIBLE)}
