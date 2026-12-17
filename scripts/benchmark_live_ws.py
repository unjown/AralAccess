"""Measure one paced recorded-audio WebSocket run against a running backend."""

import argparse
import asyncio
import json
import time
import wave
from pathlib import Path

import psutil
import websockets


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-pid", type=int, required=True)
    parser.add_argument("--url", default="ws://127.0.0.1:8000/ws/transcribe")
    arguments = parser.parse_args()
    sample_path = Path(__file__).parent / "samples" / "english_sample.wav"
    with wave.open(str(sample_path), "rb") as sample:
        sample_rate = sample.getframerate()
        audio = sample.readframes(sample.getnframes())
    process = psutil.Process(arguments.server_pid)
    cpu_before = process.cpu_times()
    peak_rss = process.memory_info().rss
    events = []
    started = time.monotonic()

    async def monitor() -> None:
        nonlocal peak_rss
        while True:
            peak_rss = max(peak_rss, process.memory_info().rss)
            await asyncio.sleep(0.1)

    monitor_task = asyncio.create_task(monitor())
    try:
        async with websockets.connect(arguments.url, max_size=4 * 1024 * 1024) as socket:
            ready = json.loads(await socket.recv())
            assert ready["type"] == "ready"
            await socket.send(json.dumps({"type": "start", "sourceLanguage": "auto", "targetLanguage": "tl", "sampleRateHz": sample_rate}))
            first = json.loads(await socket.recv())
            assert first["type"] == "started"

            async def receive() -> None:
                try:
                    async for raw in socket:
                        event = json.loads(raw)
                        event["receivedAtSeconds"] = time.monotonic() - started
                        events.append(event)
                except websockets.ConnectionClosed:
                    pass

            receiver = asyncio.create_task(receive())
            chunk_size = sample_rate // 4 * 2
            for offset in range(0, len(audio), chunk_size):
                await socket.send(audio[offset:offset + chunk_size])
                await asyncio.sleep(0.25)
            await socket.send(json.dumps({"type": "stop"}))
            await asyncio.wait_for(receiver, timeout=100)
    finally:
        monitor_task.cancel()
        try:
            await monitor_task
        except asyncio.CancelledError:
            pass
    finals = [event for event in events if event["type"] == "transcript.final"]
    translations = [event for event in events if event["type"] == "translation.final"]
    failures = [event for event in events if event["type"] == "translation.failed"]
    cpu_after = process.cpu_times()
    by_id = {event["id"]: event for event in finals}
    result = {
        "audioDurationSeconds": len(audio) / (sample_rate * 2),
        "finalCount": len(finals),
        "translationCount": len(translations),
        "translationFailureCount": len(failures),
        "captionDelayFromSegmentEndSeconds": [
            round(event["receivedAtSeconds"] - event["segments"][0]["end"], 3) for event in finals
        ],
        "translationDelayFromCaptionSeconds": [
            round(event["receivedAtSeconds"] - by_id[event["transcriptId"]]["receivedAtSeconds"], 3)
            for event in translations if event["transcriptId"] in by_id
        ],
        "pairedIds": [event["transcriptId"] for event in translations if event["transcriptId"] in by_id],
        "finalCaptions": [{"originalText": event["originalText"], "refinedText": event.get("refinedText")} for event in finals],
        "conceptIds": [event["concept"]["id"] for event in events if event["type"] == "concept.detected"],
        "conceptConfidences": [event["concept"]["confidence"] for event in events if event["type"] == "concept.detected"],
        "receivedEventTypes": [event["type"] for event in events],
        "backendPeakRssMiB": round(peak_rss / 1024 / 1024, 1),
        "backendCpuSeconds": round((cpu_after.user + cpu_after.system) - (cpu_before.user + cpu_before.system), 2),
        "wallSeconds": round(time.monotonic() - started, 2),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
