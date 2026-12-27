"""
--- prompts.py ---
in this version we try to diffrent prompts for the same problem, 
and see which one works better.
"""

PROMPT_V1 = """ You are a software engineer fixing a bug in a Python repository.
You will be given an issue description. Locate the bug in the repository,
fix it with minimal changes to the source code, and then call `finish`.
Use the tools to read files, search, edit, and run commands.
Do not modify test files unless the issue requires it. """

#PROMPT_V2  