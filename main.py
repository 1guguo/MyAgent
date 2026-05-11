"""CLI entry point for the agent system."""

import json
import sys
import os

from tools import ToolRegistry, register_builtins
from agent import Agent


def load_config(path: str = "config.json") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def print_token_stats(stats: dict) -> str:
    """Format token stats as a string."""
    return f"  Prompt tokens: {stats['prompt']} | Completion tokens: {stats['completion']} | Total: {stats['total']}"


def main():
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if not os.path.exists(config_path):
        print(f"Error: config.json not found at {config_path}")
        sys.exit(1)

    config = load_config(config_path)
    api_key = config["llm"]["api_key"]
    if api_key == "your-api-key-here":
        env_key = os.environ.get("OPENAI_API_KEY")
        if env_key:
            config["llm"]["api_key"] = env_key
        else:
            print("Please set your API key in config.json first.")
            sys.exit(1)

    # Setup tools
    registry = ToolRegistry()
    register_builtins(registry)
    print(f"Registered tools: {', '.join(registry.list_names())}")

    # Create agent
    agent = Agent(config, registry)

    # Print banner
    print(f"\nAgent ready. Model: {config['llm']['model']} | Base URL: {config['llm']['base_url']}")
    print("Commands: /reset | /quit | /tools | /verbose | /model <name>")
    print("          /thought <on|off> | /save [name] | /load <name> | /sessions")
    print("-" * 60)

    verbose = False
    turn = 0
    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_input:
            continue

        # Handle commands
        if user_input in ("/quit", "/exit"):
            print("Bye!")
            break
        elif user_input == "/reset":
            agent.reset()
            turn = 0
            print("History cleared.")
            continue
        elif user_input == "/tools":
            print("Available tools:")
            for name in registry.list_names():
                tool = registry.get_tool(name)
                desc = tool["definition"]["function"]["description"]
                print(f"  {name}: {desc}")
            continue
        elif user_input == "/verbose":
            verbose = not verbose
            print(f"Verbose: {'ON' if verbose else 'OFF'}")
            continue
        elif user_input.startswith("/thought "):
            val = user_input[len("/thought "):].lower()
            if val in ("on", "off"):
                agent.show_thought = val == "on"
                print(f"Thought display: {'ON' if agent.show_thought else 'OFF'}")
            continue
        elif user_input.startswith("/save"):
            name = user_input[len("/save"):].strip() or "default"
            path = agent.save_session(name)
            print(f"Session saved to: {path}")
            continue
        elif user_input.startswith("/load "):
            name = user_input[len("/load "):].strip()
            if agent.load_session(name):
                msg_count = len(agent.messages)
                print(f"Session '{name}' loaded. {msg_count} messages restored.")
            else:
                print(f"Session '{name}' not found.")
            continue
        elif user_input == "/sessions":
            sessions = agent.list_sessions()
            if not sessions:
                print("No saved sessions.")
            else:
                print("Saved sessions:")
                for s in sessions:
                    print(f"  {s['name']} ({s['turn_count']} turns, saved at {s['saved_at']})")
            continue
        elif user_input.startswith("/model "):
            config["llm"]["model"] = user_input[len("/model "):]
            agent.model = config["llm"]["model"]
            print(f"Model set to: {agent.model}")
            continue

        # Process message
        turn += 1
        try:
            response = agent.chat(user_input, verbose=verbose)
            print(f"\nAgent: {response}")

            # Print token stats
            stats = agent.get_token_stats()
            if stats["total"] > 0:
                print(f"\n[Token usage (turn #{turn})]")
                print(print_token_stats(stats))
        except Exception as e:
            print(f"\nError: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
