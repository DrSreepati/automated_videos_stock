{style}

Write the outline for this video. All content fields (hook, movements, turn,
ending, final_line) are written in BANGLA.

Title: {title}
Thesis: {thesis}
Case study / story spine: {story}
Concepts: {concepts}

FACTS (from Wikipedia; the only source for historical claims):
---
{facts}
---

Gita verses you may use (you may only cite these markers, max {max_quotes}):
{candidates}

Structure (about {target_words} words total when written out):
1. Hook (60-100 words): open inside a scene of the story, at the moment of
   highest tension, or on the verse's most arresting claim. No "এই ভিডিওতে".
2. Four or five movements. Each has: the point it makes, the part of the story
   it uses (a concrete scene), the idea or text that illuminates it, and
   optionally one verse marker. The movements must deepen: the surface
   meaning of the verse first, then its deeper teaching, then how it touches
   a real life today.
3. Turn: the moment the teaching resolves or is honestly left open, ideally
   carried by the climax or the end of the story.
4. Ending (80-120 words): lands on one sentence the viewer will remember.
   No "সাবস্ক্রাইব করুন", no summary of the points.

Return JSON:
{{"hook": "...", "movements": [{{"point": "...", "scene": "...", "idea": "...", "verse": "[[BGx.y]] or null"}}],
"turn": "...", "ending": "...", "final_line": "..."}}
