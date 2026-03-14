import os
import json
import anthropic
from flask import Flask, render_template, request, Response, stream_with_context

app = Flask(__name__)

STRUCTURE_PRESETS = {
    "standard": "verse-chorus-verse-chorus-bridge-chorus",
    "simple": "verse-chorus-verse-chorus",
    "extended": "verse-chorus-verse-chorus-verse-chorus-bridge-chorus",
}

def build_prompts(topic, style, genre, structure, mood):
    style_line = f"Artist/style reference: {style}" if style else ""
    genre_line = f"Genre: {genre}" if genre else ""
    mood_line = f"Mood/tone: {mood}" if mood else ""
    context_lines = "\n".join(filter(None, [style_line, genre_line, mood_line]))

    system = (
        "You are a professional songwriter and lyricist. "
        "Write emotionally resonant, rhythmically consistent song lyrics. "
        "Format output with section labels like [Verse 1], [Chorus], [Bridge] on their own lines. "
        "Each line should have consistent syllable counts within sections. "
        "Use vivid, specific imagery over generic phrases. "
        "Output only the lyrics — no explanations, commentary, or introductions."
    )

    sections = structure.split("-")
    structure_desc = " -> ".join(s.title() for s in sections)

    user = f"""Write a complete song about: {topic}

{context_lines}
Song structure: {structure_desc}

Requirements:
- Make the chorus memorable and repeatable with a strong hook
- Use vivid, specific imagery — avoid clichés
- Keep rhyme scheme consistent within each section
- The bridge should offer an emotional or perspective shift
- Match the tone and vocabulary to the style/genre and mood if provided"""

    return system, user.strip()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/generate")
def generate():
    topic = request.args.get("topic", "").strip()
    style = request.args.get("style", "").strip()
    genre = request.args.get("genre", "").strip()
    structure = request.args.get("structure", "standard").strip()
    mood = request.args.get("mood", "").strip()

    if not topic:
        return Response("data: {\"error\": \"Topic is required\"}\n\n", mimetype="text/event-stream")

    structure = STRUCTURE_PRESETS.get(structure, structure)
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return Response("data: {\"error\": \"ANTHROPIC_API_KEY not set on server\"}\n\n", mimetype="text/event-stream")

    system, user = build_prompts(topic, style, genre, structure, mood)
    client = anthropic.Anthropic(api_key=api_key)

    def event_stream():
        try:
            with client.messages.stream(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=system,
                messages=[{"role": "user", "content": user}],
            ) as stream:
                for text in stream.text_stream:
                    payload = json.dumps({"text": text})
                    yield f"data: {payload}\n\n"
            yield "data: {\"done\": true}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
