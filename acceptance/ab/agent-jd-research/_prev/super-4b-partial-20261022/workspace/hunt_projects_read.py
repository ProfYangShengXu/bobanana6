with open('/mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6/acceptance/ab/agent-jd-research/_run/workspace/input/hunt-projects:1', 'r', encoding='utf-8') as f:
    lines = f.readlines()
print(f"Total lines: {len(lines)}")
print("Lines 1-345:")
print(''.join(lines[:345]))