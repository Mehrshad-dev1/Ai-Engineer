import re

text = "GFG, O, B, GFG, O"
pattern = "GFG"

# Find all occurrences of "apple" in the string
matches = re.finditer(pattern, text)

for match in matches:
    print(match.group())