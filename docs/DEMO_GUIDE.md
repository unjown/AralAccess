# Classroom demonstration guide

## Start on Windows CMD

Terminal 1:

```bat
cd /d C:\Users\Windale\Desktop\Windale\code\AralAccess\backend
.venv\Scripts\activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bat
cd /d C:\Users\Windale\Desktop\Windale\code\AralAccess\frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open the localhost URL Vite prints. Wait until `http://127.0.0.1:8000/ready` returns `status: ready`. Use desktop Chrome or Edge for the planned tab-audio demonstration. Keep the demo on localhost; plain HTTP over a LAN IP does not provide the secure context needed for browser capture on a phone.

## Live classroom sequence

1. Open an educational Ohm's law video in a separate browser tab and pause it. Use actual speech audio, not a typed transcript.
2. In AralAccess Listen, choose **Browser tab audio**, teacher language **English**, caption language **Filipino**. Click **Start listening**. In the browser picker choose the video tab and enable **Share tab audio**.
3. Play the video. Confirm the original caption appears first, then the Filipino translation under the same segment. Watch for the Ohm's law concept suggestion.
4. Open the suggested visualization. Adjust voltage and resistance and verify `I = V/R`. Select **Resistor** from the component list.
5. Choose an intent, request suggestions, edit one, and explicitly approve it. Use **Approve & display** for reliable output; use speech only after checking Settings for a suitable voice.
6. Visit Speak to show stable quick responses and lesson terms. Visit Ask to request a lesson explanation. Visit Lessons to inspect paired transcript segments and the approved question.
7. Stop capture. Confirm browser sharing ends and a new session can start.

## If tab capture is unavailable

Use **Microphone** as a separate live test. **Recorded audio or video** and **Manual text** are labeled fallback inputs and do not demonstrate live tab capture. Do not present these paths as proof that YouTube tab capture works.

## Acceptance status

The full YouTube/browser-tab sequence has **not yet been executed**: the browser tab host was unavailable, and automatic approval review rejected a switch from a signed-in Oracle Cloud page to the existing AralAccess tab as an uncertain target. No cloud action was taken. The recorded-audio WebSocket pipeline and test suite passed; see TESTING.md for exact evidence and the remaining manual checklist.
