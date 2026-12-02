# Demo script: ten minutes on `make demo`

For the owner. Everything here is synthetic data. Drafting takes about a minute per draft, sometimes a few, so the clicks below are about ten minutes in all.

## Before you start

```bash
make db-start
make seed
make demo
```

`make seed` empties the demo database and loads the synthetic clients, so the script starts from the same state every time. Open http://localhost:5173. Passwords are in the README ("Demo logins").

Make a short Romanian audio clip for step 3. On a Mac:

```bash
say -v Ioana "Doamna a dormit prost noaptea trecută. Rana de la călcâiul stâng arată mai bine." -o /tmp/demo.aiff
ffmpeg -y -i /tmp/demo.aiff -c:a libopus /tmp/demo.webm
```

Use a phone-width window for a second pass (browser developer tools, device toolbar, 375 px). Every step works the same.

## 1. Ana signs in (1 minute)

1. Sign in as `ana` with `ana-demo-2026`.
   *Expected:* "My visits", grouped. On 2 December, "Today, still to do" shows four or five visits with "No entry yet". On an earlier day the same visits are under "Upcoming".
2. Open the first one, **Rosa Egger**.
   *Expected:* a box "Before you start this visit: read the handover for Rosa Egger", then entries (none yet), the dictate form, findings (a reviewed and an unreviewed sensor finding), open tasks and recent entries.

## 2. Ana dictates by typing (2 minutes)

1. Leave "Spoken language" on Română and the model on `qwen3.8-27b`. Type: `Doamna a dormit prost noaptea trecută. Rana de la călcâiul stâng arată mai bine.` Press **Create draft**.
   *Expected:* the form locks and shows "Drafting. This usually takes about a minute, sometimes a few." with a running second counter.
2. When the draft appears:
   *Expected:* "What the system heard (Română)" is folded above the draft (it was typed). Open it. The draft is grouped under each section once. German sits beside its Romanian version for each sentence. Open "Sources" under a sentence: it shows the dictation or finding text behind it. A sentence resting on an unreviewed finding has a yellow "preliminary" badge. The header says which model wrote it and who the author is.
3. If "Removed sentences" appears below the draft, those are sentences the source check dropped. They are not part of the entry.

## 3. Ana dictates by audio file (2 minutes)

1. Go to "My visits" and open another visit, for example **Gertrude Hofer**.
2. Press **Record audio**. Set "Spoken language" to Română. Under "or choose an audio file" choose `/tmp/demo.webm`. Press **Create draft from audio**.
   *Expected:* the same waiting state. Then the review screen with "What the system heard (Română)" **open**. Read it against what the clip says. This is where a speech recognition error shows up.
3. Check that the system kept no audio: `find /tmp -name "*.audio"` prints nothing, and nothing under the project folder is an audio file.

## 4. Ana edits and approves (2 minutes)

1. On the draft of step 2 (Visit page → "Entries for this visit" → the draft), press **Edit**. Select the text of one sentence (triple-click) and type a new one. Press **Save changes**.
   *Expected:* the draft comes back with your sentence. Open its "Sources": it now reads "Written by the nurse" with the nurse's name, and the Romanian version is rewritten.
2. Press **Approve**, then **Yes, approve**.
   *Expected:* status "approved", "This entry is in the record and cannot be changed", no Edit or Discard button.
3. On another draft, **Discard**, then **Yes, discard**.
   *Expected:* "This draft was discarded. It is not in the record."

## 5. Maria opens the handover (1 minute)

Rosa Egger is ana's client. Maria is the next nurse who comes to her, so she reads what ana approved.

1. Sign out. Sign in as `maria` with `maria-demo-2026`.
2. In "My visits" under "Today, still to do" (or "Upcoming" before 2 December), maria opens her visit for **Rosa Egger**.
   *Expected:* the box "Before you start this visit: read the handover for Rosa Egger".
3. Press the link in that box.
   *Expected:* "Building the handover from the approved entries. This can take up to a minute." Then "What changed", "Still open", "Watch", then "Built from these approved entries" with the date and **ana** as author. Drafts are never in it.
4. Press **I have read this handover**.
   *Expected:* "Acknowledged by maria on <date>. You can start the visit."

## 6. The same dictation on a second model (1 minute)

1. Sign in as `ana` and open **Gertrude Hofer**, whose audio draft from step 3 is not approved yet.
2. Under "Entries for this visit", beside the draft, choose another model in "Compare with model" and press **Compare models**.
   *Expected:* after a minute or so a second draft is listed. Each draft names its model. Use "open in a new tab" on both and place the tabs side by side.
3. A model that is not running appears in the Dictate form's model list as "(not available: not running or no key set)" and cannot be chosen. `claude-opus-5-5` is listed this way unless a key is in `.env`.

## 6b. Claude as the third model (only when the app is started from the main checkout with a key; synthetic data only)

Not walked by the session that wrote it. The key is in `.env` of the main checkout, so start `make demo` there. Nothing leaves the machine except the text of a synthetic dictation with names already replaced by placeholders.

1. Sign in as `ana` and open **Gertrude Hofer**.
2. In the Dictate form, open the "Model" list.
   *Expected:* `claude-opus-5-5` is listed and selectable (without a key it reads "(not available: not running or no key set)" and is greyed out).
3. Choose `claude-opus-5-5`, set the language to Română, type `Doamna a dormit bine. Pansamentul a fost schimbat.` and press **Create draft**.
   *Expected:* the waiting state, then a review screen whose header says "by model claude-opus-5-5". The draft is grouped by section, with Romanian beside each German sentence.
4. Go back to the visit. Beside this draft choose a local model in "Compare with model" and press **Compare models**.
   *Expected:* two drafts listed, each with its model name. Open both in new tabs and compare.

## 7. The admin reads the audit log (30 seconds)

1. Sign in as `admin` with `admin-demo-2026`.
   *Expected:* the audit log, newest first, with names instead of ids. Filter "Action" by `approve`: only approvals remain, including those of earlier runs, because `make seed` does not empty the audit log. Your own are at the top. The log shows the latest 200 records.

## Trying the microphone by hand

1. Sign in as `ana`, open a visit, choose "Record audio" and press **Start recording**. Allow the microphone.
2. Speak for 10 to 20 seconds, then press **Stop recording**. You can play the clip back.
3. Press **Create draft from audio** and read "What the system heard" first. If the browser has no microphone access, the page says so and you can choose a file instead.

## If something does not work

- "The language model cannot be reached": Ollama is not running. Start it, or pick another model.
- Empty visit list or 404 on a visit: run `make seed` again.
- Everything is reset by `make seed`.
