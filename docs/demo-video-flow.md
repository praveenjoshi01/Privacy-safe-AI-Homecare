# Demo video: the flow

A storyboard for a short screen recording of the product. Target length 2.5 to 3.5 minutes, 1280 × 720, no voice-over, an English caption on every scene. Everything shown is synthetic data, and the video says so.

## What the video must get across

1. A nurse dictates in their own language and gets a German entry.
2. Every sentence shows where it comes from; an unreviewed finding is marked as preliminary.
3. Nothing enters the record before the nurse approves.
4. The next nurse gets a handover built only from approved entries.
5. It runs on the machine; every action is in the audit log.

## Setup

- `make db-start`, `make seed`, `make demo`; the app is at http://localhost:5173.
- Local models only (`qwen3.8-27b`, and `gemma3-27b` for scene 8). The hosted model is not used in the video.
- Logins are in the README under "Demo logins".
- Waiting for a draft takes about a minute. In the video each wait is cut to about 3 seconds, with the caption saying it was shortened.

## Scenes

| No. | Length | Screen and actions | Caption |
|---|---|---|---|
| 0 | 5 s | Title card | "Nursing documentation and shift handover. Dictate in your language, approve in German. Demo with synthetic data." |
| 1 | 12 s | Sign in as `ana`. "My visits" appears, grouped; pause on the first group ("Today, still to do" on 2 December, "Upcoming" before). | "Ana is a nurse. Her language is Romanian. These are her visits." |
| 2 | 15 s | Open **Rosa Egger**. Scroll slowly past the handover box, the findings (one reviewed, one unreviewed), the open tasks and the recent entries. | "Before the visit: what is known about the client. Sensor and wound findings, open tasks, earlier entries." |
| 3 | 20 s | In the Dictate form: language Română, model `qwen3.8-27b`. Type `Doamna a dormit prost noaptea trecută. Rana de la călcâiul stâng arată mai bine.` Press **Create draft**. Show the waiting state for 3 s, then cut to the draft. | "Ana dictates in Romanian. A model on this machine drafts the German entry. (About a minute; shortened.)" |
| 4 | 25 s | The review screen. Pause on the German sentences beside their Romanian versions. Open "Sources" under one sentence from the dictation and one from a finding. Pause on the yellow "preliminary" badge. | "Each German sentence beside its Romanian version. Every sentence names its source. A finding nobody has reviewed yet is marked as preliminary." |
| 5 | 20 s | Press **Edit**, replace one sentence, **Save changes**. Open its "Sources": "Written by the nurse". | "Ana can change anything. Her own sentence is recorded as hers." |
| 6 | 12 s | Press **Approve**, then **Yes, approve**. Pause on "This entry is in the record and cannot be changed". | "Nothing enters the record before the nurse approves. After approval the entry cannot be changed." |
| 7 | 25 s | Back to "My visits", open **Gertrude Hofer**. Choose "Record audio", language Română, choose the audio file, **Create draft from audio**. Cut the wait. On the review screen pause on "What the system heard (Română)", open. | "The same by voice. The speech is transcribed on this machine and the audio is not kept. The nurse first checks what the system heard." |
| 8 | 20 s | Back on the visit page: beside this draft choose `gemma3-27b` in "Compare with model", **Compare models**. Cut the wait. Show the two drafts listed, each with its model name. | "The same dictation on a second model. The model is a replaceable part." |
| 9 | 25 s | Sign out. Sign in as `maria`. Open her upcoming visit for **Rosa Egger**, press the handover link. Cut the wait. Scroll through "What changed", "Still open", "Watch" and "Built from these approved entries". Press **I have read this handover**. | "Maria is the next nurse. Her handover is built only from approved entries. Drafts are never in it. She confirms she has read it." |
| 10 | 12 s | Sign out. Sign in as `admin`. The audit log; filter "Action" by `approve`. | "Every action is in the audit log: who, what, when. No dictated text is logged." |
| 11 | 6 s | End card | "Runs locally. Synthetic data only. Not yet reviewed by nurses or native speakers." |

## How it is recorded

The script in `demo/video/` drives the real interface and makes the video again with one command; see `demo/video/README.md`. The result is `demo/video/out/demo.mp4`, which is not tracked in git.

## Rules for the recording

- No passwords readable: the password field stays masked and the typed password is not shown in any caption.
- No real person's data, no API key, no terminal window with the `.env` file.
- Captions sit at the bottom, do not cover the control being used, and stay long enough to read (at least 4 seconds).
- The mouse moves calmly; each click is visible before the page changes.
- Scene 7 needs a Romanian audio clip. The demo script shows how to make one with the macOS voice Ioana. If that voice is missing, record scene 7 with a clip in another supported language that has a voice, and say so in the caption.
- If a scene shows something different from this table (a label, a missing badge), record what the product really shows and report the difference; do not stage it.
