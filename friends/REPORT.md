# FindIt
## A campus lost and found system using visual and text retrieval

**Saurav Kumar** · Semester 7 mini project · [Project repository](https://github.com/sauravkumar2027/FindIt)

### Abstract

FindIt helps students compare reports of lost belongings with items found on campus. A pretrained MobileNetV2 network and a DINOv2 vision transformer jointly represent each photo as four vectors of 1,664 numbers each. The application compares these features alongside descriptions, colors and locations. It presents up to five candidates and lets the finder review a private claim. Members register with a shared signup code and sign in individually. A shared SQLite database stores reports, resized photos, image features and claims on the host laptop. An illustrated demonstration checks the retrieval pipeline. A larger field evaluation is needed to estimate performance on campus.

### Problem and objectives

A student who loses a bottle may describe it as a black flask. A finder may post a photograph under the name water bottle. An exact search can miss this pair. FindIt lets visual resemblance compensate for vocabulary differences and supports text-only reporting when a photo is unavailable.

The objectives are to reduce manual browsing, keep identifying evidence out of public posts and let the finder manage handover. An item match alone cannot establish who owns it.

### System design

1. The browser sends a report to FastAPI. A request includes the type, title, category, place, date and optional description, color and up to three photos.
2. The server checks the fields, converts uploaded images to JPEG and saves a normalized vector with each photo. SQLite stores both the image and the vector, so subsequent searches can reuse them.
3. The ranking function retrieves open reports of the opposite type from other accounts. It orders equal scores by newest report ID.
4. The claimant sends private evidence to the finder. The finder can reject a claim or approve one. Approval reserves the item, declines other pending claims and reveals both parties’ email addresses to each other.
5. Each reporter closes their own report after return. Dashboard totals count reports. Two closed reports may represent one physical item.

### Deployment modes

The friends board runs on the host laptop. Start.bat option 5 launches the same matching and claims code in a separate process using a temporary database, a different session cookie and two fictional members. The role selection endpoint exists only in this classroom process. The public Render service uses a separate entry point with disposable sessions.

### Data model

| Table | Main fields | Relationship |
|---|---|---|
| users | ID, name, email, password hash and salt | One user can submit many reports |
| sessions | token digest, user ID, expiry | A member can sign in on multiple devices |
| items | owner, type, details, photograph, vector, status | Each item belongs to one reporter |
| angles | item, slot, photo, vectors | Up to two additional views per item |
| claims | item, claimant, private evidence, status | Each user can claim a given found report once |

### Matching method

**Foreground segmentation.** U²-NetP estimates a foreground mask on a 160 × 160 input and scales the mask to 320 × 320. The app rejects masks with low confidence or extreme coverage. It applies a soft edge and trims thin extensions on either side of a compact central object when possible. It then centers the foreground on a neutral gray square with padding. The board keeps a resized JPEG separately from the cutout. When the mask is rejected, the original image enters the feature extractor. Nearby objects can remain visible, and thin parts may be lost. Users can inspect their own cutouts before relying on a result.

**Image features.** Each photo is encoded at 0, 90, 180 and 270 degrees. At each orientation MobileNetV2 encodes the full image and DINOv2 encodes the full frame and two centered crops. The three normalized DINOv2 class tokens are averaged and normalized. The algorithm concatenates the unit MobileNetV2 feature and twice the unit DINOv2 feature, then normalizes again. Their respective contributions to cosine similarity are 20% and 80%.

**Photos only.** For each photo pair, the algorithm tries four relative rotations and takes the highest mean cosine similarity across the four aligned orientations. The strongest photo pair determines the final visual score. Reports without photos are excluded. No text or metadata contributes to this score. Additional real views help when the camera moves around the object. Image rotation alone cannot reveal hidden surfaces.

**Text features.** Standalone filler descriptions such as “none” are ignored. The title and optional description are tokenized and common words removed. Term frequency counts each word. Inverse document frequency gives less weight to words common across reports. For N documents and document frequency df, the multiplier is 1 + ln((1 + N)/(1 + df)). All candidates and the query use the same vocabulary statistics. Normalized vectors are compared by dot product.

**Photos + details.** Starting weights are 0.60 for the image, 0.25 for the text, 0.10 for color and 0.05 for location. Color and location use case-insensitive exact matches. If a photo or color is missing, the corresponding component is skipped. Divide the weighted sum by the sum of available weights and multiply by 100.

For example, an image similarity of 0.90, text similarity of 0.80 and matching color and place give 89%. This number describes similarity. It has no calibrated probability interpretation. Scores based only on text and metadata can be high even with little evidence.

### Verification and results

| Check | Observed result |
|---|---|
| Six gallery illustrations and six alternate views | Correct object ranked first in 6 of 6 image-only queries |
| Bottle demonstration using images alone | Steel bottle ranked first with 97.6% similarity |
| Missing photo and color | Text-only unit test passed |
| Duplicate and self-claims, unauthorized approval and closure | Rejected in automated tests |
| Separate browser sessions | Contact hidden before approval and available to the approved pair afterward |
| Restart test | Two members signed back in and the stored JPEG was byte-for-byte identical |

| Query | First result | Second result |
|---|---|---|
| Backpack | Backpack 94.1% | Watch 66.2% |
| Bottle | Bottle 97.6% | Watch 68.9% |
| Headphones | Headphones 95.2% | Watch 52.7% |
| Notebook | Notebook 96.4% | Wallet 72.9% |
| Wallet | Wallet 97.7% | Notebook 70.3% |
| Watch | Watch 95.5% | Bottle 71.2% |

Each row compares one alternate illustration with the six gallery images using photos only. The percentages are similarity scores. The illustrated queries reuse drawings at different scales, rotations and backgrounds. Each object also belongs to a different visual type. The test is deliberately easy. It does not measure field accuracy or prove that the chosen weights are optimal.

### Field evaluation plan

Collect several views of each object with consent. Include nearly identical bottles and bags, different lighting, clutter and partial obstruction. Hold out entire objects while adjusting the weights. For final testing, place one view of each remaining object in the gallery and use its other views as queries.

Top-k accuracy is the fraction of queries for which the correct object occurs among the first k results. From the repository root, run `python evaluate.py` on the object folders for image-only results. For a hybrid comparison, add independently written lost and found reports for the same objects and record their ranks. Compare image only, text only and the combined method on identical queries. Test absent objects separately because the application always offers available candidates even for weak matches.

### Limitations and next steps

Similar mass-produced items can be confused. Exact location labels can miss synonyms, descriptions can be misleading and email addresses are not verified. The system performs a linear scan of candidates and is intended for a small local demonstration. A future campus version could add institutional authentication, standardized locations, moderation, consent-based notifications and a calibrated minimum match threshold.

### Viva questions

**What did you train?** The prototype reuses a pretrained CNN and vision transformer. It computes TF-IDF statistics on the current reports. The ranking weights were chosen manually.

**Why use a CNN instead of comparing raw pixels?** Pixel positions change when the camera moves. Learned visual features can retain useful patterns across changes in appearance.

**How large is a visual vector?** MobileNetV2 contributes 1,280 values and DINOv2 contributes 384. Four float32 vectors occupy 26,624 bytes per photo.

**How does the system handle a missing photo?** It drops image similarity and rescales the remaining weights.

**Why can a wrong item appear first?** Ranking always has a best candidate when reports exist. The correct item may be absent, and visually identical products may share similar features. A finder must review evidence.

**What prevents two approved claims?** SQLite serializes the approval transaction. It checks that the report is open, reserves it and rejects competing pending claims in the same transaction.

### Model credit

The foreground model is [U²-NetP by Qin et al.](https://github.com/xuebinqin/U-2-Net) using the [rembg ONNX export](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx). For this deployment the ONNX input and output dimensions were changed to 160 × 160 to reduce peak memory use. See MODEL-LICENSE.txt for Apache 2.0 terms.

The bundled dino.onnx is the quantized [Xenova ONNX export](https://huggingface.co/Xenova/dinov2-small/tree/c2bb04a51fab207c420665f1946016107bffc701/onnx) of [Meta DINOv2 Small](https://huggingface.co/facebook/dinov2-small), Apache 2.0. See MODEL-LICENSE.txt.

[ONNX Model Zoo MobileNetV2](https://github.com/onnx/models/tree/main/validated/vision/classification/mobilenet) supplied mobilenetv2-12.onnx under Apache License 2.0. The bundled features.onnx is a modified graph ending at tensor 472, with the classifier removed and output shape specified as [1, 1280]. See MODEL-LICENSE.txt. The six object drawings and alternate views are synthetic project assets.
