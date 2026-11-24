#!/usr/bin/env python3
import json
import os

# Read questions
with open("workspace_tmp/questions.json", "r", encoding="utf-8") as f:
    questions = json.load(f)

# Write interview bank
with open("output/interview-bank.md", "w", encoding="utf-8") as f:
    f.write("## 面经题库（25 题）\n\n")
    for q in questions:
        f.write("### Question: {}\n".format(q["题号"]))
        f.write("题干：{}\n".format(q["题干"]))
        f.write("**来源**: 牛客网/卡码笔记/行业汇总\n")
        f.write("**考察点**: {}\n\n".format(q["考察点"]))
print("Created interview-bank.md with", len(questions), "questions")