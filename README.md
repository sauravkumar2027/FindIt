# FindIt · Campus lost and found

FindIt helps students match lost belongings with found reports using images, optional descriptions and a private claim. It runs three pretrained ONNX models on the CPU.

[Try the public demo](https://findit-campus-h5pi.onrender.com) · [Multi-user guide](friends/README.md) · [Project report](friends/REPORT.md) · [Presentation and viva guide](PRESENTING.md)

## Choose a version

| Use | How to start | Data |
|---|---|---|
| Friends board | Start.bat option 1 on this laptop or option 2 on trusted Wi-Fi | Individual logins, shared invitation code and persistent SQLite storage under friends/data |
| Classroom | Start.bat option 5, then open [the local demo](http://127.0.0.1:8784/) | Two fictional accounts and seven sample reports. Restart to reset. |
| Public Render demo | [Open FindIt](https://findit-campus-h5pi.onrender.com) | Temporary browser sessions with fictional roles |

[Download the repository ZIP](https://github.com/sauravkumar2027/FindIt/archive/refs/heads/main.zip), extract it and open **Presentation.html** locally. The interactive experiment works offline. Keep the demo and static folders beside the HTML file. To run the apps on Windows, install Python 3.11 x64 and open **Start.bat**. First setup needs internet access. Use option 3 for a database backup or 4 for a new signup code.

On other platforms, install the dependencies below, then run `python friends/launch.py local` or `python friends/classroom.py`. For the persistent version use the [friends setup guide](friends/README.md). New folders start empty. Keep any existing data private and back it up before changing installations. The public Docker image excludes the friends server, classroom files and local data.

## Public demo

![FindIt campus board with six illustrated example objects](Preview.png)

### Walkthrough

1. Choose **Try a bottle match** as Ravi. The app compares a second view of a bottle against Asha's found reports.
2. Inspect **Preview cutouts** and switch between **Photos only** and **Photos + details**.
3. Open the leading match, select **Claim this item** and enter a fictional identifying detail.
4. Choose **Switch to Asha** to review the claim. Approve it to reserve the item. Switch back to Ravi to view the status.

This public demonstration replaces real registration with two fictional roles. Each browser gets a temporary SQLite database on the server. Anyone sharing that browser session can switch roles. Use only non-sensitive object photos and fictional details. Boards expire after 30 minutes of inactivity, with cleanup every minute, or on service restart. Closing a tab alone does not immediately delete uploaded photos.

## How matching works

- U²-NetP segments the foreground. The matcher uses the original image when the mask is unreliable.
- DINOv2 Small and MobileNetV2 extract features from multiple orientations. The matcher compares relative rotations and keeps the closest pair across up to three views per report.
- Photo-only mode ignores text, color and location. Hybrid mode adds TF-IDF similarity and color and location agreement.
- Similarity ranks candidates. The finder still needs to check the claim.

See [the public demo report](REPORT.md) for the formulas, model sources, evaluation limits and viva questions. The six illustrated pairs are a functional test. They cannot establish real-world recognition accuracy.

## Run the public demo locally

Use Python 3.11 and a virtual environment. From the repository root, install the dependencies and start one server process.

```sh
python -m pip install -r requirements.txt
python app.py
```

Open [the local demo](http://127.0.0.1:7860/). The sample board is prepared at startup. To run in Docker, build with `docker build -t findit .` and run `docker run --rm -p 127.0.0.1:7860:7860 findit`.

## Verify

Run `python -m unittest -v` for matching and claim checks. With the server running, execute `python smoke_test.py` to check ranking, claim approval and isolation between two browser sessions.

Run `python evaluate.py` to evaluate the illustrations. For a real dataset, pass a folder containing one subfolder per physical object and at least two photos in each. The first sorted image in each folder becomes the gallery view.

## Deploy

The [Render Blueprint](render.yaml) uses the Dockerfile, the free service plan and the health endpoint `/healthz`. Select this repository in Render's Blueprint setup and review the plan before deploying. The image runs one Uvicorn worker as an unprivileged user. It reads the host's PORT value and defaults to 7860.

This is a single-instance portfolio demo. Keep one worker because board routing is in memory. A campus rollout would need real identities, persistent shared storage, moderation, abuse controls and a privacy policy.

## Model credits

Bundled models are listed in [REPORT.md](REPORT.md#model-credit). See [MODEL-LICENSE.txt](MODEL-LICENSE.txt) for the Apache 2.0 model license.
