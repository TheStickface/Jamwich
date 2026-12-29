"""The text a host sends to friends, shared by the setup page and `jamwich invite`."""

from __future__ import annotations

IDEA = ">>> REPLACE THIS LINE WITH YOUR IDEA <<<"


def agent_prompt(name: str, repo: str, login: str, handle: str, slices_dir: str) -> str:
    """What one person pastes into their AI agent, whichever agent that is."""
    return (f'I am joining the game jam "{name}" (GitHub repository {repo}).\n'
            f"My GitHub login is {login}, my handle is {handle} and my folder is {slices_dir}/{handle}/.\n"
            "Read README.md and AGENTS.md, run `python -m jamwich join` (`python3` on Mac or Linux), "
            "then follow .agents/skills/add-slice/SKILL.md.\n\n"
            f"My idea:\n{IDEA}")


def message(name: str, repo: str, slices_dir: str, handles: dict[str, str]) -> str:
    """The whole invitation for one person or a group; `handles` maps each GitHub login to a handle."""
    steps = (f"You're invited to {name}!\n\n"
             f"1. Accept the invitation: https://github.com/{repo}/invitations\n"
             "2. Install Git, Python 3.11 or newer and the GitHub CLI (cli.github.com), then run: gh auth login\n"
             f"3. Get the jam: gh repo clone {repo}\n"
             "4. In the new folder run: .\\launcher.bat setup   (Mac or Linux: sh launcher.sh setup)\n"
             "5. Start your AI agent in that folder and paste your prompt below, with your idea filled in.")
    prompts = [(f"--- Prompt for @{login} ---\n" if len(handles) > 1 else "--- Your prompt ---\n")
               + agent_prompt(name, repo, login, handle, slices_dir) for login, handle in handles.items()]
    return "\n\n".join([steps, *prompts])
