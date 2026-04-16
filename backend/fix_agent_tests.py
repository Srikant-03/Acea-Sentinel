import os

files = {
    "tests/test_security_scanner.py": "app/services/security_scanner.py",
    "tests/test_sentinel_upgraded.py": "app/agents/sentinel.py",
    "tests/test_testing_agent.py": "app/agents/testing_agent.py"
}

for filepath, target in files.items():
    if not os.path.exists(filepath):
        continue
    
    with open(filepath, "r") as f:
        content = f.read()
    
    # 1. Add os, sys, and path insertion safely at the top (after docstrings if any, or just after the first import)
    # The safest way is to find first 'import ' and insert before it
    idx = content.find("import ")
    if idx != -1:
        prefix = content[:idx]
        suffix = content[idx:]
        injection = "import os\nimport sys\nsys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))\n"
        # Only inject if we haven't already doing it
        if "sys.path.insert" not in content:
            content = prefix + injection + suffix
    
    # 2. Replace hardcoded upload paths with os.path.join
    old_upload_path = f"\"/mnt/user-data/uploads/{os.path.basename(target)}\""
    new_path = f"os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')), '{target}')"
    
    content = content.replace(old_upload_path, new_path)
    
    with open(filepath, "w") as f:
        f.write(content)
    
    print(f"Fixed {filepath}")
