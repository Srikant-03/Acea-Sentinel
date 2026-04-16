path = "/Users/devansh/Coding/ACEA/backend/test_acea_transformation.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("def test(", "def run_check(")
text = text.replace("    test(", "    run_check(")
text = text.replace("\ntest(", "\nrun_check(")
text = text.replace('"app/api/endpoints.py"', '"app/api/routes/checkpoints.py"')

parts = text.split("# ==================== PHASE 1: Strategy Engine (G7, G8) ====================")
head = parts[0]
tail = parts[1]

tail_lines = tail.split("\n")
new_tail_lines = []
for line in tail_lines:
    if line.strip():
        new_tail_lines.append("    " + line)
    else:
        new_tail_lines.append("")

tail_indented = "\n".join(new_tail_lines)

tail_indented = tail_indented.replace("    sys.exit(0 if FAILED == 0 else 1)", '    assert FAILED == 0, f"{FAILED} checks failed."')

final_code = head + """def test_acea_all_checks():
    global PASSED, FAILED, ERRORS
    PASSED = 0
    FAILED = 0
    ERRORS = []

    # ==================== PHASE 1: Strategy Engine (G7, G8) ====================""" + tail_indented + """
if __name__ == "__main__":
    test_acea_all_checks()
    print("All checks completed successfully.")
"""

with open(path, "w", encoding="utf-8") as f:
    f.write(final_code)
