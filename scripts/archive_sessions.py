import re

def main():
    claude_path = r"D:\A.B.S.O.L.U.T.E\CLAUDE.md"
    archive_path = r"D:\A.B.S.O.L.U.T.E\docs\SESSIONS_ARCHIVE.md"

    with open(claude_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find all sessions in CLAUDE.md
    # A session starts with "### ✅ СЕСІЯ" and ends before the next "### ✅ СЕСІЯ" or "---"
    pattern = re.compile(r"(### ✅ СЕСІЯ \d+ — ЗАВЕРШЕНО.*?)(?=### ✅ СЕСІЯ|---)", re.DOTALL)
    sessions = pattern.findall(content)

    if len(sessions) > 4:
        # Keep first 4, move rest
        to_keep = sessions[:4]
        to_move = sessions[4:]

        # Create new CLAUDE.md content
        new_claude = content
        for s in to_move:
            new_claude = new_claude.replace(s, "")

        # Update last updated date in CLAUDE.md
        new_claude = re.sub(r"\*\*Останнє оновлення:\*\* .*?\n", "**Останнє оновлення:** 13 липня 2026 (сесія 217)\n", new_claude)

        with open(claude_path, "w", encoding="utf-8") as f:
            f.write(new_claude)

        # Prepend to SESSIONS_ARCHIVE.md
        with open(archive_path, "r", encoding="utf-8") as f:
            archive_content = f.read()
        
        # Insert after the header
        insert_idx = archive_content.find("### ✅ СЕСІЯ")
        if insert_idx == -1:
            insert_idx = len(archive_content)
            
        new_archive = archive_content[:insert_idx] + "".join(to_move) + archive_content[insert_idx:]
        with open(archive_path, "w", encoding="utf-8") as f:
            f.write(new_archive)
        
        print("Successfully moved older sessions to archive.")
    else:
        print("No sessions to move.")

if __name__ == "__main__":
    main()
