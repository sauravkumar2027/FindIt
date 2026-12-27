# FindIt | Five-minute classroom rehearsal

## Before class

1. Extract the entire project. On a laptop with Python 3.11 x64, run Start.bat once with internet access to install dependencies. Choose 5. Wait for the classroom address to appear. Leave the terminal open.
2. Open [the classroom board](http://127.0.0.1:8784/) and check that the two role buttons appear. Use the classroom window for fictional reports only. The existing friends board on port 8780 stays separate.
3. Open [Presentation.html](Presentation.html) from the extracted folder in a browser and press F11. Use the left and right arrow keys or the topic menu. The interactive experiment uses recorded scores and works offline without starting Python. The live role demonstration requires the local server.
4. If you rehearse a claim, press Ctrl+C in the classroom terminal and restart option 5 for a fresh example. Refresh the browser. If another device cannot join the Wi-Fi, demonstrate both roles on the laptop.

## Talk track

| Time | What to show | What to say |
|---|---|---|
| 0:00–0:40 | Opening and problem | “If I post a missing water bottle and someone reports a flask, a keyword search may miss it. FindIt compares their photos even when neither person writes a description.” |
| 0:40–1:20 | Architecture | “The browser sends a report to FastAPI. The server computes image features once and stores them with the report in SQLite. A search compares open reports from other members.” |
| 1:20–2:15 | Computer vision and scoring | “I used pretrained models. U²-NetP estimates the foreground. MobileNetV2 and DINOv2 encode features. Cosine similarity compares the vectors. In hybrid mode I also use TF-IDF, color and place.” |
| 2:15–2:55 | Interactive experiment | Select Bottle, then Wallet. Point out the runner-up and the difference in scores. Explain that these are six recorded comparisons using illustrations. |
| 2:55–4:15 | Live demonstration | Follow the two-role sequence below. Explain why proof stays private. |
| 4:15–5:00 | Evaluation and conclusion | “The correct object ranked first for all six illustrated queries. I still need a field test with look-alike objects and unfamiliar backgrounds. The finder makes the final decision.” |

## Live demonstration

- Select **View Ravi’s matches**. The bottle should lead at **97.6%** in Photos only. Open **Preview cutouts**, then close the preview.
- Select the steel bottle, choose **Claim this item** and enter a fictional detail such as “There is a small star under the cap.” Choose **Submit claim**.
- Sign out, choose **Review as Asha** and approve the claim after explaining how the finder would physically check the mark. Show the reserved report and contact information. Mark the found report recovered after the simulated return.
- If asked about registration, use the separate regular app and a test account in a private browser window. Avoid projecting your signup code, real email, photos or database.

## Questions to expect

**Did you train the models?** I used pretrained models for inference. My project combines segmentation, feature extraction, rotation alignment, text retrieval, storage and the claim workflow.

**Why four rotations?** A rotated phone image may put the object sideways. Four rotations help with orientation. They cannot reconstruct a hidden side, so reports accept up to three photos.

**Is 97.6% the accuracy?** It is a similarity score for one pair. Top-1 accuracy counts how often the true object ranks first across a labeled set.

**What happens if the correct object is missing?** FindIt can still rank unrelated objects. Users can decline a match. A future version could tune a rejection threshold using held-out examples.

**How would you evaluate real photographs?** Collect at least three photos per object with consent. Place one view of each object in the gallery and use the rest as queries. Include near-identical products, different light and clutter. Track top-1 and top-3 retrieval and evaluate missing objects separately. Keep photos outside Git. Run `python evaluate.py "path/to/objects"` where each subfolder represents a single physical item.

**How does the local board differ from Render?** The friends board stores accounts and reports on the host laptop. The public demo uses disposable browser sessions. The classroom server uses a separate temporary database with two fictional accounts.

**What is the main scaling limit?** The search compares each eligible report. At campus scale, a vector index could reduce search time. Verified accounts, HTTPS, moderation and protected backups would also be necessary.

See the [technical report](friends/REPORT.md) for model sources and the scoring equations.
