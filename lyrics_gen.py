import argparse
import os
import re
import sys

import anthropic

BOLD = "\033[1m"
CYAN = "\033[36m"
RESET = "\033[0m"
DIM = "\033[2m"

STRUCTURE_PRESETS = {
    "standard": "verse-chorus-verse-chorus-bridge-chorus",
    "simple": "verse-chorus-verse-chorus",
    "extended": "verse-chorus-verse-chorus-verse-chorus-bridge-chorus",
}


def build_prompts(topic, style, genre, structure):
    style_line = f"Artist/style reference: {style}" if style else ""
    genre_line = f"Genre: {genre}" if genre else ""
    context_lines = "\n".join(filter(None, [style_line, genre_line]))

    system = (
        "You are a professional songwriter and lyricist. "
        "Write emotionally resonant, rhythmically consistent song lyrics. "
        "Format output with section labels like [Verse 1], [Chorus], [Bridge] on their own lines. "
        "Each line should have consistent syllable counts within sections. "
        "Use vivid, specific imagery over generic phrases. "
        "Output only the lyrics — no explanations, commentary, or introductions."
    )

    sections = structure.split("-")
    structure_desc = " → ".join(s.title() for s in sections)

    user = f"""Write a complete song about: {topic}

{context_lines}
Song structure: {structure_desc}

Requirements:
- Make the chorus memorable and repeatable with a strong hook
- Use vivid, specific imagery — avoid clichés
- Keep rhyme scheme consistent within each section
- The bridge should offer an emotional or perspective shift
- Match the tone and vocabulary to the style/genre if provided"""

    return system, user.strip()


def stream_lyrics(client, system, user):
    buffer = ""
    with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        for text in stream.text_stream:
            buffer += text
            # Bold section headers like [Chorus], [Verse 1], [Bridge]
            while True:
                match = re.search(r"\[([^\]]+)\]", buffer)
                if not match:
                    # No complete header yet — print everything before any potential "["
                    safe = buffer.rsplit("[", 1)[0] if "[" in buffer else buffer
                    print(safe, end="", flush=True)
                    buffer = buffer[len(safe):]
                    break
                # Print everything before the header
                print(buffer[: match.start()], end="", flush=True)
                # Print the header in bold cyan
                print(f"{BOLD}{CYAN}{match.group(0)}{RESET}", end="", flush=True)
                buffer = buffer[match.end():]
        # Flush remaining buffer
        if buffer:
            print(buffer, end="", flush=True)
    print()


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate song lyrics using Claude",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python lyrics_gen.py -t "heartbreak in the rain" -s "Taylor Swift"
  python lyrics_gen.py -t "summer road trip" -g "country"
  python lyrics_gen.py -t "robot uprising" -s "Daft Punk" -st "verse-verse-chorus-bridge-chorus"
        """,
    )
    parser.add_argument("--topic", "-t", help="Song topic or theme")
    parser.add_argument("--style", "-s", help="Artist style to emulate")
    parser.add_argument("--genre", "-g", help="Music genre")
    parser.add_argument(
        "--structure",
        "-st",
        default="standard",
        help="Song structure: 'standard', 'simple', 'extended', or custom like 'verse-chorus-verse-bridge-chorus' (default: standard)",
    )
    args = parser.parse_args()

    if not args.topic:
        try:
            args.topic = input("What should the song be about? ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        if not args.topic:
            print("Error: topic is required.")
            sys.exit(1)

    args.structure = STRUCTURE_PRESETS.get(args.structure, args.structure)
    return args


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY is not set.")
        print("Get your key at: https://console.anthropic.com")
        print("Then run:  export ANTHROPIC_API_KEY='your-key-here'")
        sys.exit(1)

    args = parse_args()
    client = anthropic.Anthropic(api_key=api_key)
    system, user = build_prompts(args.topic, args.style, args.genre, args.structure)

    # Header
    parts = [f"Topic: {args.topic}"]
    if args.style:
        parts.append(f"Style: {args.style}")
    if args.genre:
        parts.append(f"Genre: {args.genre}")
    parts.append(f"Structure: {args.structure}")

    print(f"\n{BOLD}Generating lyrics...{RESET}")
    print(f"{DIM}{' | '.join(parts)}{RESET}")
    print("-" * 60)
    print()

    stream_lyrics(client, system, user)


if __name__ == "__main__":
    main()
