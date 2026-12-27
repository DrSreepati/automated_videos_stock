# Planning a video in advance (optional)

Both files below are optional. Without them the pipeline picks its own topic,
as it has done so far. A file is consumed once: after the run it is moved to
`data/used/`, so the next run starts fresh.

## data/next-topic.txt - you choose the topic, the pipeline writes the script

Line 1 is the title, the remaining lines are the thesis/direction.
Lines starting with # are ignored. Example:

    The Untold Story of Jadabharata
    A king who renounced everything, yet was reborn as a deer
    because of one small attachment.

## data/next-script.json - you provide the full script

Same shape as `tests/fixture.json`: an `idea` object plus `segments`
(narration paragraphs and quote segments with verse markers such as
`BG2.47`), optional `visual_plan` and `metadata`. The LLM is skipped:
your text is narrated as written. Wikipedia research is skipped too.

Tip: create either file on GitHub with *Add file -> Create new file*,
type the path `data/next-topic.txt`, add the text and commit.
