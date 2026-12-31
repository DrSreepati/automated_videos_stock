Write the YouTube metadata for this video essay. The description is in BANGLA;
the chapter labels are in ENGLISH (they are burned on screen and the renderer
draws Latin letters only); the tags mix Bangla and English search terms.

Title: {title}
Thesis: {thesis}
Verses quoted: {verses}

Script:
---
{script}
---

Chapters (start times are fixed, only write the labels, 2-5 words each,
intriguing rather than descriptive, IN ENGLISH):
{chapters}

Return JSON:
{{"description": "<2 short BANGLA paragraphs that tease the question without giving away the answer, then a blank line, then 'উদ্ধৃত শ্লোক:' with one line per verse like 'ভগবদ্গীতা ২.৪৭', then a blank line, then 3-5 hashtags>",
"chapter_labels": ["<label for each chapter, same count and order, ENGLISH>"],
"tags": ["<10-15 search tags, Bangla and English mixed>"]}}
