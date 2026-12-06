---
id: 2026-12-06-make-quest-reading-light-on-the-cpu
title: "Make quest reading light on the CPU"
task: "P3"
model: "Opus 5.5"
review: "Codex read-only, four rounds; four findings fixed, last round none"
concerns: "CPU numbers are from the Mac; the game PC is not measured; a quest region over a moving game world changes every frame, so the reuse rarely applies there"
keywords: "ocr rapidocr onnxruntime threads use_cls limit_side_len priority cache fps"
---

The user said reading quests must not spike the CPU. Measured on the Mac with the CI tracker capture: rapidocr's defaults used about 1.8 s of CPU per read spread over all cores (onnxruntime threads -1, angle classifier on, the quest region upscaled so its short side is 736 px). Now OCR runs on one thread, without the angle classifier and without upscaling (max side 960); the same text is read with about 70% less CPU and on one core only. The app also lowers its own priority to below normal on Windows. Each read keeps its frame; if fewer than 9 pixels changed by more than 48 the next poll reuses the blocks through the normal show path (so counting, data updates and errors behave as for a fresh read), with a fresh read at least every 30 s. Review fixes: error handling on the reuse path, a stray local import in the smoke test, and a threshold that missed a 1/3 to 2/3 counter change.
